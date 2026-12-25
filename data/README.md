# Data files

PM2.5 and PM10 are in micrograms per cubic metre (µg/m³). All times are Indian time. An empty cell means there is no valid value.

## `clean`: made by `scripts/02_build_database.py`

### `readings.csv`: one row per station per day (18,480 rows)

| Column | Meaning |
|---|---|
| `station_id` | CPCB site number, matching `stations.csv` |
| `date` | Day, as YYYY-MM-DD |
| `pm25`, `pm10` | Daily average. Empty if fewer than 16 hours had data |
| `pm25_hours`, `pm10_hours` | Hours with data that day, 0 to 24 |
| `fixed_ratio` | 1 if PM2.5 was a constant share of PM10 all day, so it was probably calculated and not measured |

### Other clean files

| File | One row per | Columns |
|---|---|---|
| `stations.csv` | Station | `station_id`, `name`, `latitude`, `longitude` |
| `weather.csv` | Day | `date`, `temperature_c` (average), `humidity_pct` (average), `rain_mm` (total), `wind_kmh` (average) |
| `consulate_daily.csv` | Day | `date`, `pm25` from the US Consulate monitor, used only as a check |
| `cleaning_log.csv` | Cleaning step | `step`, then how many `pm25` and `pm10` readings were left after it |

The build step also makes `air_quality.db`, which holds these tables (except the cleaning log) and `hourly_readings`, the average PM2.5 for each station and hour. It is not on GitHub because it takes only seconds to make.

## `raw`: fetched by `scripts/01_download.py`

| File | Contents |
|---|---|
| `cpcb_kolkata_YYYY.csv.gz` | Readings every 15 minutes: `site_id`, `time`, `pm25`, `pm10`. The source labels the times UTC, but they are Indian time |
| `cpcb_official_daily.csv.gz` | CPCB's own daily averages, used to check mine |
| `us_consulate_hourly.csv` | Hourly PM2.5 from the US Consulate monitor, including its error codes |
| `weather_daily.csv` | ERA5 daily weather for central Kolkata. The first three lines describe the location |

Sources and licences are in the [main README](../README.md#data-sources).
