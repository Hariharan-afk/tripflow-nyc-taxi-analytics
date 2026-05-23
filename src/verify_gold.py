"""
Verify Gold layer marts.

Run:
    python -m src.verify_gold
"""

import duckdb


GOLD_MARTS = {
    "mart_daily_revenue": "data/gold/mart_daily_revenue/mart_daily_revenue.parquet",
    "mart_hourly_demand": "data/gold/mart_hourly_demand/mart_hourly_demand.parquet",
    "mart_payment_summary": "data/gold/mart_payment_summary/mart_payment_summary.parquet",
    "mart_zone_performance": "data/gold/mart_zone_performance/mart_zone_performance.parquet",
    "mart_airport_trips": "data/gold/mart_airport_trips/mart_airport_trips.parquet",
}


def main():
    con = duckdb.connect()

    print("=" * 80)
    print("Gold Mart Row Counts")
    print("=" * 80)

    for mart_name, mart_path in GOLD_MARTS.items():
        row_count = con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{mart_path}')"
        ).fetchone()[0]
        print(f"{mart_name}: {row_count:,} rows")

    print("\n" + "=" * 80)
    print("Daily Revenue Preview")
    print("=" * 80)

    daily_revenue = con.execute(
        """
        SELECT
            pickup_date,
            trip_count,
            gross_revenue,
            avg_total_amount,
            avg_trip_distance,
            airport_trips
        FROM read_parquet('data/gold/mart_daily_revenue/mart_daily_revenue.parquet')
        ORDER BY pickup_date
        LIMIT 10
        """
    ).fetchdf()

    print(daily_revenue)

    print("\n" + "=" * 80)
    print("Top Pickup Zones by Trip Count")
    print("=" * 80)

    top_zones = con.execute(
        """
        SELECT
            pickup_location_id,
            pickup_trip_count,
            gross_revenue,
            avg_total_amount,
            avg_trip_distance
        FROM read_parquet('data/gold/mart_zone_performance/mart_zone_performance.parquet')
        ORDER BY pickup_trip_count DESC
        LIMIT 10
        """
    ).fetchdf()

    print(top_zones)

    print("\n" + "=" * 80)
    print("Payment Summary")
    print("=" * 80)

    payment_summary = con.execute(
        """
        SELECT
            pickup_month,
            payment_type_name,
            trip_count,
            gross_revenue,
            avg_tip_rate,
            monthly_trip_share_pct
        FROM read_parquet('data/gold/mart_payment_summary/mart_payment_summary.parquet')
        ORDER BY pickup_month, trip_count DESC
        """
    ).fetchdf()

    print(payment_summary)

    con.close()


if __name__ == "__main__":
    main()