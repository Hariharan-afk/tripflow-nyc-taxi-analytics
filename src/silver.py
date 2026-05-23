"""
Silver layer builder for TripFlow.

The Silver layer reads Bronze NYC taxi trip data, applies business-rule
cleaning, creates derived analytics columns, and writes clean Parquet files.

Example:
    python -m src.silver
    python -m src.silver --overwrite
"""

from pathlib import Path
import argparse
import sys
import duckdb
import yaml


CONFIG_PATH = Path("config/config.yaml")


def load_config(config_path: Path = CONFIG_PATH) -> dict:
    """Load project configuration from YAML file."""
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(config_path, "r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def sql_path(path: Path) -> str:
    """Convert local path into a DuckDB-safe SQL string path."""
    return str(path).replace("\\", "/").replace("'", "''")


def build_bronze_file_path(
    bronze_data_path: str,
    taxi_type: str,
    year: int,
    month: int,
) -> Path:
    """Build input Bronze Parquet file path."""
    file_name = f"bronze_{taxi_type}_trips_{year}-{month:02d}.parquet"

    return (
        Path(bronze_data_path)
        / f"{taxi_type}_trips"
        / f"year={year}"
        / f"month={month:02d}"
        / file_name
    )


def build_silver_file_path(
    silver_data_path: str,
    taxi_type: str,
    year: int,
    month: int,
) -> Path:
    """Build output Silver Parquet file path."""
    file_name = f"silver_{taxi_type}_trips_{year}-{month:02d}.parquet"

    return (
        Path(silver_data_path)
        / f"{taxi_type}_trips_cleaned"
        / f"year={year}"
        / f"month={month:02d}"
        / file_name
    )


def build_cleaned_trips_query(bronze_file_path: Path) -> str:
    """
    Build SQL query that cleans Bronze trip data.

    Cleaning rules:
        - pickup and dropoff timestamps must exist
        - dropoff must be after pickup
        - pickup month/year must match source file month/year
        - passenger count must be between 1 and 6
        - trip distance must be greater than 0 and less than or equal to 100 miles
        - trip duration must be between 1 and 180 minutes
        - fare and total amount must be positive
        - pickup and dropoff location IDs must be valid TLC zone IDs
    """
    bronze_path = sql_path(bronze_file_path)

    return f"""
        WITH renamed AS (
            SELECT
                CAST(VendorID AS INTEGER) AS vendor_id,
                CAST(tpep_pickup_datetime AS TIMESTAMP) AS pickup_datetime,
                CAST(tpep_dropoff_datetime AS TIMESTAMP) AS dropoff_datetime,
                CAST(passenger_count AS INTEGER) AS passenger_count,
                CAST(trip_distance AS DOUBLE) AS trip_distance,
                CAST(RatecodeID AS INTEGER) AS rate_code_id,
                CAST(store_and_fwd_flag AS VARCHAR) AS store_and_fwd_flag,
                CAST(PULocationID AS INTEGER) AS pickup_location_id,
                CAST(DOLocationID AS INTEGER) AS dropoff_location_id,
                CAST(payment_type AS INTEGER) AS payment_type,
                CAST(fare_amount AS DOUBLE) AS fare_amount,
                CAST(extra AS DOUBLE) AS extra,
                CAST(mta_tax AS DOUBLE) AS mta_tax,
                CAST(tip_amount AS DOUBLE) AS tip_amount,
                CAST(tolls_amount AS DOUBLE) AS tolls_amount,
                CAST(improvement_surcharge AS DOUBLE) AS improvement_surcharge,
                CAST(total_amount AS DOUBLE) AS total_amount,
                CAST(congestion_surcharge AS DOUBLE) AS congestion_surcharge,
                CAST(Airport_fee AS DOUBLE) AS airport_fee,
                source_taxi_type,
                source_year,
                source_month,
                source_file,
                ingestion_timestamp
            FROM read_parquet('{bronze_path}')
        ),

        enriched AS (
            SELECT
                *,
                date_diff('minute', pickup_datetime, dropoff_datetime) AS trip_duration_minutes,
                CAST(pickup_datetime AS DATE) AS pickup_date,
                EXTRACT(year FROM pickup_datetime) AS pickup_year,
                EXTRACT(month FROM pickup_datetime) AS pickup_month,
                EXTRACT(day FROM pickup_datetime) AS pickup_day,
                EXTRACT(hour FROM pickup_datetime) AS pickup_hour,
                EXTRACT(dow FROM pickup_datetime) AS pickup_day_of_week_num,
                strftime(pickup_datetime, '%A') AS pickup_day_of_week,

                CASE
                    WHEN payment_type = 1 THEN 'Credit Card'
                    WHEN payment_type = 2 THEN 'Cash'
                    WHEN payment_type = 3 THEN 'No Charge'
                    WHEN payment_type = 4 THEN 'Dispute'
                    WHEN payment_type = 5 THEN 'Unknown'
                    WHEN payment_type = 6 THEN 'Voided Trip'
                    ELSE 'Unknown'
                END AS payment_type_name,

                CASE
                    WHEN rate_code_id = 1 THEN 'Standard Rate'
                    WHEN rate_code_id = 2 THEN 'JFK'
                    WHEN rate_code_id = 3 THEN 'Newark'
                    WHEN rate_code_id = 4 THEN 'Nassau or Westchester'
                    WHEN rate_code_id = 5 THEN 'Negotiated Fare'
                    WHEN rate_code_id = 6 THEN 'Group Ride'
                    WHEN rate_code_id = 99 THEN 'Unknown'
                    ELSE 'Other'
                END AS rate_code_name,

                CASE
                    WHEN pickup_location_id IN (1, 132, 138)
                      OR dropoff_location_id IN (1, 132, 138)
                    THEN TRUE
                    ELSE FALSE
                END AS is_airport_trip,

                ROUND(total_amount / NULLIF(trip_distance, 0), 2) AS revenue_per_mile,
                ROUND(fare_amount / NULLIF(trip_distance, 0), 2) AS fare_per_mile,
                ROUND(tip_amount / NULLIF(fare_amount, 0), 4) AS tip_rate,
                ROUND(trip_distance / NULLIF(date_diff('minute', pickup_datetime, dropoff_datetime) / 60.0, 0), 2)
                    AS average_speed_mph
            FROM renamed
        ),

        cleaned AS (
            SELECT
                md5(
                    COALESCE(CAST(vendor_id AS VARCHAR), '') || '|' ||
                    COALESCE(CAST(pickup_datetime AS VARCHAR), '') || '|' ||
                    COALESCE(CAST(dropoff_datetime AS VARCHAR), '') || '|' ||
                    COALESCE(CAST(pickup_location_id AS VARCHAR), '') || '|' ||
                    COALESCE(CAST(dropoff_location_id AS VARCHAR), '') || '|' ||
                    COALESCE(CAST(total_amount AS VARCHAR), '')
                ) AS trip_id,

                vendor_id,
                pickup_datetime,
                dropoff_datetime,
                pickup_date,
                pickup_year,
                pickup_month,
                pickup_day,
                pickup_hour,
                pickup_day_of_week_num,
                pickup_day_of_week,

                passenger_count,
                trip_distance,
                trip_duration_minutes,
                average_speed_mph,

                pickup_location_id,
                dropoff_location_id,

                rate_code_id,
                rate_code_name,
                store_and_fwd_flag,

                payment_type,
                payment_type_name,

                fare_amount,
                extra,
                mta_tax,
                tip_amount,
                tolls_amount,
                improvement_surcharge,
                congestion_surcharge,
                airport_fee,
                total_amount,

                revenue_per_mile,
                fare_per_mile,
                tip_rate,
                is_airport_trip,

                source_taxi_type,
                source_year,
                source_month,
                source_file,
                ingestion_timestamp,
                current_timestamp AS silver_processed_timestamp

            FROM enriched
            WHERE pickup_datetime IS NOT NULL
              AND dropoff_datetime IS NOT NULL
              AND dropoff_datetime > pickup_datetime
              AND pickup_year = source_year
              AND pickup_month = source_month
              AND passenger_count BETWEEN 1 AND 6
              AND trip_distance > 0
              AND trip_distance <= 100
              AND trip_duration_minutes BETWEEN 1 AND 180
              AND fare_amount > 0
              AND total_amount > 0
              AND pickup_location_id BETWEEN 1 AND 265
              AND dropoff_location_id BETWEEN 1 AND 265
              AND payment_type BETWEEN 1 AND 6
        )

        SELECT *
        FROM cleaned
    """


def write_silver_file(
    bronze_file_path: Path,
    silver_file_path: Path,
    overwrite: bool = False,
) -> tuple[int, int, int]:
    """Read one Bronze file, clean it, and write one Silver file."""
    if not bronze_file_path.exists():
        raise FileNotFoundError(f"Bronze file not found: {bronze_file_path}")

    silver_file_path.parent.mkdir(parents=True, exist_ok=True)

    if silver_file_path.exists() and not overwrite:
        print(f"[SKIP] Silver file already exists: {silver_file_path}")

        con = duckdb.connect(database=":memory:")
        bronze_rows = con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{sql_path(bronze_file_path)}')"
        ).fetchone()[0]
        silver_rows = con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{sql_path(silver_file_path)}')"
        ).fetchone()[0]
        con.close()

        return bronze_rows, silver_rows, bronze_rows - silver_rows

    temp_file_path = silver_file_path.with_name(
        silver_file_path.stem + ".part.parquet"
    )

    if temp_file_path.exists():
        temp_file_path.unlink()

    if silver_file_path.exists() and overwrite:
        silver_file_path.unlink()

    print(f"[SILVER] Reading: {bronze_file_path}")
    print(f"[SILVER] Writing: {silver_file_path}")

    con = duckdb.connect(database=":memory:")

    bronze_rows = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{sql_path(bronze_file_path)}')"
    ).fetchone()[0]

    cleaned_query = build_cleaned_trips_query(bronze_file_path)

    copy_query = f"""
        COPY (
            {cleaned_query}
        )
        TO '{sql_path(temp_file_path)}'
        (
            FORMAT PARQUET,
            COMPRESSION ZSTD
        );
    """

    con.execute(copy_query)

    temp_file_path.rename(silver_file_path)

    silver_rows = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{sql_path(silver_file_path)}')"
    ).fetchone()[0]

    con.close()

    dropped_rows = bronze_rows - silver_rows
    drop_rate = dropped_rows / bronze_rows * 100 if bronze_rows else 0

    print(f"[SUCCESS] Bronze rows: {bronze_rows:,}")
    print(f"[SUCCESS] Silver rows: {silver_rows:,}")
    print(f"[SUCCESS] Dropped rows: {dropped_rows:,} ({drop_rate:.2f}%)")

    return bronze_rows, silver_rows, dropped_rows


def build_silver_layer(overwrite: bool = False) -> None:
    """Build Silver layer for all configured year-month combinations."""
    config = load_config()

    taxi_type = config["data"]["taxi_type"]
    years = config["data"]["years"]
    months = config["data"]["months"]

    bronze_data_path = config["paths"]["bronze_data"]
    silver_data_path = config["paths"]["silver_data"]

    print("=" * 80)
    print("TripFlow Silver Layer Build")
    print("=" * 80)
    print(f"Taxi type: {taxi_type}")
    print(f"Years: {years}")
    print(f"Months: {months}")
    print(f"Overwrite: {overwrite}")
    print("-" * 80)

    total_bronze_rows = 0
    total_silver_rows = 0
    total_dropped_rows = 0

    for year in years:
        for month in months:
            bronze_file_path = build_bronze_file_path(
                bronze_data_path=bronze_data_path,
                taxi_type=taxi_type,
                year=year,
                month=month,
            )

            silver_file_path = build_silver_file_path(
                silver_data_path=silver_data_path,
                taxi_type=taxi_type,
                year=year,
                month=month,
            )

            bronze_rows, silver_rows, dropped_rows = write_silver_file(
                bronze_file_path=bronze_file_path,
                silver_file_path=silver_file_path,
                overwrite=overwrite,
            )

            total_bronze_rows += bronze_rows
            total_silver_rows += silver_rows
            total_dropped_rows += dropped_rows

    total_drop_rate = (
        total_dropped_rows / total_bronze_rows * 100
        if total_bronze_rows
        else 0
    )

    print("-" * 80)
    print("[DONE] Silver layer completed.")
    print(f"Total Bronze rows:  {total_bronze_rows:,}")
    print(f"Total Silver rows:  {total_silver_rows:,}")
    print(f"Total Dropped rows: {total_dropped_rows:,} ({total_drop_rate:.2f}%)")


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="Build TripFlow Silver layer.")

    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing Silver files.",
    )

    return parser.parse_args()


if __name__ == "__main__":
    try:
        args = parse_args()
        build_silver_layer(overwrite=args.overwrite)
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)