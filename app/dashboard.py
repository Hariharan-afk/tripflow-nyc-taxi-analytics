"""
TripFlow Streamlit Dashboard.

Run:
    streamlit run app/dashboard.py
"""

from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st


WAREHOUSE_PATH = Path("warehouse/tripflow.duckdb")


st.set_page_config(
    page_title="TripFlow NYC Taxi Analytics",
    page_icon="🚕",
    layout="wide",
)


@st.cache_resource
def get_connection():
    """Create cached DuckDB connection."""
    if not WAREHOUSE_PATH.exists():
        st.error(
            "DuckDB warehouse not found. Run `python -m src.build_warehouse` first."
        )
        st.stop()

    return duckdb.connect(str(WAREHOUSE_PATH), read_only=True)


@st.cache_data
def query_data(query: str) -> pd.DataFrame:
    """Run SQL query against DuckDB warehouse."""
    con = get_connection()
    return con.execute(query).fetchdf()


def format_currency(value: float) -> str:
    """Format number as compact currency."""
    if value >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"${value / 1_000:.2f}K"
    return f"${value:,.2f}"


def format_number(value: float) -> str:
    """Format number with commas."""
    return f"{value:,.0f}"


def build_month_filter(months: list[int]) -> list[int]:
    """Create month multiselect filter."""
    month_labels = {
        1: "January 2024",
        2: "February 2024",
        3: "March 2024",
    }

    selected_labels = st.sidebar.multiselect(
        "Select month(s)",
        options=[month_labels[m] for m in months],
        default=[month_labels[m] for m in months],
    )

    selected_months = [
        month for month, label in month_labels.items() if label in selected_labels
    ]

    if not selected_months:
        st.sidebar.warning("Please select at least one month.")
        st.stop()

    return selected_months


def month_filter_sql(selected_months: list[int]) -> str:
    """Build safe SQL IN clause for selected months."""
    month_values = ", ".join(str(int(month)) for month in selected_months)
    return f"({month_values})"


def main():
    st.title("🚕 TripFlow: NYC Taxi Analytics Engineering Dashboard")
    st.caption(
        "Analytics dashboard built from a Bronze → Silver → Gold data pipeline "
        "using NYC yellow taxi trip data, DuckDB, Parquet, and Streamlit."
    )

    available_months_df = query_data(
        """
        SELECT DISTINCT pickup_month
        FROM vw_monthly_kpis
        ORDER BY pickup_month
        """
    )

    available_months = available_months_df["pickup_month"].astype(int).tolist()

    st.sidebar.title("Filters")
    selected_months = build_month_filter(available_months)
    selected_months_sql = month_filter_sql(selected_months)

    st.sidebar.markdown("---")
    st.sidebar.info(
        "Data scope: Yellow taxi trips from January–March 2024 after Silver-layer "
        "quality filtering."
    )

    overall_kpis = query_data(
        f"""
        SELECT
            SUM(total_trips) AS total_trips,
            SUM(gross_revenue) AS gross_revenue,
            AVG(avg_trip_amount) AS avg_trip_amount,
            AVG(avg_trip_distance) AS avg_trip_distance,
            AVG(avg_tip_rate) AS avg_tip_rate,
            SUM(airport_trips) AS airport_trips
        FROM vw_monthly_kpis
        WHERE pickup_month IN {selected_months_sql}
        """
    ).iloc[0]

    total_trips = overall_kpis["total_trips"]
    gross_revenue = overall_kpis["gross_revenue"]
    avg_trip_amount = overall_kpis["avg_trip_amount"]
    avg_trip_distance = overall_kpis["avg_trip_distance"]
    avg_tip_rate = overall_kpis["avg_tip_rate"]
    airport_trips = overall_kpis["airport_trips"]

    kpi_col1, kpi_col2, kpi_col3, kpi_col4, kpi_col5 = st.columns(5)

    kpi_col1.metric("Total Trips", format_number(total_trips))
    kpi_col2.metric("Gross Revenue", format_currency(gross_revenue))
    kpi_col3.metric("Avg Trip Amount", format_currency(avg_trip_amount))
    kpi_col4.metric("Avg Distance", f"{avg_trip_distance:.2f} mi")
    kpi_col5.metric("Airport Trips", format_number(airport_trips))

    st.markdown("---")

    daily_revenue = query_data(
        f"""
        SELECT
            pickup_date,
            pickup_month,
            pickup_day_of_week,
            trip_count,
            gross_revenue,
            avg_total_amount,
            avg_trip_distance,
            airport_trips
        FROM vw_daily_revenue
        WHERE pickup_month IN {selected_months_sql}
        ORDER BY pickup_date
        """
    )

    monthly_kpis = query_data(
        f"""
        SELECT
            pickup_month,
            total_trips,
            gross_revenue,
            avg_trip_amount,
            avg_trip_distance,
            avg_tip_rate,
            airport_trips
        FROM vw_monthly_kpis
        WHERE pickup_month IN {selected_months_sql}
        ORDER BY pickup_month
        """
    )

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Daily Gross Revenue")

        fig_daily_revenue = px.line(
            daily_revenue,
            x="pickup_date",
            y="gross_revenue",
            markers=True,
            labels={
                "pickup_date": "Pickup Date",
                "gross_revenue": "Gross Revenue",
            },
        )

        fig_daily_revenue.update_layout(
            height=420,
            xaxis_title="Date",
            yaxis_title="Gross Revenue",
        )

        st.plotly_chart(fig_daily_revenue, use_container_width=True)

    with col2:
        st.subheader("Monthly Trips and Revenue")

        monthly_long = monthly_kpis.melt(
            id_vars=["pickup_month"],
            value_vars=["total_trips", "gross_revenue"],
            var_name="metric",
            value_name="value",
        )

        fig_monthly = px.bar(
            monthly_long,
            x="pickup_month",
            y="value",
            color="metric",
            barmode="group",
            labels={
                "pickup_month": "Month",
                "value": "Value",
                "metric": "Metric",
            },
        )

        fig_monthly.update_layout(
            height=420,
            xaxis=dict(dtick=1),
        )

        st.plotly_chart(fig_monthly, use_container_width=True)

    st.markdown("---")

    hourly_demand = query_data(
        f"""
        SELECT
            pickup_month,
            pickup_day_of_week_num,
            pickup_day_of_week,
            pickup_hour,
            SUM(trip_count) AS trip_count,
            SUM(gross_revenue) AS gross_revenue,
            AVG(avg_speed_mph) AS avg_speed_mph
        FROM mart_hourly_demand
        WHERE pickup_month IN {selected_months_sql}
        GROUP BY
            pickup_month,
            pickup_day_of_week_num,
            pickup_day_of_week,
            pickup_hour
        ORDER BY
            pickup_day_of_week_num,
            pickup_hour
        """
    )

    st.subheader("Hourly Demand Heatmap")

    heatmap_data = (
        hourly_demand.groupby(
            ["pickup_day_of_week_num", "pickup_day_of_week", "pickup_hour"],
            as_index=False,
        )["trip_count"]
        .sum()
        .sort_values(["pickup_day_of_week_num", "pickup_hour"])
    )

    pivot_heatmap = heatmap_data.pivot(
        index="pickup_day_of_week",
        columns="pickup_hour",
        values="trip_count",
    )

    day_order = [
        "Sunday",
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
    ]

    pivot_heatmap = pivot_heatmap.reindex(
        [day for day in day_order if day in pivot_heatmap.index]
    )

    fig_heatmap = px.imshow(
        pivot_heatmap,
        labels={
            "x": "Pickup Hour",
            "y": "Day of Week",
            "color": "Trip Count",
        },
        aspect="auto",
    )

    fig_heatmap.update_layout(height=430)

    st.plotly_chart(fig_heatmap, use_container_width=True)

    st.markdown("---")

    payment_mix = query_data(
        f"""
        SELECT
            pickup_month,
            payment_type_name,
            trip_count,
            gross_revenue,
            avg_tip_rate,
            monthly_trip_share_pct
        FROM vw_payment_mix
        WHERE pickup_month IN {selected_months_sql}
        ORDER BY pickup_month, trip_count DESC
        """
    )

    top_zones = query_data(
        """
        SELECT
            pickup_location_id,
            pickup_trip_count,
            gross_revenue,
            avg_total_amount,
            avg_trip_distance,
            avg_revenue_per_mile,
            airport_trips
        FROM vw_top_pickup_zones
        LIMIT 15
        """
    )

    col3, col4 = st.columns(2)

    with col3:
        st.subheader("Payment Method Share")

        fig_payment = px.bar(
            payment_mix,
            x="payment_type_name",
            y="monthly_trip_share_pct",
            color="pickup_month",
            barmode="group",
            labels={
                "payment_type_name": "Payment Type",
                "monthly_trip_share_pct": "Monthly Trip Share (%)",
                "pickup_month": "Month",
            },
        )

        fig_payment.update_layout(height=420)

        st.plotly_chart(fig_payment, use_container_width=True)

    with col4:
        st.subheader("Top Pickup Zones by Trip Count")

        fig_zones = px.bar(
            top_zones.sort_values("pickup_trip_count", ascending=True),
            x="pickup_trip_count",
            y="pickup_location_id",
            orientation="h",
            labels={
                "pickup_trip_count": "Trip Count",
                "pickup_location_id": "Pickup Zone ID",
            },
        )

        fig_zones.update_layout(height=420)

        st.plotly_chart(fig_zones, use_container_width=True)

    st.markdown("---")

    airport_trips = query_data(
        f"""
        SELECT
            pickup_date,
            SUM(airport_trip_count) AS airport_trip_count,
            SUM(airport_gross_revenue) AS airport_gross_revenue,
            AVG(avg_airport_total_amount) AS avg_airport_total_amount
        FROM mart_airport_trips
        WHERE pickup_month IN {selected_months_sql}
        GROUP BY pickup_date
        ORDER BY pickup_date
        """
    )

    col5, col6 = st.columns(2)

    with col5:
        st.subheader("Airport Trips Over Time")

        fig_airport = px.line(
            airport_trips,
            x="pickup_date",
            y="airport_trip_count",
            markers=True,
            labels={
                "pickup_date": "Pickup Date",
                "airport_trip_count": "Airport Trips",
            },
        )

        fig_airport.update_layout(height=420)

        st.plotly_chart(fig_airport, use_container_width=True)

    with col6:
        st.subheader("Top Pickup Zone Performance")

        display_zones = top_zones.copy()
        display_zones["gross_revenue"] = display_zones["gross_revenue"].map(
            lambda x: f"${x:,.2f}"
        )
        display_zones["avg_total_amount"] = display_zones["avg_total_amount"].map(
            lambda x: f"${x:,.2f}"
        )
        display_zones["avg_trip_distance"] = display_zones[
            "avg_trip_distance"
        ].map(lambda x: f"{x:.2f}")
        display_zones["avg_revenue_per_mile"] = display_zones[
            "avg_revenue_per_mile"
        ].map(lambda x: f"${x:.2f}")

        st.dataframe(
            display_zones,
            use_container_width=True,
            hide_index=True,
        )

    st.markdown("---")

    with st.expander("Data Pipeline Summary"):
        st.markdown(
            """
            **Pipeline layers**

            - **Raw:** Original NYC TLC monthly Parquet files.
            - **Bronze:** Source-preserving Parquet with ingestion metadata.
            - **Silver:** Cleaned trip-level records with business rules and derived fields.
            - **Gold:** Aggregated marts for daily revenue, hourly demand, payment mix, zones, and airport trips.
            - **Warehouse:** DuckDB tables and views powering this dashboard.

            **Quality rules applied**

            - Positive trip distance, fare amount, and total amount.
            - Valid trip duration between 1 and 180 minutes.
            - Passenger count between 1 and 6.
            - Valid pickup/dropoff location IDs.
            - Pickup month and year aligned with source file partition.
            """
        )


if __name__ == "__main__":
    main()