"""
Tests for TripFlow data quality utilities.

These tests are lightweight and skip warehouse-dependent checks when the
local DuckDB warehouse has not been built.
"""

from pathlib import Path
import duckdb
import pytest

from src.quality_checks import (
    REQUIRED_TABLES,
    REQUIRED_VIEWS,
    WAREHOUSE_PATH,
    get_table_names,
    table_row_count,
)


def test_required_tables_are_defined():
    """Required warehouse tables should be explicitly listed."""
    assert "silver_yellow_trips" in REQUIRED_TABLES
    assert "mart_daily_revenue" in REQUIRED_TABLES
    assert "mart_hourly_demand" in REQUIRED_TABLES
    assert "mart_payment_summary" in REQUIRED_TABLES
    assert "mart_zone_performance" in REQUIRED_TABLES
    assert "mart_airport_trips" in REQUIRED_TABLES


def test_required_views_are_defined():
    """Required analytical views should be explicitly listed."""
    assert "vw_overall_kpis" in REQUIRED_VIEWS
    assert "vw_monthly_kpis" in REQUIRED_VIEWS
    assert "vw_daily_revenue" in REQUIRED_VIEWS
    assert "vw_payment_mix" in REQUIRED_VIEWS
    assert "vw_top_pickup_zones" in REQUIRED_VIEWS


@pytest.mark.skipif(
    not Path(WAREHOUSE_PATH).exists(),
    reason="Warehouse has not been built locally.",
)
def test_warehouse_contains_required_objects():
    """Built warehouse should contain required tables and views."""
    con = duckdb.connect(str(WAREHOUSE_PATH), read_only=True)

    available_objects = get_table_names(con)

    for table_name in REQUIRED_TABLES:
        assert table_name in available_objects

    for view_name in REQUIRED_VIEWS:
        assert view_name in available_objects

    con.close()


@pytest.mark.skipif(
    not Path(WAREHOUSE_PATH).exists(),
    reason="Warehouse has not been built locally.",
)
def test_required_tables_have_rows():
    """Built warehouse tables should contain records."""
    con = duckdb.connect(str(WAREHOUSE_PATH), read_only=True)

    for table_name in REQUIRED_TABLES:
        assert table_row_count(con, table_name) > 0

    con.close()