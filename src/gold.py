"""
Gold layer builder for TripFlow.

The Gold layer reads cleaned Silver taxi trips and creates analytics-ready
business marts for dashboarding and reporting.

Example:
    python -m src.gold
    python -m src.gold --overwrite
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


def build_silver_glob_path(silver_data_path: str, taxi_type: str) -> str:
    """Build glob path for all Silver Parquet files."""
    path = Path(silver_data_path) / f"{taxi_type}_trips_cleaned" / "**" / "*.parquet"
    return sql_path(path)


def write_gold_mart(
    con: duckdb.DuckDBPyConnection,
    mart_name: str,
    query: str,
    gold_data_path: str,
    overwrite: bool = False,
) -> int:
    """Write one Gold mart as a Parquet file."""
    output_dir = Path(gold_data_path) / mart_name
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / f"{mart_name}.parquet"
    temp_path = output_dir / f"{mart_name}.part.parquet"

    if output_path.exists() and not overwrite:
        print(f"[SKIP] Gold mart already exists: {output_path}")
        row_count = con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{sql_path(output_path)}')"
        ).fetchone()[0]
        return row_count

    if temp_path.exists():
        temp_path.unlink()

    if output_path.exists() and overwrite:
        output_path.unlink()

    print(f"[GOLD] Writing mart: {mart_name}")
    print(f"[GOLD] Target: {output_path}")

    copy_query = f"""
        COPY (
            {query}
        )
        TO '{sql_path(temp_path)}'
        (
            FORMAT PARQUET,
            COMPRESSION ZSTD
        );
    """

    con.execute(copy_query)
    temp_path.rename(output_path)

    row_count = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{sql_path(output_path)}')"
    ).fetchone()[0]

    print(f"[SUCCESS] {mart_name}: {row_count:,} rows")
    return row_count


def build_gold_queries(silver_path: str) -> dict[str, str]:
    """Create SQL queries for Gold marts."""
    return {
        "mart_daily_revenue": f"""
            SELECT
                pickup_date,
                pickup_year,
                pickup_month,
                pickup_day_of_week_num,
                pickup_day_of_week,

                COUNT(*) AS trip_count,
                SUM(passenger_count) AS total_passengers,

                ROUND(SUM(trip_distance), 2) AS total_trip_distance,
                ROUND(SUM(trip_duration_minutes), 2) AS total_trip_duration_minutes,

                ROUND(SUM(total_amount), 2) AS gross_revenue,
                ROUND(SUM(fare_amount), 2) AS fare_revenue,
                ROUND(SUM(tip_amount), 2) AS tip_revenue,
                ROUND(SUM(tolls_amount), 2) AS tolls_revenue,

                ROUND(AVG(total_amount), 2) AS avg_total_amount,
                ROUND(AVG(fare_amount), 2) AS avg_fare_amount,
                ROUND(AVG(tip_amount), 2) AS avg_tip_amount,
                ROUND(AVG(trip_distance), 2) AS avg_trip_distance,
                ROUND(AVG(trip_duration_minutes), 2) AS avg_trip_duration_minutes,
                ROUND(AVG(revenue_per_mile), 2) AS avg_revenue_per_mile,
                ROUND(AVG(tip_rate), 4) AS avg_tip_rate,

                SUM(CASE WHEN payment_type_name = 'Credit Card' THEN 1 ELSE 0 END) AS credit_card_trips,
                SUM(CASE WHEN payment_type_name = 'Cash' THEN 1 ELSE 0 END) AS cash_trips,
                SUM(CASE WHEN is_airport_trip THEN 1 ELSE 0 END) AS airport_trips,

                current_timestamp AS gold_processed_timestamp

            FROM read_parquet('{silver_path}')
            GROUP BY
                pickup_date,
                pickup_year,
                pickup_month,
                pickup_day_of_week_num,
                pickup_day_of_week
            ORDER BY pickup_date
        """,

        "mart_hourly_demand": f"""
            SELECT
                pickup_year,
                pickup_month,
                pickup_day_of_week_num,
                pickup_day_of_week,
                pickup_hour,

                COUNT(*) AS trip_count,
                ROUND(SUM(total_amount), 2) AS gross_revenue,
                ROUND(AVG(total_amount), 2) AS avg_total_amount,
                ROUND(AVG(trip_distance), 2) AS avg_trip_distance,
                ROUND(AVG(trip_duration_minutes), 2) AS avg_trip_duration_minutes,
                ROUND(AVG(average_speed_mph), 2) AS avg_speed_mph,

                SUM(CASE WHEN is_airport_trip THEN 1 ELSE 0 END) AS airport_trips,
                SUM(CASE WHEN payment_type_name = 'Credit Card' THEN 1 ELSE 0 END) AS credit_card_trips,
                SUM(CASE WHEN payment_type_name = 'Cash' THEN 1 ELSE 0 END) AS cash_trips,

                current_timestamp AS gold_processed_timestamp

            FROM read_parquet('{silver_path}')
            GROUP BY
                pickup_year,
                pickup_month,
                pickup_day_of_week_num,
                pickup_day_of_week,
                pickup_hour
            ORDER BY
                pickup_year,
                pickup_month,
                pickup_day_of_week_num,
                pickup_hour
        """,

        "mart_payment_summary": f"""
            SELECT
                pickup_year,
                pickup_month,
                payment_type,
                payment_type_name,

                COUNT(*) AS trip_count,
                ROUND(SUM(total_amount), 2) AS gross_revenue,
                ROUND(SUM(fare_amount), 2) AS fare_revenue,
                ROUND(SUM(tip_amount), 2) AS tip_revenue,

                ROUND(AVG(total_amount), 2) AS avg_total_amount,
                ROUND(AVG(fare_amount), 2) AS avg_fare_amount,
                ROUND(AVG(tip_amount), 2) AS avg_tip_amount,
                ROUND(AVG(tip_rate), 4) AS avg_tip_rate,
                ROUND(AVG(trip_distance), 2) AS avg_trip_distance,

                ROUND(
                    COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (
                        PARTITION BY pickup_year, pickup_month
                    ),
                    2
                ) AS monthly_trip_share_pct,

                current_timestamp AS gold_processed_timestamp

            FROM read_parquet('{silver_path}')
            GROUP BY
                pickup_year,
                pickup_month,
                payment_type,
                payment_type_name
            ORDER BY
                pickup_year,
                pickup_month,
                trip_count DESC
        """,

        "mart_zone_performance": f"""
            SELECT
                pickup_location_id,

                COUNT(*) AS pickup_trip_count,
                COUNT(DISTINCT dropoff_location_id) AS unique_dropoff_locations,

                ROUND(SUM(total_amount), 2) AS gross_revenue,
                ROUND(SUM(fare_amount), 2) AS fare_revenue,
                ROUND(SUM(tip_amount), 2) AS tip_revenue,

                ROUND(AVG(total_amount), 2) AS avg_total_amount,
                ROUND(AVG(trip_distance), 2) AS avg_trip_distance,
                ROUND(AVG(trip_duration_minutes), 2) AS avg_trip_duration_minutes,
                ROUND(AVG(revenue_per_mile), 2) AS avg_revenue_per_mile,
                ROUND(AVG(tip_rate), 4) AS avg_tip_rate,

                SUM(CASE WHEN is_airport_trip THEN 1 ELSE 0 END) AS airport_trips,
                SUM(CASE WHEN payment_type_name = 'Credit Card' THEN 1 ELSE 0 END) AS credit_card_trips,
                SUM(CASE WHEN payment_type_name = 'Cash' THEN 1 ELSE 0 END) AS cash_trips,

                current_timestamp AS gold_processed_timestamp

            FROM read_parquet('{silver_path}')
            GROUP BY pickup_location_id
            ORDER BY pickup_trip_count DESC
        """,

        "mart_airport_trips": f"""
            SELECT
                pickup_year,
                pickup_month,
                pickup_date,
                pickup_hour,

                COUNT(*) AS airport_trip_count,
                ROUND(SUM(total_amount), 2) AS airport_gross_revenue,
                ROUND(SUM(fare_amount), 2) AS airport_fare_revenue,
                ROUND(SUM(tip_amount), 2) AS airport_tip_revenue,

                ROUND(AVG(total_amount), 2) AS avg_airport_total_amount,
                ROUND(AVG(trip_distance), 2) AS avg_airport_trip_distance,
                ROUND(AVG(trip_duration_minutes), 2) AS avg_airport_duration_minutes,
                ROUND(AVG(tip_rate), 4) AS avg_airport_tip_rate,

                current_timestamp AS gold_processed_timestamp

            FROM read_parquet('{silver_path}')
            WHERE is_airport_trip = TRUE
            GROUP BY
                pickup_year,
                pickup_month,
                pickup_date,
                pickup_hour
            ORDER BY
                pickup_date,
                pickup_hour
        """,
    }


def build_gold_layer(overwrite: bool = False) -> None:
    """Build all Gold marts."""
    config = load_config()

    taxi_type = config["data"]["taxi_type"]
    silver_data_path = config["paths"]["silver_data"]
    gold_data_path = config["paths"]["gold_data"]

    silver_path = build_silver_glob_path(
        silver_data_path=silver_data_path,
        taxi_type=taxi_type,
    )

    print("=" * 80)
    print("TripFlow Gold Layer Build")
    print("=" * 80)
    print(f"Taxi type: {taxi_type}")
    print(f"Silver source: {silver_path}")
    print(f"Gold target: {gold_data_path}")
    print(f"Overwrite: {overwrite}")
    print("-" * 80)

    con = duckdb.connect(database=":memory:")

    silver_rows = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{silver_path}')"
    ).fetchone()[0]

    print(f"[SOURCE] Silver rows available: {silver_rows:,}")
    print("-" * 80)

    gold_queries = build_gold_queries(silver_path)

    mart_counts = {}

    for mart_name, query in gold_queries.items():
        row_count = write_gold_mart(
            con=con,
            mart_name=mart_name,
            query=query,
            gold_data_path=gold_data_path,
            overwrite=overwrite,
        )
        mart_counts[mart_name] = row_count

    con.close()

    print("-" * 80)
    print("[DONE] Gold layer completed.")
    for mart_name, row_count in mart_counts.items():
        print(f"{mart_name}: {row_count:,} rows")


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="Build TripFlow Gold layer.")

    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing Gold marts.",
    )

    return parser.parse_args()


if __name__ == "__main__":
    try:
        args = parse_args()
        build_gold_layer(overwrite=args.overwrite)
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)