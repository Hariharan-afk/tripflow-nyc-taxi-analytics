"""
Verify Silver layer row counts, schema, and core quality constraints.

Run:
    python -m src.verify_silver
"""

import duckdb


SILVER_PATH = "data/silver/yellow_trips_cleaned/**/*.parquet"


def main():
    con = duckdb.connect()

    print("=" * 80)
    print("Silver Row Counts by Month")
    print("=" * 80)

    row_counts = con.execute(
        f"""
        SELECT
            source_month,
            COUNT(*) AS rows
        FROM read_parquet('{SILVER_PATH}')
        GROUP BY source_month
        ORDER BY source_month
        """
    ).fetchdf()

    print(row_counts)

    print("\n" + "=" * 80)
    print("Silver Quality Summary")
    print("=" * 80)

    quality_summary = con.execute(
        f"""
        SELECT
            COUNT(*) AS total_rows,
            SUM(CASE WHEN trip_distance <= 0 THEN 1 ELSE 0 END) AS invalid_distance_rows,
            SUM(CASE WHEN trip_duration_minutes <= 0 THEN 1 ELSE 0 END) AS invalid_duration_rows,
            SUM(CASE WHEN fare_amount <= 0 THEN 1 ELSE 0 END) AS invalid_fare_rows,
            SUM(CASE WHEN total_amount <= 0 THEN 1 ELSE 0 END) AS invalid_total_amount_rows,
            SUM(CASE WHEN passenger_count NOT BETWEEN 1 AND 6 THEN 1 ELSE 0 END) AS invalid_passenger_rows,
            SUM(CASE WHEN pickup_location_id NOT BETWEEN 1 AND 265 THEN 1 ELSE 0 END) AS invalid_pickup_location_rows,
            SUM(CASE WHEN dropoff_location_id NOT BETWEEN 1 AND 265 THEN 1 ELSE 0 END) AS invalid_dropoff_location_rows
        FROM read_parquet('{SILVER_PATH}')
        """
    ).fetchdf()

    print(quality_summary)

    print("\n" + "=" * 80)
    print("Sample Silver Records")
    print("=" * 80)

    sample = con.execute(
        f"""
        SELECT
            trip_id,
            pickup_datetime,
            dropoff_datetime,
            pickup_hour,
            pickup_day_of_week,
            passenger_count,
            trip_distance,
            trip_duration_minutes,
            payment_type_name,
            fare_amount,
            tip_amount,
            total_amount,
            revenue_per_mile,
            is_airport_trip
        FROM read_parquet('{SILVER_PATH}')
        LIMIT 10
        """
    ).fetchdf()

    print(sample)

    print("\n" + "=" * 80)
    print("Silver Schema")
    print("=" * 80)

    schema = con.execute(
        f"""
        DESCRIBE
        SELECT *
        FROM read_parquet('{SILVER_PATH}')
        """
    ).fetchdf()

    print(schema)

    con.close()


if __name__ == "__main__":
    main()