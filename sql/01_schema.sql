-- Step 2: tables for the Kolkata air quality database (SQLite).

DROP VIEW  IF EXISTS common_days;
DROP VIEW  IF EXISTS city_daily;
DROP TABLE IF EXISTS hourly_readings;
DROP TABLE IF EXISTS readings;
DROP TABLE IF EXISTS weather;
DROP TABLE IF EXISTS consulate_daily;
DROP TABLE IF EXISTS stations;

CREATE TABLE stations (
    station_id INTEGER PRIMARY KEY,          -- CPCB site number
    name       TEXT NOT NULL UNIQUE,
    latitude   REAL NOT NULL,
    longitude  REAL NOT NULL
);

CREATE TABLE weather (                       -- one row per day for the whole city
    date          TEXT PRIMARY KEY,          -- YYYY-MM-DD
    temperature_c REAL,
    humidity_pct  REAL,
    rain_mm       REAL,
    wind_kmh      REAL
);

CREATE TABLE readings (                      -- one row per station per day
    station_id  INTEGER NOT NULL REFERENCES stations (station_id),
    date        TEXT    NOT NULL,
    pm25        REAL CHECK (pm25 > 0),       -- daily average, micrograms per cubic metre
    pm10        REAL CHECK (pm10 > 0),
    pm25_hours  INTEGER NOT NULL CHECK (pm25_hours BETWEEN 0 AND 24),  -- hours with data behind the average
    pm10_hours  INTEGER NOT NULL CHECK (pm10_hours BETWEEN 0 AND 24),
    fixed_ratio INTEGER NOT NULL CHECK (fixed_ratio IN (0, 1)),        -- 1 = PM2.5 was a constant share of PM10 that day
    PRIMARY KEY (station_id, date)
);

CREATE TABLE consulate_daily (               -- a separate US Consulate monitor, used only as a check
    date TEXT PRIMARY KEY,
    pm25 REAL NOT NULL
);

CREATE TABLE hourly_readings (               -- for the time-of-day question
    station_id INTEGER NOT NULL REFERENCES stations (station_id),
    date       TEXT    NOT NULL,
    hour       INTEGER NOT NULL CHECK (hour BETWEEN 0 AND 23),
    pm25       REAL    NOT NULL,
    PRIMARY KEY (station_id, date, hour)
);

-- City average for a day, only when at least 5 of the 7 stations have data.
CREATE VIEW city_daily AS
SELECT date, AVG(pm25) AS pm25, COUNT(pm25) AS stations
FROM readings
WHERE date >= '2020-01-01'
GROUP BY date
HAVING COUNT(pm25) >= 5;

-- Days when all seven stations have data, so stations are compared fairly.
CREATE VIEW common_days AS
SELECT date
FROM readings
WHERE date >= '2020-01-01'
GROUP BY date
HAVING COUNT(pm25) = 7;
