# TripFlow Architecture



## Overview



TripFlow follows a layered analytics engineering architecture inspired by modern lakehouse design. Each layer has a clear responsibility, making the pipeline easier to debug, validate, extend, and document.



The project converts raw NYC Yellow Taxi trip data into clean analytical datasets, business-ready marts, a DuckDB warehouse, and an interactive Streamlit dashboard.



## Data Flow



    NYC TLC Parquet Files
          |
          v
      Raw Layer
          |
          v
     Bronze Layer
          |
          v
     Silver Layer
          |
          v
     Gold Layer
          |
          v
    DuckDB Warehouse
          |
          v
    Streamlit Dashboard


## Layer Responsibilities


### Raw Layer



The Raw layer stores original NYC TLC Parquet files exactly as downloaded. No transformations are applied in this layer.



Example responsibility:



- Preserve the original source data.

- Store monthly taxi files in partition-style folders.

- Keep raw files excluded from Git tracking.



### Bronze Layer



The Bronze layer standardizes file organization and adds ingestion metadata while preserving the source schema.



Metadata added in this layer:



- `source_taxi_type`

- `source_year`

- `source_month`

- `source_file`

- `ingestion_timestamp`



The Bronze layer is useful for lineage, debugging, and validating that raw files were ingested correctly.



### Silver Layer



The Silver layer applies business-rule cleaning and creates derived analytical fields.



Main responsibilities:



- Rename columns into clean snake\_case names.

- Filter invalid records.

- Remove trips with invalid timestamps.

- Remove zero-distance and extreme-distance trips.

- Remove invalid passenger counts.

- Remove negative fare and total amount records.

- Create trip duration and revenue metrics.

- Create readable payment and rate code labels.

- Add airport trip classification.

- Preserve source lineage metadata.



The Silver layer is the main cleaned trip-level dataset used for downstream analytics.



### Gold Layer



The Gold layer aggregates Silver records into reporting marts.



Created marts:



- `mart_daily_revenue`

- `mart_hourly_demand`

- `mart_payment_summary`

- `mart_zone_performance`

- `mart_airport_trips`



These marts are optimized for dashboarding and business analysis rather than raw record inspection.



### DuckDB Warehouse



The DuckDB warehouse stores Silver and Gold outputs as SQL-queryable tables and views. It acts as the serving layer for dashboarding and ad hoc analysis.



Warehouse file:



- `warehouse/tripflow.duckdb`



Main warehouse tables and views:



- `silver_yellow_trips`

- `mart_daily_revenue`

- `mart_hourly_demand`

- `mart_payment_summary`

- `mart_zone_performance`

- `mart_airport_trips`

- `vw_overall_kpis`

- `vw_monthly_kpis`

- `vw_daily_revenue`

- `vw_payment_mix`

- `vw_top_pickup_zones`



### Streamlit Dashboard



The dashboard provides an interactive interface for viewing KPIs, revenue trends, hourly demand, payment mix, pickup zone performance, and airport trip patterns.



Dashboard features:



- Total trips

- Gross revenue

- Average trip amount

- Average trip distance

- Airport trip count

- Daily revenue trend

- Monthly trip and revenue summary

- Hourly demand heatmap

- Payment method share

- Top pickup zone ranking

- Airport trip trend



## Design Choices



### Why Parquet?



Parquet provides efficient columnar storage, compression, and fast analytical reads. It is a strong fit for batch analytics workloads.



### Why DuckDB?



DuckDB enables fast local analytical querying directly on Parquet files and supports SQL transformations without requiring a heavy database server.



### Why Bronze, Silver, and Gold Layers?



The layered structure separates raw ingestion, cleaning, and business aggregation. This improves reliability, reproducibility, debugging, and project readability.



### Why Streamlit?



Streamlit makes it easy to turn analytical outputs into an interactive dashboard that recruiters and reviewers can understand quickly.



## Data Quality Strategy



The Silver layer applies business rules before data is used for analytics.



Quality rules include:



- Pickup and dropoff timestamps must be valid.

- Dropoff time must be after pickup time.

- Pickup month and year must match the source partition.

- Passenger count must be between 1 and 6.

- Trip distance must be greater than 0 and less than or equal to 100 miles.

- Trip duration must be between 1 and 180 minutes.

- Fare amount and total amount must be positive.

- Pickup and dropoff location IDs must be valid.

- Payment type must be valid.



## Pipeline Execution Order



Run the project in this order:



1. `python -m src.ingest`

2. `python -m src.bronze`

3. `python -m src.silver`

4. `python -m src.gold`

5. `python -m src.build\_warehouse`

6. `streamlit run app/dashboard.py`

## Verification Scripts

The project includes verification scripts for each major layer:

- `src.verify_bronze`
- `src.verify_silver`
- `src.verify_gold`
- `src.verify_warehouse`

These scripts confirm row counts, schema structure, quality rules, mart outputs, and warehouse availability.

## Extension Opportunities



Future improvements can include:



- Add taxi zone lookup data to map location IDs to borough and zone names.

- Add Prefect or Airflow orchestration.

- Add dbt-style SQL transformations.

- Add Great Expectations data quality checks.

- Deploy the Streamlit dashboard.

- Extend ingestion to full-year 2024 taxi data.

- Add CI checks with pytest and GitHub Actions.

