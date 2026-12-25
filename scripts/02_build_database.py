"""Steps 2 and 3: clean the raw files, save the clean data, and load it into SQLite.

Usage: python scripts/02_build_database.py
"""
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

import cleaning

ROOT = Path(__file__).resolve().parents[1]
RAW, CLEAN = ROOT / "data" / "raw", ROOT / "data" / "clean"

STATIONS = pd.DataFrame([
    (296, "Rabindra Bharati", 22.5824635, 88.3572447),
    (309, "Victoria", 22.5448082, 88.3403691),
    (5110, "Fort William", 22.55664, 88.342674),
    (5111, "Jadavpur", 22.49929, 88.36917),
    (5126, "Rabindra Sarobar", 22.51106, 88.35142),
    (5129, "Bidhannagar", 22.58157048, 88.41002457),
    (5238, "Ballygunge", 22.5367507, 88.3638022),
], columns=["station_id", "name", "latitude", "longitude"])


def main():
    readings, log = cleaning.clean_readings(cleaning.load_raw(RAW))
    readings["station"] = readings["station"].str.removeprefix("site_").astype(int)
    unknown = set(readings["station"]) - set(STATIONS["station_id"])
    if unknown:
        raise ValueError(f"Stations missing from the list: {unknown}")

    daily = cleaning.daily_averages(readings).merge(
        cleaning.fixed_ratio_days(readings), on=["station", "date"], how="left")
    daily = daily.rename(columns={"station": "station_id"})
    daily["date"] = daily["date"].dt.strftime("%Y-%m-%d")
    daily["fixed_ratio"] = daily["fixed_ratio"].astype(int)
    daily = daily[["station_id", "date", "pm25", "pm10", "pm25_hours", "pm10_hours", "fixed_ratio"]]

    hourly = readings.dropna(subset=["pm25"])
    hourly = hourly.groupby([hourly["station"].rename("station_id"), hourly["time"].dt.strftime("%Y-%m-%d").rename("date"),
                             hourly["time"].dt.hour.rename("hour")])["pm25"].mean().round(2).reset_index()

    consulate = pd.read_csv(RAW / "us_consulate_hourly.csv", parse_dates=["time"]).assign(station="consulate", pm10=float("nan"))
    consulate = cleaning.daily_averages(cleaning.remove_stuck(cleaning.remove_impossible(consulate)))
    consulate = consulate.assign(date=consulate["date"].dt.strftime("%Y-%m-%d"))[["date", "pm25"]]

    weather = pd.read_csv(RAW / "weather_daily.csv", skiprows=3)
    weather.columns = ["date", "temperature_c", "humidity_pct", "rain_mm", "wind_kmh"]

    tables = {"stations": STATIONS, "weather": weather, "consulate_daily": consulate,
              "readings": daily, "hourly_readings": hourly}
    CLEAN.mkdir(parents=True, exist_ok=True)
    log.to_csv(CLEAN / "cleaning_log.csv", index=False)
    with closing(sqlite3.connect(CLEAN / "air_quality.db")) as db:
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript((ROOT / "sql" / "01_schema.sql").read_text(encoding="utf-8"))
        for name, table in tables.items():
            table.to_sql(name, db, if_exists="append", index=False)
            if name != "hourly_readings":
                table.to_csv(CLEAN / f"{name}.csv", index=False)
        db.commit()
    print(log.to_string(index=False))
    print({name: len(table) for name, table in tables.items()})


if __name__ == "__main__":
    main()
