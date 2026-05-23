"""
Verify DuckDB warehouse tables and views.

Run:
    python -m src.verify_warehouse
"""

import duckdb


WAREHOUSE_PATH = "warehouse/tripflow.duckdb"


TABLES = [
    "silver_yellow_trips",
    "mart_daily_revenue",
    "mart_hourly_demand",
    "mart_payment_summary",
    "mart_zone_performance",
    "mart_airport_trips",
]

VIEWS = [
    "vw_overall_kpis",
    "vw_monthly_kpis",
    "vw_daily_revenue",
    "vw_payment_mix",
    "vw_top_pickup_zones",
]


def main():
    con = duckdb.connect(WAREHOUSE_PATH)

    print("=" * 80)
    print("DuckDB Warehouse Tables")
    print("=" * 80)

    tables = con.execute("SHOW TABLES").fetchdf()
    print(tables)

    print("\n" + "=" * 80)
    print("Warehouse Row Counts")
    print("=" * 80)

    for table_name in TABLES:
        row_count = con.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
        print(f"{table_name}: {row_count:,} rows")

    print("\n" + "=" * 80)
    print("Overall KPIs")
    print("=" * 80)

    overall_kpis = con.execute(
        """
        SELECT *
        FROM vw_overall_kpis
        """
    ).fetchdf()

    print(overall_kpis)

    print("\n" + "=" * 80)
    print("Monthly KPIs")
    print("=" * 80)

    monthly_kpis = con.execute(
        """
        SELECT *
        FROM vw_monthly_kpis
        """
    ).fetchdf()

    print(monthly_kpis)

    print("\n" + "=" * 80)
    print("Top Pickup Zones")
    print("=" * 80)

    top_zones = con.execute(
        """
        SELECT *
        FROM vw_top_pickup_zones
        LIMIT 10
        """
    ).fetchdf()

    print(top_zones)

    print("\n" + "=" * 80)
    print("Payment Mix")
    print("=" * 80)

    payment_mix = con.execute(
        """
        SELECT *
        FROM vw_payment_mix
        """
    ).fetchdf()

    print(payment_mix)

    con.close()


if __name__ == "__main__":
    main()