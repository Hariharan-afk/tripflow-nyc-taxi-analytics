# TripFlow Data Dictionary

## Silver Table: `silver_yellow_trips`

| Column | Description |
|---|---|
| `trip_id` | Deterministic hash identifier for each trip |
| `vendor_id` | Taxi vendor identifier |
| `pickup_datetime` | Trip pickup timestamp |
| `dropoff_datetime` | Trip dropoff timestamp |
| `pickup_date` | Pickup date |
| `pickup_year` | Pickup year |
| `pickup_month` | Pickup month |
| `pickup_day` | Pickup day of month |
| `pickup_hour` | Pickup hour of day |
| `pickup_day_of_week_num` | Numeric day of week |
| `pickup_day_of_week` | Day of week label |
| `passenger_count` | Number of passengers |
| `trip_distance` | Trip distance in miles |
| `trip_duration_minutes` | Trip duration in minutes |
| `average_speed_mph` | Estimated average speed |
| `pickup_location_id` | TLC pickup location ID |
| `dropoff_location_id` | TLC dropoff location ID |
| `rate_code_id` | TLC rate code |
| `rate_code_name` | Human-readable rate code label |
| `store_and_fwd_flag` | Store-and-forward trip flag |
| `payment_type` | TLC payment type code |
| `payment_type_name` | Human-readable payment type |
| `fare_amount` | Base fare amount |
| `extra` | Extra charges |
| `mta_tax` | MTA tax |
| `tip_amount` | Tip amount |
| `tolls_amount` | Toll amount |
| `improvement_surcharge` | Improvement surcharge |
| `congestion_surcharge` | Congestion surcharge |
| `airport_fee` | Airport fee |
| `total_amount` | Total charged amount |
| `revenue_per_mile` | Total amount divided by trip distance |
| `fare_per_mile` | Fare amount divided by trip distance |
| `tip_rate` | Tip amount divided by fare amount |
| `is_airport_trip` | Flag for airport-related trips |
| `source_taxi_type` | Source taxi type |
| `source_year` | Source file year |
| `source_month` | Source file month |
| `source_file` | Original source filename |
| `ingestion_timestamp` | Bronze ingestion timestamp |
| `silver_processed_timestamp` | Silver processing timestamp |

## Gold Marts

### `mart_daily_revenue`

Daily trip volume, passenger count, revenue, distance, duration, tips, and airport trip metrics.

### `mart_hourly_demand`

Trip demand, revenue, airport trips, payment mix, and speed metrics grouped by month, day of week, and pickup hour.

### `mart_payment_summary`

Payment method usage, gross revenue, fare revenue, tip revenue, average tip rate, and monthly trip share.

### `mart_zone_performance`

Pickup zone-level trip count, revenue, average trip amount, average distance, revenue per mile, and airport trip metrics.

### `mart_airport_trips`

Airport trip volume, airport revenue, average airport trip amount, distance, duration, and tip rate summarized by pickup date and hour.

## Warehouse Views

| View | Description |
|---|---|
| `vw_overall_kpis` | Overall dashboard KPI summary |
| `vw_monthly_kpis` | Monthly trip, revenue, distance, tip, and airport metrics |
| `vw_daily_revenue` | Daily revenue trend view |
| `vw_payment_mix` | Payment method dashboard view |
| `vw_top_pickup_zones` | Ranked pickup zone performance view |