# Kolkata Air Quality Analysis

**Question:** When and where is Kolkata's air worst, is it improving, and does weather explain it?

**Answer:** Winter nights are worst. Rabindra Sarobar is the cleanest of seven stations every year, but no single station is always the worst. PM2.5 fell after 2021 and then levelled off, so there is no clear sign of steady improvement. Weather explains part of the pattern.

Built with Python (Pandas, Matplotlib), SQL (SQLite) and Excel (formulas and PivotTables), using 1.7 million official PM2.5 readings from 2019 to 2026. The findings cover 1 January 2020 to 15 December 2026.

| | |
|---|---|
| Stations | 7 |
| Winter average | 86.5 µg/m³ (India's daily limit is 60) |
| Monsoon average | 20.7 µg/m³ |
| Winter days over the limit | 675 of 820 |
| Match with official daily averages | Correlation 0.9997 |

**Contents:** [Findings](#findings) · [SQL example](#sql-example) · [Excel workbook](#excel-workbook) · [Reliability](#is-the-data-reliable) · [Cleaning](#cleaning-decisions) · [Limitations](#limitations) · [Run it yourself](#run-it-yourself)

## Findings

PM2.5 means very fine particles, measured in micrograms per cubic metre (µg/m³). India's 24-hour limit is 60.

### 1. Winter air is about four times as polluted as monsoon air
- The city average is 86.5 in winter (November to February) and 20.7 in the monsoon (June to September).
- It was over the limit on 675 of 820 winter days, but only 4 of 845 monsoon days.
- In winter, midnight averages 108 and 4 pm averages 63.

![City PM2.5 by month and year](charts/1_month_by_year.png)
![PM2.5 by hour](charts/2_hour_of_day.png)

### 2. PM2.5 fell after 2021, then levelled off
- The average fell from 55.4 in 2021 to 46.1 in 2023, then stayed at 45 to 46 until 2025.
- **One station exaggerates the fall.** Rabindra Bharati read about 1.5 times the others until late 2022, then dropped below them. That looks like new equipment or a changed site. Without it, the 2021 to 2023 fall is 8%, not 17%.
- **2026 looks cleanest (42.1), but that isn't proof of improvement.** January to October was no cleaner than usual. The low figure comes from November and early December, which were wetter than in most years.

![Yearly trend](charts/3_yearly_trend.png)
![Stations by year](charts/4_station_by_year.png)

### 3. Rabindra Sarobar is always the cleanest
- It has the lowest average in all seven years: 39.1 on the 1,672 days when every station has data.
- The top four stations are within 3 µg/m³ of each other, and the highest one changes from year to year.

![Station ranking](charts/5_station_ranking.png)

### 4. Weather explains part of it
- Winter is both dirty and dry, so I compared days within the same month. The drier half was dirtier in 70 of 84 months.
- Knowing only the month accounts for 76% of the day-to-day variation. Adding temperature, humidity, rain and wind raises that to 83%.

![Drier and more humid days](charts/6_dry_vs_humid.png)

## SQL example
A simplified version of the yearly trend query, using two CTEs and a window function. All the queries are in [sql/02_analysis.sql](sql/02_analysis.sql).

```sql
WITH months AS (
    SELECT substr(date, 1, 4) AS year, AVG(pm25) AS pm25
    FROM city_daily
    WHERE substr(date, 6) <= '12-15'      -- 2026 data stops here, so stop every year here
    GROUP BY substr(date, 1, 7)
),
years AS (
    SELECT year, AVG(pm25) AS pm25        -- average the months, so each one counts equally
    FROM months
    GROUP BY year
)
SELECT year,
       ROUND(pm25, 1) AS avg_pm25,
       ROUND(pm25 - LAG(pm25) OVER (ORDER BY year), 1) AS change
FROM years;
```

| Year | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|
| Average PM2.5 | 48.1 | 55.4 | 50.4 | 46.1 | 45.1 | 46.0 | 42.1 |
| Change |  | +7.2 | -5.0 | -4.2 | -1.0 | +0.9 | -4.0 |

## Excel workbook
[kolkata_air_quality.xlsx](excel/kolkata_air_quality.xlsx) has a summary built with formulas. Change the yellow limit and the day counts update.

![Excel summary sheet](screenshots/excel_summary.png)

It also has two PivotTables. Their yearly averages differ slightly from the summary because they count every day equally, while the summary averages each month first.

![Excel PivotTables](screenshots/excel_pivots.png)

## Is the data reliable?
- **Against official figures:** my daily averages match the ones CPCB publishes (correlation 0.9997 over 18,154 station-days).
- **Against a separate monitor:** the US Consulate's monitor rises and falls with the city average (correlation 0.97 over 733 days), but reads about 60% higher. I trust the patterns more than the exact levels.

## Cleaning decisions

| Problem found | What I did | Why |
|---|---|---|
| Times labelled UTC | Used them as Indian time | They only line up with the consulate's monitor if they are already Indian time. Trusting the label would shift every reading by 5.5 hours |
| Stuck sensors, such as Victoria showing exactly 37.6 for almost three days | Removed values repeated more than 8 times in a row (13,186 readings) | They look normal, so a range check misses them |
| PM2.5 higher than PM10 | Removed both values (188 pairs) | PM10 includes PM2.5, so this is impossible, and I can't tell which one is wrong |
| Error codes, negatives and zeros | Removed them from the consulate data (1,630 readings) | They are not real measurements. The CPCB data had none left |
| Days with few readings | Kept days with at least 16 hours of data (18,480 of 18,955 station-days) | Nights are dirtier than afternoons, so a part-day average misleads. [India's AQI](https://ies.gov.in/arthapedia/concept/national-air-quality-index) uses the same minimum |
| PM2.5 that is a constant share of PM10 all day (78% of Fort William days in 2025) | Kept but flagged | One was probably calculated from the other. Rabindra Sarobar is still lowest without these days |
| Weather source that changed method in 2025 | Used ERA5, which keeps one method | The default source showed a false 25% drop in wind |
| Stations missing different days | Compared stations only on days when all seven have data | A station that was offline in winter would look clean |

The steps, with examples, are in [notebooks/01_cleaning.ipynb](notebooks/01_cleaning.ipynb).

## Limitations
- **2026 stops at 15 December,** so yearly comparisons use 1 January to 15 December in every year.
- **2020 included COVID-19 lockdowns,** so it isn't a normal starting year.
- **Station changes aren't documented here.** I found the Rabindra Bharati change in the numbers, but couldn't confirm its cause.
- **2026 values are rounded** to whole numbers in the source. This has little effect on daily averages.
- **Some odd values remain.** Victoria read about twice as high as the other stations from June to August 2026. That could be a local source or a sensor fault.
- **Weather is modelled for one point,** not measured at each station.
- **A link is not a cause.** I have no data on traffic, burning or industry.

## Data sources
Downloaded on 25 December 2026.
- **Pollution:** Central Pollution Control Board (CPCB) readings, republished in [india-cpcb-aqi](https://github.com/Vonter/india-cpcb-aqi) under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/). The files in `data` that come from it are shared under the same licence.
- **Check:** US Consulate Kolkata monitor, from the [OpenAQ archive](https://docs.openaq.org/aws/about).
- **Weather:** ERA5, from [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api), licensed CC BY 4.0.
- **Limit of 60:** [National Ambient Air Quality Standards, 2009](https://leap.unep.org/en/akn/in/act/2009/b-29016-20-90-pci-l/eng%402009-11-18).

## Project files

| Folder | What is in it |
|---|---|
| `scripts` | Download, cleaning rules, database build, Excel build |
| `sql` | Table definitions and the analysis queries |
| `notebooks` | Cleaning steps, then analysis and charts |
| `excel` | Summary with formulas and two PivotTables |
| `charts`, `screenshots` | Pictures used on this page |
| `data` | Raw Kolkata files and clean tables, with [every column explained](data/README.md). The database is left out because the build step makes it in seconds |
| `tests` | Checks for the cleaning rules, the database, the scripts and the main figures on this page |

## Run it yourself
On Windows with Python 3.14, from the project folder. `requirements.txt` lists the exact package versions I used. The Kolkata data is already included, so you can start from the cleaning step:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python scripts\02_build_database.py
.venv\Scripts\python scripts\03_build_excel.py
powershell -ExecutionPolicy Bypass -File scripts\04_add_pivots.ps1
.venv\Scripts\python -m pytest tests
```

Then open the notebooks in VS Code and run them. The PivotTable step needs Excel. `scripts\01_download.py` fetches the raw data again, but only for files missing from `data\raw`. A full download is about 2.7 GB.
