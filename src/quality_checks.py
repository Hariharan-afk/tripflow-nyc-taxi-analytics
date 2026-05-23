"""
Data quality checks for TripFlow.

This module validates the DuckDB warehouse after the pipeline has run.

Run:
    python -m src.quality_checks
"""

from pathlib import Path
import sys
import duckdb


WAREHOUSE_PATH = Path("warehouse/tripflow.duckdb")


REQUIRED_TABLES = [
    "silver_yellow_trips",
    "mart_daily_revenue",
    "mart_hourly_demand",
    "mart_payment_summary",
    "mart_zone_performance",
    "mart_airport_trips",
]


REQUIRED_VIEWS = [
    "vw_overall_kpis",
    "vw_monthly_kpis",
    "vw_daily_revenue",
    "vw_payment_mix",
    "vw_top_pickup_zones",
]


def run_check(check_name: str, passed: bool, details: str = "") -> bool:
    """Print one quality check result."""
    status = "PASS" if passed else "FAIL"
    message = f"[{status}] {check_name}"

    if details:
        message += f" - {details}"

    print(message)
    return passed


def get_table_names(con: duckdb.DuckDBPyConnection) -> set[str]:
    """Return all table/view names available in the warehouse."""
    result = con.execute("SHOW TABLES").fetchall()
    return {row[0] for row in result}


def table_row_count(con: duckdb.DuckDBPyConnection, table_name: str) -> int:
    """Return row count for a table."""
    return con.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]


def run_quality_checks() -> bool:
    """Run all quality checks and return True only if all checks pass."""
    print("=" * 80)
    print("TripFlow Data Quality Checks")
    print("=" * 80)

    all_checks_passed = []

    warehouse_exists = WAREHOUSE_PATH.exists()
    all_checks_passed.append(
        run_check(
            "Warehouse file exists",
            warehouse_exists,
            str(WAREHOUSE_PATH),
        )
    )

    if not warehouse_exists:
        return False

    con = duckdb.connect(str(WAREHOUSE_PATH), read_only=True)

    available_objects = get_table_names(con)

    for table_name in REQUIRED_TABLES:
        all_checks_passed.append(
            run_check(
                f"Required table exists: {table_name}",
                table_name in available_objects,
            )
        )

    for view_name in REQUIRED_VIEWS:
        all_checks_passed.append(
            run_check(
                f"Required view exists: {view_name}",
                view_name in available_objects,
            )
        )

    if not all(table in available_objects for table in REQUIRED_TABLES):
        con.close()
        return False

    silver_rows = table_row_count(con, "silver_yellow_trips")
    all_checks_passed.append(
        run_check(
            "Silver table has records",
            silver_rows > 0,
            f"{silver_rows:,} rows",
        )
    )

    for table_name in REQUIRED_TABLES[1:]:
        row_count = table_row_count(con, table_name)
        all_checks_passed.append(
            run_check(
                f"{table_name} has records",
                row_count > 0,
                f"{row_count:,} rows",
            )
        )

    silver_quality = con.execute(
        """
        SELECT
            SUM(CASE WHEN pickup_datetime IS NULL THEN 1 ELSE 0 END) AS null_pickup_datetime,
            SUM(CASE WHEN dropoff_datetime IS NULL THEN 1 ELSE 0 END) AS null_dropoff_datetime,
            SUM(CASE WHEN dropoff_datetime <= pickup_datetime THEN 1 ELSE 0 END) AS invalid_time_order,
            SUM(CASE WHEN trip_distance <= 0 THEN 1 ELSE 0 END) AS invalid_distance,
            SUM(CASE WHEN trip_duration_minutes NOT BETWEEN 1 AND 180 THEN 1 ELSE 0 END) AS invalid_duration,
            SUM(CASE WHEN passenger_count NOT BETWEEN 1 AND 6 THEN 1 ELSE 0 END) AS invalid_passenger_count,
            SUM(CASE WHEN fare_amount <= 0 THEN 1 ELSE 0 END) AS invalid_fare_amount,
            SUM(CASE WHEN total_amount <= 0 THEN 1 ELSE 0 END) AS invalid_total_amount,
            SUM(CASE WHEN pickup_location_id NOT BETWEEN 1 AND 265 THEN 1 ELSE 0 END) AS invalid_pickup_location,
            SUM(CASE WHEN dropoff_location_id NOT BETWEEN 1 AND 265 THEN 1 ELSE 0 END) AS invalid_dropoff_location,
            SUM(CASE WHEN payment_type NOT BETWEEN 1 AND 6 THEN 1 ELSE 0 END) AS invalid_payment_type
        FROM silver_yellow_trips
        """
    ).fetchdf()

    for column in silver_quality.columns:
        invalid_count = int(silver_quality[column].iloc[0])
        all_checks_passed.append(
            run_check(
                f"Silver constraint: {column}",
                invalid_count == 0,
                f"{invalid_count:,} invalid rows",
            )
        )

    duplicate_trip_ids = con.execute(
        """
        SELECT COUNT(*) AS duplicate_trip_ids
        FROM (
            SELECT trip_id
            FROM silver_yellow_trips
            GROUP BY trip_id
            HAVING COUNT(*) > 1
        )
        """
    ).fetchone()[0]

    all_checks_passed.append(
        run_check(
            "No duplicate trip IDs",
            duplicate_trip_ids == 0,
            f"{duplicate_trip_ids:,} duplicate IDs",
        )
    )

    kpi_validation = con.execute(
        """
        SELECT
            total_trips,
            gross_revenue,
            avg_trip_amount,
            avg_trip_distance,
            airport_trips
        FROM vw_overall_kpis
        """
    ).fetchone()

    total_trips, gross_revenue, avg_trip_amount, avg_trip_distance, airport_trips = kpi_validation

    all_checks_passed.append(
        run_check(
            "Overall KPI total trips matches Silver table",
            int(total_trips) == int(silver_rows),
            f"KPI={int(total_trips):,}, Silver={int(silver_rows):,}",
        )
    )

    all_checks_passed.append(
        run_check(
            "Overall KPI gross revenue is positive",
            gross_revenue > 0,
            f"${gross_revenue:,.2f}",
        )
    )

    all_checks_passed.append(
        run_check(
            "Average trip amount is positive",
            avg_trip_amount > 0,
            f"${avg_trip_amount:,.2f}",
        )
    )

    all_checks_passed.append(
        run_check(
            "Average trip distance is positive",
            avg_trip_distance > 0,
            f"{avg_trip_distance:.2f} miles",
        )
    )

    all_checks_passed.append(
        run_check(
            "Airport trips are available",
            airport_trips > 0,
            f"{int(airport_trips):,} trips",
        )
    )

    con.close()

    print("-" * 80)

    passed = all(all_checks_passed)

    if passed:
        print("[DONE] All data quality checks passed.")
    else:
        print("[ERROR] One or more data quality checks failed.")

    return passed


if __name__ == "__main__":
    checks_passed = run_quality_checks()

    if not checks_passed:
        sys.exit(1)