-- Step 4: the analysis. Each query answers one question and starts with "-- name:".
-- 60 is India's 24-hour limit for PM2.5, in micrograms per cubic metre.
-- Data runs from 1 January 2020 to 15 December 2026.

-- name: month_by_year
-- When is the air worst? City average for every month, with the change from the same month a year before.
WITH months AS (
    SELECT CAST(substr(date, 1, 4) AS INTEGER) AS year,
           CAST(substr(date, 6, 2) AS INTEGER) AS month,
           AVG(pm25)                           AS avg_pm25,
           COUNT(*)                            AS days,
           SUM(pm25 > 60)                      AS days_over_limit
    FROM city_daily
    GROUP BY substr(date, 1, 4), substr(date, 6, 2)
)
SELECT year,
       month,
       ROUND(avg_pm25, 1) AS avg_pm25,
       days,
       days_over_limit,
       ROUND(avg_pm25 - LAG(avg_pm25) OVER (PARTITION BY month ORDER BY year), 1) AS change_from_last_year
FROM months
ORDER BY year, month;

-- name: seasons
-- How different are winter and the monsoon?
SELECT CASE WHEN substr(date, 6, 2) IN ('11', '12', '01', '02') THEN 'Winter (Nov-Feb)'
            WHEN substr(date, 6, 2) IN ('06', '07', '08', '09') THEN 'Monsoon (Jun-Sep)'
            ELSE 'Other months' END AS season,
       ROUND(AVG(pm25), 1) AS avg_pm25,
       SUM(pm25 > 60)      AS days_over_limit,
       COUNT(*)            AS days
FROM city_daily
GROUP BY season
ORDER BY avg_pm25 DESC;

-- name: hour_of_day
-- At what time of day is it worst, in winter and in the monsoon?
SELECT hour,
       ROUND(AVG(CASE WHEN substr(date, 6, 2) IN ('11', '12', '01', '02') THEN pm25 END), 1) AS winter,
       ROUND(AVG(CASE WHEN substr(date, 6, 2) IN ('06', '07', '08', '09') THEN pm25 END), 1) AS monsoon
FROM hourly_readings
WHERE date >= '2020-01-01'
GROUP BY hour
ORDER BY hour;

-- name: yearly_trend
-- Has the air changed? Each year uses the same dates (1 January to 15 December), because 2026 stops there.
-- Months are averaged first, so a month with missing days still counts as one month.
WITH months AS (
    SELECT substr(date, 1, 4) AS year,
           substr(date, 6, 2) AS month,
           AVG(pm25)          AS avg_pm25,
           SUM(pm25 > 60)     AS days_over_limit,
           COUNT(*)           AS days
    FROM city_daily
    WHERE substr(date, 6) <= '12-15'
    GROUP BY substr(date, 1, 4), substr(date, 6, 2)
)
SELECT year,
       ROUND(AVG(avg_pm25), 1)                          AS avg_pm25,
       ROUND(AVG(CASE WHEN month <= '10' THEN avg_pm25 END), 1) AS january_to_october,
       SUM(days_over_limit)                             AS days_over_limit,
       SUM(days)                                        AS days,
       ROUND(100.0 * SUM(days_over_limit) / SUM(days))  AS percent_over_limit
FROM months
GROUP BY year
ORDER BY year;

-- name: yearly_trend_without_rabindra_bharati
-- Rabindra Bharati (296) drops sharply around the end of 2022. How does the trend look without it?
WITH six_stations AS (
    SELECT date, AVG(pm25) AS pm25
    FROM readings
    WHERE date >= '2020-01-01' AND substr(date, 6) <= '12-15' AND station_id <> 296
    GROUP BY date
    HAVING COUNT(pm25) >= 4
), months AS (
    SELECT substr(date, 1, 4) AS year, AVG(pm25) AS avg_pm25
    FROM six_stations
    GROUP BY substr(date, 1, 4), substr(date, 6, 2)
)
SELECT year, ROUND(AVG(avg_pm25), 1) AS avg_pm25
FROM months
GROUP BY year
ORDER BY year;

-- name: station_by_year
-- Which stations changed? Months are averaged first, using the same dates in every year.
-- A year is shown only if all 12 months have at least 5 days, since a missing winter month would make it look clean.
WITH months AS (
    SELECT station_id, substr(date, 1, 4) AS year, substr(date, 6, 2) AS month,
           AVG(pm25) AS avg_pm25, COUNT(pm25) AS days
    FROM readings
    WHERE date >= '2020-01-01' AND substr(date, 6) <= '12-15'
    GROUP BY station_id, substr(date, 1, 4), substr(date, 6, 2)
    HAVING COUNT(pm25) >= 5
)
SELECT s.name AS station, m.year, ROUND(AVG(m.avg_pm25), 1) AS avg_pm25, SUM(m.days) AS days
FROM months m
JOIN stations s ON s.station_id = m.station_id
GROUP BY s.name, m.year
HAVING COUNT(*) = 12
ORDER BY s.name, m.year;

-- name: rabindra_bharati_ratio
-- When did it change? Rabindra Bharati divided by the average of the other stations, for each quarter.
WITH daily AS (
    SELECT date,
           AVG(CASE WHEN station_id = 296 THEN pm25 END)  AS rabindra_bharati,
           AVG(CASE WHEN station_id <> 296 THEN pm25 END) AS others
    FROM readings
    WHERE date >= '2020-01-01'
    GROUP BY date
)
SELECT substr(date, 1, 4) AS year,
       'Q' || ((CAST(substr(date, 6, 2) AS INTEGER) + 2) / 3) AS quarter,
       ROUND(AVG(rabindra_bharati) / AVG(others), 2) AS ratio,
       COUNT(*) AS days
FROM daily
WHERE rabindra_bharati IS NOT NULL AND others IS NOT NULL
GROUP BY year, quarter
ORDER BY year, quarter;

-- name: winter_trend
-- The same question for whole winters (November to February). 2025 means November 2025 to February 2026.
WITH winters AS (
    SELECT CAST(substr(date, 1, 4) AS INTEGER) - (substr(date, 6, 2) <= '02') AS winter,
           pm25
    FROM city_daily
    WHERE substr(date, 6, 2) IN ('11', '12', '01', '02')
)
SELECT winter,
       ROUND(AVG(pm25), 1) AS avg_pm25,
       SUM(pm25 > 60)      AS days_over_limit,
       COUNT(*)            AS days
FROM winters
WHERE winter BETWEEN 2020 AND 2025
GROUP BY winter
ORDER BY winter;

-- name: station_ranking
-- Where is the air worst? Only days when all seven stations have data.
SELECT RANK() OVER (ORDER BY AVG(r.pm25) DESC) AS place,
       s.name                                  AS station,
       ROUND(AVG(r.pm25), 1)                   AS avg_pm25,
       ROUND(AVG(r.pm10), 1)                   AS avg_pm10,
       SUM(r.pm25 > 60)                        AS days_over_limit,
       COUNT(*)                                AS days
FROM readings r
JOIN common_days c ON c.date = r.date
JOIN stations s    ON s.station_id = r.station_id
GROUP BY s.station_id, s.name
ORDER BY place;

-- name: ranking_by_year
-- Does the ranking hold in each year?
SELECT substr(r.date, 1, 4)  AS year,
       RANK() OVER (PARTITION BY substr(r.date, 1, 4) ORDER BY AVG(r.pm25) DESC) AS place,
       s.name                AS station,
       ROUND(AVG(r.pm25), 1) AS avg_pm25,
       COUNT(*)              AS days
FROM readings r
JOIN common_days c ON c.date = r.date
JOIN stations s    ON s.station_id = r.station_id
GROUP BY substr(r.date, 1, 4), s.station_id, s.name
ORDER BY year, place;

-- name: ranking_without_calculated
-- Does it hold if we drop every day on which any station's PM2.5 looks calculated from PM10?
WITH measured_days AS (
    SELECT r.date
    FROM readings r
    JOIN common_days c ON c.date = r.date
    GROUP BY r.date
    HAVING SUM(r.fixed_ratio) = 0
)
SELECT RANK() OVER (ORDER BY AVG(r.pm25) DESC) AS place,
       s.name                AS station,
       ROUND(AVG(r.pm25), 1) AS avg_pm25,
       COUNT(*)              AS days
FROM readings r
JOIN measured_days m ON m.date = r.date
JOIN stations s      ON s.station_id = r.station_id
GROUP BY s.station_id, s.name
ORDER BY place;

-- name: dry_vs_humid
-- Does weather matter within a month? Split each month's days into a drier and a more humid half.
WITH halves AS (
    SELECT substr(c.date, 1, 7) AS month,
           c.pm25,
           NTILE(2) OVER (PARTITION BY substr(c.date, 1, 7) ORDER BY w.humidity_pct) AS half
    FROM city_daily c
    JOIN weather w ON w.date = c.date
)
SELECT month,
       ROUND(AVG(CASE WHEN half = 1 THEN pm25 END), 1) AS drier_half,
       ROUND(AVG(CASE WHEN half = 2 THEN pm25 END), 1) AS humid_half,
       COUNT(*)                                        AS days
FROM halves
GROUP BY month
ORDER BY month;

-- name: weather_join
-- One row per day with city PM2.5 and weather, for the correlation and regression in the notebook.
SELECT c.date, c.pm25, w.temperature_c, w.humidity_pct, w.rain_mm, w.wind_kmh
FROM city_daily c
JOIN weather w ON w.date = c.date
ORDER BY c.date;

-- name: consulate_check
-- Does a separate monitor agree? US Consulate against the city average on the same days.
SELECT c.date, c.pm25 AS city, u.pm25 AS consulate
FROM city_daily c
JOIN consulate_daily u ON u.date = c.date
ORDER BY c.date;
