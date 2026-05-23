"""
Build DuckDB analytical warehouse for TripFlow.

This script loads Silver and Gold Parquet outputs into a local DuckDB database
and creates dashboard-ready analytical views.

Example:
    python -m src.build_warehouse
    python -m src.build_warehouse --overwrite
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


def sql_path(path: Path | str) -> str:
    """Convert local path into a DuckDB-safe SQL string path."""
    return str(path).replace("\\", "/").replace("'", "''")


def build_warehouse(overwrite: bool = False) -> None:
    """Build DuckDB warehouse from Silver and Gold Parquet files."""
    config = load_config()

    taxi_type = config["data"]["taxi_type"]
    silver_data_path = config["paths"]["silver_data"]
    gold_data_path = config["paths"]["gold_data"]
    warehouse_path = Path(config["paths"]["warehouse"])

    warehouse_path.parent.mkdir(parents=True, exist_ok=True)

    if warehouse_path.exists() and overwrite:
        warehouse_path.unlink()
        print(f"[OVERWRITE] Removed existing warehouse: {warehouse_path}")

    silver_path = sql_path(
        Path(silver_data_path) / f"{taxi_type}_trips_cleaned" / "**" / "*.parquet"
    )

    gold_paths = {
        "mart_daily_revenue": sql_path(
            Path(gold_data_path) / "mart_daily_revenue" / "mart_daily_revenue.parquet"
        ),
        "mart_hourly_demand": sql_path(
            Path(gold_data_path) / "mart_hourly_demand" / "mart_hourly_demand.parquet"
        ),
        "mart_payment_summary": sql_path(
            Path(gold_data_path) / "mart_payment_summary" / "mart_payment_summary.parquet"
        ),
        "mart_zone_performance": sql_path(
            Path(gold_data_path) / "mart_zone_performance" / "mart_zone_performance.parquet"
        ),
        "mart_airport_trips": sql_path(
            Path(gold_data_path) / "mart_airport_trips" / "mart_airport_trips.parquet"
        ),
    }

    print("=" * 80)
    print("TripFlow DuckDB Warehouse Build")
    print("=" * 80)
    print(f"Warehouse: {warehouse_path}")
    print(f"Silver source: {silver_path}")
    print("-" * 80)

    con = duckdb.connect(str(warehouse_path))

    print("[WAREHOUSE] Creating Silver table...")
    con.execute(
        f"""
        CREATE OR REPLACE TABLE silver_yellow_trips AS
        SELECT *
        FROM read_parquet('{silver_path}');
        """
    )

    for table_name, parquet_path in gold_paths.items():
        print(f"[WAREHOUSE] Creating Gold table: {table_name}")
        con.execute(
            f"""
            CREATE OR REPLACE TABLE {table_name} AS
            SELECT *
            FROM read_parquet('{parquet_path}');
            """
        )

    print("[WAREHOUSE] Creating analytical views...")

    con.execute(
        """
        CREATE OR REPLACE VIEW vw_overall_kpis AS
        SELECT
            COUNT(*) AS total_trips,
            ROUND(SUM(total_amount), 2) AS gross_revenue,
            ROUND(AVG(total_amount), 2) AS avg_trip_amount,
            ROUND(AVG(trip_distance), 2) AS avg_trip_distance,
            ROUND(AVG(trip_duration_minutes), 2) AS avg_trip_duration_minutes,
            ROUND(AVG(revenue_per_mile), 2) AS avg_revenue_per_mile,
            ROUND(AVG(tip_rate), 4) AS avg_tip_rate,
            SUM(CASE WHEN is_airport_trip THEN 1 ELSE 0 END) AS airport_trips,
            ROUND(
                SUM(CASE WHEN is_airport_trip THEN 1 ELSE 0 END) * 100.0 / COUNT(*),
                2
            ) AS airport_trip_share_pct
        FROM silver_yellow_trips;
        """
    )

    con.execute(
        """
        CREATE OR REPLACE VIEW vw_monthly_kpis AS
        SELECT
            pickup_year,
            pickup_month,
            COUNT(*) AS total_trips,
            ROUND(SUM(total_amount), 2) AS gross_revenue,
            ROUND(AVG(total_amount), 2) AS avg_trip_amount,
            ROUND(AVG(trip_distance), 2) AS avg_trip_distance,
            ROUND(AVG(tip_rate), 4) AS avg_tip_rate,
            SUM(CASE WHEN is_airport_trip THEN 1 ELSE 0 END) AS airport_trips
        FROM silver_yellow_trips
        GROUP BY pickup_year, pickup_month
        ORDER BY pickup_year, pickup_month;
        """
    )

    con.execute(
        """
        CREATE OR REPLACE VIEW vw_daily_revenue AS
        SELECT
            pickup_date,
            pickup_month,
            pickup_day_of_week,
            trip_count,
            gross_revenue,
            avg_total_amount,
            avg_trip_distance,
            airport_trips
        FROM mart_daily_revenue
        ORDER BY pickup_date;
        """
    )

    con.execute(
        """
        CREATE OR REPLACE VIEW vw_payment_mix AS
        SELECT
            pickup_month,
            payment_type_name,
            trip_count,
            gross_revenue,
            avg_tip_rate,
            monthly_trip_share_pct
        FROM mart_payment_summary
        ORDER BY pickup_month, trip_count DESC;
        """
    )

    con.execute(
        """
        CREATE OR REPLACE VIEW vw_top_pickup_zones AS
        SELECT
            pickup_location_id,
            pickup_trip_count,
            gross_revenue,
            avg_total_amount,
            avg_trip_distance,
            avg_revenue_per_mile,
            airport_trips
        FROM mart_zone_performance
        ORDER BY pickup_trip_count DESC;
        """
    )

    print("[WAREHOUSE] Running row-count validation...")

    validation_tables = [
        "silver_yellow_trips",
        "mart_daily_revenue",
        "mart_hourly_demand",
        "mart_payment_summary",
        "mart_zone_performance",
        "mart_airport_trips",
    ]

    for table_name in validation_tables:
        row_count = con.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
        print(f"{table_name}: {row_count:,} rows")

    con.close()

    print("-" * 80)
    print("[DONE] DuckDB warehouse build completed successfully.")


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="Build TripFlow DuckDB warehouse.")

    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing DuckDB warehouse file.",
    )

    return parser.parse_args()


if __name__ == "__main__":
    try:
        args = parse_args()
        build_warehouse(overwrite=args.overwrite)
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)