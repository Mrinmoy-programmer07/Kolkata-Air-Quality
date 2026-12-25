"""Step 1: download the raw data.

Pollution: 15-minute readings from India's Central Pollution Control Board (CPCB), as republished
           in the india-cpcb-aqi dataset. Each year is one large file for all of India, so this
           script downloads it, keeps only the Kolkata rows, and deletes the large file.
Official:  CPCB's own daily averages from the same dataset, used to check mine.
Check:     hourly PM2.5 from the separate US Consulate monitor, from the OpenAQ public archive.
Weather:   ERA5 daily weather for central Kolkata, from the Open-Meteo archive. ERA5 uses one method for
           every year. Open-Meteo's default mix changes method in 2025, which looks like a drop in wind.

Usage:
    python scripts/01_download.py               # everything (about 2.7 GB of downloads)
    python scripts/01_download.py 2024 weather  # only the named parts

A part that is already in data/raw is skipped, so it is safe to run again.
"""
import csv
import gzip
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb
import requests

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
DATASET = "https://github.com/Vonter/india-cpcb-aqi/releases/download/dataset/"
OPENAQ = "https://openaq-data-archive.s3.amazonaws.com/"
CONSULATE_ID = 8172  # OpenAQ location id
WEATHER = "https://archive-api.open-meteo.com/v1/archive"
YEARS = range(2019, 2027)
WEATHER_START, WEATHER_END = "2019-01-01", "2026-12-15"


def download_cpcb(name, remote_file, local_file):
    target = RAW / local_file
    if target.exists():
        print(f"{name}: already downloaded")
        return
    with tempfile.TemporaryDirectory() as folder:
        big_file = Path(folder) / "india.parquet"
        with requests.get(DATASET + remote_file, stream=True, timeout=60) as reply:
            reply.raise_for_status()
            with open(big_file, "wb") as out:
                for chunk in reply.iter_content(1 << 20):
                    out.write(chunk)
        partial = target.with_name(target.name + ".partial")
        with duckdb.connect() as db:
            db.execute("SET threads = 2")
            db.execute("SET TimeZone = 'UTC'")  # write the times exactly as they are in the file
            db.execute(f"""
                COPY (
                    SELECT "Station ID" AS site_id,
                           strftime("Timestamp", '%Y-%m-%d %H:%M') AS time,
                           "PM2.5 (µg/m³)" AS pm25,
                           "PM10 (µg/m³)"  AS pm10
                    FROM '{big_file.as_posix()}'
                    WHERE City = 'Kolkata' AND ("PM2.5 (µg/m³)" IS NOT NULL OR "PM10 (µg/m³)" IS NOT NULL)
                    ORDER BY site_id, time
                ) TO '{partial.as_posix()}' (FORMAT csv, HEADER, COMPRESSION gzip)""")
            rows, sites = db.execute(
                f"SELECT count(*), count(DISTINCT site_id) FROM read_csv('{partial.as_posix()}', compression = 'gzip')").fetchone()
    partial.replace(target)  # only a complete download gets the final name
    print(f"{name}: {rows:,} rows, {sites} stations")


def download_year(year):
    download_cpcb(year, f"cpcb-air-quality-{year}.parquet", f"cpcb_kolkata_{year}.csv.gz")


def download_official():
    download_cpcb("official", "cpcb-daily-air-quality.parquet", "cpcb_official_daily.csv.gz")


def download_consulate():
    target = RAW / "us_consulate_hourly.csv"
    if target.exists():
        print("consulate: already downloaded")
        return
    listing = requests.get(OPENAQ, timeout=60, params={
        "list-type": 2, "prefix": f"records/csv.gz/locationid={CONSULATE_ID}/"})
    listing.raise_for_status()
    if "<IsTruncated>true" in listing.text:
        raise ValueError("consulate: more than one page of files")

    def read_day(key):
        reply = requests.get(OPENAQ + key, timeout=60)
        reply.raise_for_status()
        return list(csv.DictReader(gzip.decompress(reply.content).decode("utf-8").splitlines()))

    with ThreadPoolExecutor(8) as pool:
        days = list(pool.map(read_day, sorted(re.findall(r"<Key>([^<]+)</Key>", listing.text))))
    rows = [(r["datetime"][:16].replace("T", " "), r["value"]) for day in days for r in day if r["parameter"] == "pm25"]
    with open(target, "w", encoding="utf-8", newline="") as out:
        csv.writer(out).writerows([("time", "pm25"), *rows])
    print(f"consulate: {len(rows):,} hours")


def download_weather():
    target = RAW / "weather_daily.csv"
    if target.exists():
        print("weather: already downloaded")
        return
    reply = requests.get(WEATHER, timeout=60, params={
        "latitude": 22.5448, "longitude": 88.3426, "timezone": "Asia/Kolkata",
        "start_date": WEATHER_START, "end_date": WEATHER_END, "format": "csv", "models": "era5",
        "daily": "temperature_2m_mean,relative_humidity_2m_mean,precipitation_sum,wind_speed_10m_mean",
    })
    reply.raise_for_status()
    target.write_text(reply.text, encoding="utf-8", newline="")
    print(f"weather: {len(reply.text.splitlines()) - 4} days")


def main(parts):
    others = {"official": download_official, "consulate": download_consulate, "weather": download_weather}
    choices = [*map(str, YEARS), *others]
    unknown = [part for part in parts if part not in choices]
    if unknown:  # stop before downloading anything
        raise SystemExit(f"Unknown part: {', '.join(unknown)}. Choose from: {', '.join(choices)}")
    RAW.mkdir(parents=True, exist_ok=True)
    for part in parts or choices:
        others[part]() if part in others else download_year(part)


if __name__ == "__main__":
    main(sys.argv[1:])
