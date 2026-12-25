"""Cleaning rules for the pollution readings.

Each rule is one small function, so it can be tested and explained on its own.
A table of readings always has the columns: station, time, pm25, pm10.
"""
import pandas as pd

POLLUTANTS = ["pm25", "pm10"]
SENSOR_LIMIT = 999      # 999.99 and 9999.9 are error codes, not measurements
MAX_REPEATS = 8         # 8 identical readings in a row = 2 hours at one reading every 15 minutes
RATIO_SPREAD = 0.005    # a day whose PM2.5/PM10 ratio varies less than this was calculated, not measured
MIN_HOURS = 16          # India's AQI method needs 16 hours of data for a daily average


def load_raw(folder):
    """Read the yearly files. The source labels its times UTC, but they are Indian time (see the notebook)."""
    files = sorted(folder.glob("cpcb_kolkata_*.csv.gz"))
    raw = pd.concat([pd.read_csv(path, parse_dates=["time"]) for path in files], ignore_index=True)
    return raw.rename(columns={"site_id": "station"})[["station", "time", *POLLUTANTS]]


def remove_impossible(df):
    """Blank out error codes, negatives and exact zeros."""
    out = df.copy()
    for col in POLLUTANTS:
        out[col] = out[col].where((out[col] > 0) & (out[col] < SENSOR_LIMIT))
    return out


def remove_stuck(df, max_repeats=MAX_REPEATS):
    """Blank out a value that repeats more than max_repeats times in a row at one station."""
    out = df.sort_values(["station", "time"]).reset_index(drop=True)
    for col in POLLUTANTS:
        present = out[["station", col]].dropna()
        changed = (present[col] != present[col].shift()) | (present["station"] != present["station"].shift())
        run_length = present.groupby(changed.cumsum())[col].transform("size")
        out.loc[run_length.index[run_length > max_repeats], col] = float("nan")
    return out


def remove_pm25_above_pm10(df):
    """PM2.5 is part of PM10, so it cannot be larger. We can't tell which is wrong, so blank both."""
    out = df.copy()
    out.loc[out["pm25"] > out["pm10"], POLLUTANTS] = float("nan")
    return out


def fixed_ratio_days(df, spread=RATIO_SPREAD):
    """Find station-days where PM2.5 is a constant share of PM10, so one was calculated from the other."""
    ratio = (df["pm25"] / df["pm10"]).rename("ratio")
    by_day = ratio.groupby([df["station"], df["time"].dt.normalize().rename("date")])
    return (by_day.std() < spread).rename("fixed_ratio").reset_index()


def daily_averages(df, min_hours=MIN_HOURS):
    """Average to hours, then to days. Keep a day only if at least min_hours hours have data."""
    hourly = df.groupby(["station", df["time"].dt.floor("h").rename("hour")])[POLLUTANTS].mean()
    by_day = hourly.reset_index().assign(date=lambda d: d["hour"].dt.normalize()).groupby(["station", "date"])
    means, hours = by_day[POLLUTANTS].mean(), by_day[POLLUTANTS].count()
    daily = means.where(hours >= min_hours).round(2)
    daily["pm25_hours"], daily["pm10_hours"] = hours["pm25"], hours["pm10"]
    return daily.dropna(subset=POLLUTANTS, how="all").reset_index()


def clean_readings(raw):
    """Apply the three rules in order. Also return how many readings were left after each one."""
    steps = [("raw", lambda d: d), ("error codes, negatives, zeros removed", remove_impossible),
             ("stuck sensor runs removed", remove_stuck), ("PM2.5 above PM10 removed", remove_pm25_above_pm10)]
    df, log = raw, []
    for name, rule in steps:
        df = rule(df)
        log.append({"step": name, **df[POLLUTANTS].notna().sum().to_dict()})
    return df, pd.DataFrame(log)
