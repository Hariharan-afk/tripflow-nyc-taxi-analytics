"""
Bronze layer builder for TripFlow.

The Bronze layer reads raw NYC TLC Parquet files and writes standardized
source-preserving Parquet files with ingestion metadata.

Example:
    python -m src.bronze
    python -m src.bronze --overwrite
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
    """
    Convert a local path into a DuckDB-safe SQL string path.

    This helps avoid Windows backslash issues inside SQL strings.
    """
    return str(path).replace("\\", "/").replace("'", "''")


def build_raw_file_path(raw_data_path: str, taxi_type: str, year: int, month: int) -> Path:
    """Build expected raw Parquet file path."""
    file_name = f"{taxi_type}_tripdata_{year}-{month:02d}.parquet"

    return (
        Path(raw_data_path)
        / taxi_type
        / f"year={year}"
        / f"month={month:02d}"
        / file_name
    )


def build_bronze_file_path(
    bronze_data_path: str,
    taxi_type: str,
    year: int,
    month: int,
) -> Path:
    """Build output Bronze Parquet file path."""
    file_name = f"bronze_{taxi_type}_trips_{year}-{month:02d}.parquet"

    return (
        Path(bronze_data_path)
        / f"{taxi_type}_trips"
        / f"year={year}"
        / f"month={month:02d}"
        / file_name
    )


def write_bronze_file(
    raw_file_path: Path,
    bronze_file_path: Path,
    taxi_type: str,
    year: int,
    month: int,
    overwrite: bool = False,
) -> int:
    """
    Read one raw Parquet file and write one Bronze Parquet file.

    Bronze keeps all source columns and adds:
        - source_taxi_type
        - source_year
        - source_month
        - source_file
        - ingestion_timestamp
    """
    if not raw_file_path.exists():
        raise FileNotFoundError(f"Raw file not found: {raw_file_path}")

    bronze_file_path.parent.mkdir(parents=True, exist_ok=True)

    if bronze_file_path.exists() and not overwrite:
        print(f"[SKIP] Bronze file already exists: {bronze_file_path}")
        row_count = duckdb.sql(
            f"SELECT COUNT(*) FROM read_parquet('{sql_path(bronze_file_path)}')"
        ).fetchone()[0]
        return row_count

    temp_file_path = bronze_file_path.with_name(
        bronze_file_path.stem + ".part.parquet"
    )

    if temp_file_path.exists():
        temp_file_path.unlink()

    if bronze_file_path.exists() and overwrite:
        bronze_file_path.unlink()

    print(f"[BRONZE] Reading: {raw_file_path}")
    print(f"[BRONZE] Writing: {bronze_file_path}")

    con = duckdb.connect(database=":memory:")

    copy_query = f"""
        COPY (
            SELECT
                *,
                '{taxi_type}' AS source_taxi_type,
                {year} AS source_year,
                {month} AS source_month,
                '{raw_file_path.name}' AS source_file,
                current_timestamp AS ingestion_timestamp
            FROM read_parquet('{sql_path(raw_file_path)}')
        )
        TO '{sql_path(temp_file_path)}'
        (
            FORMAT PARQUET,
            COMPRESSION ZSTD
        );
    """

    con.execute(copy_query)

    temp_file_path.rename(bronze_file_path)

    row_count = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{sql_path(bronze_file_path)}')"
    ).fetchone()[0]

    con.close()

    print(f"[SUCCESS] Rows written: {row_count:,}")
    return row_count


def build_bronze_layer(overwrite: bool = False) -> None:
    """Build Bronze layer for all configured year-month combinations."""
    config = load_config()

    taxi_type = config["data"]["taxi_type"]
    years = config["data"]["years"]
    months = config["data"]["months"]

    raw_data_path = config["paths"]["raw_data"]
    bronze_data_path = config["paths"]["bronze_data"]

    print("=" * 80)
    print("TripFlow Bronze Layer Build")
    print("=" * 80)
    print(f"Taxi type: {taxi_type}")
    print(f"Years: {years}")
    print(f"Months: {months}")
    print(f"Overwrite: {overwrite}")
    print("-" * 80)

    total_rows = 0

    for year in years:
        for month in months:
            raw_file_path = build_raw_file_path(
                raw_data_path=raw_data_path,
                taxi_type=taxi_type,
                year=year,
                month=month,
            )

            bronze_file_path = build_bronze_file_path(
                bronze_data_path=bronze_data_path,
                taxi_type=taxi_type,
                year=year,
                month=month,
            )

            rows_written = write_bronze_file(
                raw_file_path=raw_file_path,
                bronze_file_path=bronze_file_path,
                taxi_type=taxi_type,
                year=year,
                month=month,
                overwrite=overwrite,
            )

            total_rows += rows_written

    print("-" * 80)
    print(f"[DONE] Bronze layer completed. Total rows available: {total_rows:,}")


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="Build TripFlow Bronze layer.")

    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing Bronze files.",
    )

    return parser.parse_args()


if __name__ == "__main__":
    try:
        args = parse_args()
        build_bronze_layer(overwrite=args.overwrite)
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)