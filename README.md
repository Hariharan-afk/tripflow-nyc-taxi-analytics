# TripFlow: NYC Taxi Analytics Engineering Pipeline

TripFlow is an end-to-end analytics engineering project built on NYC Yellow Taxi trip data. The project ingests raw monthly Parquet files, builds Raw, Bronze, Silver, and Gold data layers, applies data quality rules, creates business-ready marts, loads a DuckDB analytical warehouse, and powers an interactive Streamlit dashboard.

## Project Objective

The goal of this project is to simulate a modern data engineering and analytics engineering workflow for urban mobility analytics. The pipeline transforms raw taxi trip data into clean, queryable, and dashboard-ready datasets that help analyze demand patterns, revenue trends, payment behavior, airport trip volume, and pickup zone performance.

## Business Questions Answered

- How many taxi trips occurred across the selected period?
- How much gross revenue did taxi rides generate?
- How does demand vary by day, hour, and month?
- Which pickup zones produce the highest trip volume and revenue?
- What share of trips are airport-related?
- How do payment methods differ in usage and tipping behavior?
- How many records are removed through quality filtering?

## Tech Stack

| Category | Tools |
|---|---|
| Language | Python |
| Storage | Local Parquet Data Lake |
| Query Engine | DuckDB |
| Transformation | SQL, Python |
| Dashboard | Streamlit, Plotly |
| Data Format | Parquet |
| Validation | Custom verification scripts |
| Version Control | Git, GitHub |

## Architecture

```text
NYC TLC Parquet Files
        |
        v
Raw Layer
Original monthly Parquet files
        |
        v
Bronze Layer
Source-preserving Parquet files with ingestion metadata
        |
        v
Silver Layer
Cleaned trip-level records with quality rules and derived features
        |
        v
Gold Layer
Aggregated analytics marts for reporting
        |
        v
DuckDB Warehouse
Tables and analytical views
        |
        v
Streamlit Dashboard
KPIs, trends, heatmaps, and business insights
```

## Dataset Scope

This project uses NYC Yellow Taxi trip records for:

- January 2024
- February 2024
- March 2024

The raw data files are downloaded locally during ingestion and excluded from Git tracking.

## Pipeline Layers

### Raw Layer

The Raw layer stores the original downloaded monthly Parquet files without transformation.

Example path:

```text
data/raw/yellow/year=2024/month=01/yellow_tripdata_2024-01.parquet
```

### Bronze Layer

The Bronze layer preserves all source columns and adds ingestion metadata.

Added metadata fields:

- `source_taxi_type`
- `source_year`
- `source_month`
- `source_file`
- `ingestion_timestamp`

### Silver Layer

The Silver layer applies data cleaning and creates analytics-ready trip records.

Cleaning rules include:

- Pickup and dropoff timestamps must be valid.
- Dropoff time must be after pickup time.
- Pickup month and year must match the source partition.
- Passenger count must be between 1 and 6.
- Trip distance must be greater than 0 and less than or equal to 100 miles.
- Trip duration must be between 1 and 180 minutes.
- Fare amount and total amount must be positive.
- Pickup and dropoff location IDs must be valid.
- Payment type must be valid.

Derived fields include:

- `trip_id`
- `pickup_date`
- `pickup_hour`
- `pickup_day_of_week`
- `trip_duration_minutes`
- `average_speed_mph`
- `payment_type_name`
- `rate_code_name`
- `is_airport_trip`
- `revenue_per_mile`
- `fare_per_mile`
- `tip_rate`

### Gold Layer

The Gold layer creates business-ready analytics marts.

| Mart | Description |
|---|---|
| `mart_daily_revenue` | Daily trip volume, revenue, distance, tips, and airport trips |
| `mart_hourly_demand` | Demand and revenue by month, weekday, and hour |
| `mart_payment_summary` | Payment method share, revenue, and tip behavior |
| `mart_zone_performance` | Pickup zone volume, revenue, and trip metrics |
| `mart_airport_trips` | Airport trip trends by date and hour |

### DuckDB Warehouse

The DuckDB warehouse stores Silver and Gold outputs as queryable tables and views.

Warehouse path:

```text
warehouse/tripflow.duckdb
```

Tables and views include:

```text
silver_yellow_trips
mart_daily_revenue
mart_hourly_demand
mart_payment_summary
mart_zone_performance
mart_airport_trips
vw_overall_kpis
vw_monthly_kpis
vw_daily_revenue
vw_payment_mix
vw_top_pickup_zones
```

## Results

### Data Volume

| Layer | Rows |
|---|---:|
| Bronze | 9,554,778 |
| Silver | 8,458,605 |
| Dropped During Cleaning | 1,096,173 |
| Drop Rate | 11.47% |

### Gold Mart Sizes

| Mart | Rows |
|---|---:|
| `mart_daily_revenue` | 91 |
| `mart_hourly_demand` | 504 |
| `mart_payment_summary` | 12 |
| `mart_zone_performance` | 258 |
| `mart_airport_trips` | 2,183 |

### Key Business Metrics

| Metric | Value |
|---|---:|
| Total Trips | 8,458,605 |
| Gross Revenue | $234.22M |
| Average Trip Amount | $27.69 |
| Average Trip Distance | 3.30 miles |
| Average Trip Duration | 15.49 minutes |
| Airport Trips | 844,210 |
| Airport Trip Share | 9.98% |


## Dashboard Features

The Streamlit dashboard includes:

- KPI cards for trips, revenue, average trip amount, distance, and airport trips
- Daily gross revenue trend
- Monthly trips and revenue comparison
- Hourly demand heatmap
- Payment method share analysis
- Top pickup zone ranking
- Airport trip trend analysis
- Pickup zone performance table

## Dashboard Preview

### Dashboard Overview

![Dashboard Overview](docs/assets/dashboard_overview.png)

### Daily Revenue and Monthly Summary

![Daily Revenue and Monthly Summary](docs/assets/daily_revenue_monthly_summary.png)

### Hourly Demand Heatmap

![Hourly Demand Heatmap](docs/assets/hourly_demand_heatmap.png)

### Payment, Zones, and Airport Insights

![Payment, Zones, and Airport Insights](docs/assets/payment_zones_airport.png)

## Project Structure

```text
tripflow-nyc-taxi-analytics/
│
├── app/
│   └── dashboard.py
│
├── config/
│   └── config.yaml
│
├── data/
│   ├── raw/
│   ├── bronze/
│   ├── silver/
│   └── gold/
│
├── docs/
│   ├── architecture.md
│   ├── data_dictionary.md
│   └── assets/
│
├── src/
│   ├── __init__.py
│   ├── ingest.py
│   ├── bronze.py
│   ├── silver.py
│   ├── gold.py
│   ├── build_warehouse.py
│   ├── verify_bronze.py
│   ├── verify_silver.py
│   ├── verify_gold.py
│   └── verify_warehouse.py
│
├── tests/
│   └── test_quality_checks.py
│
├── warehouse/
│
├── README.md
├── requirements.txt
└── .gitignore
```

## How to Run

### 1. Create and activate a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\activate
```

### 2. Install dependencies

```powershell
pip install -r requirements.txt
```

### 3. Run the full pipeline

```powershell
python -m src.ingest
python -m src.bronze
python -m src.silver
python -m src.gold
python -m src.build_warehouse
```

### 4. Verify outputs

```powershell
python -m src.verify_bronze
python -m src.verify_silver
python -m src.verify_gold
python -m src.verify_warehouse
```

### 5. Launch the dashboard

```powershell
streamlit run app/dashboard.py
```

---