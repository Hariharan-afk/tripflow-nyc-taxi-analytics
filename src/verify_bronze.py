"""
Verify Bronze layer row counts and schema.

Run:
    python -m src.verify_bronze
"""

import duckdb


BRONZE_PATH = "data/bronze/yellow_trips/**/*.parquet"


def main():
    con = duckdb.connect()

    print("=" * 80)
    print("Bronze Row Counts by Month")
    print("=" * 80)

    row_counts = con.execute(
        f"""
        SELECT
            source_month,
            COUNT(*) AS rows
        FROM read_parquet('{BRONZE_PATH}')
        GROUP BY source_month
        ORDER BY source_month
        """
    ).fetchdf()

    print(row_counts)

    print("\n" + "=" * 80)
    print("Bronze Schema")
    print("=" * 80)

    schema = con.execute(
        f"""
        DESCRIBE
        SELECT *
        FROM read_parquet('{BRONZE_PATH}')
        """
    ).fetchdf()

    print(schema)

    con.close()


if __name__ == "__main__":
    main()