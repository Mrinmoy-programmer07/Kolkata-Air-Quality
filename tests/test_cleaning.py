import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import cleaning as c


def table(pm25, pm10=None, station="a", freq="15min"):
    times = pd.date_range("2025-01-01", periods=len(pm25), freq=freq)
    return pd.DataFrame({"station": station, "time": times, "pm25": pm25, "pm10": pm10 or [500.0] * len(pm25)})


def test_impossible_values_are_blanked_and_real_ones_kept():
    out = c.remove_impossible(table([-5.0, 0.0, 9999.9, 999.99, 40.0, 700.0]))
    assert out["pm25"].isna().tolist() == [True, True, True, True, False, False]


def test_stuck_run_is_blanked_but_run_at_the_limit_is_kept():
    out = c.remove_stuck(table([91.0] * 9 + [50.0] * 8))
    assert out["pm25"].isna().tolist() == [True] * 9 + [False] * 8


def test_same_value_at_two_stations_is_not_one_long_run():
    two = pd.concat([table([30.0] * 5, list(range(100, 105))), table([30.0] * 5, list(range(100, 105)), "b")])
    assert c.remove_stuck(two)["pm25"].notna().all()


def test_missing_readings_do_not_hide_a_stuck_sensor():
    out = c.remove_stuck(table([91.0] * 5 + [None] + [91.0] * 5))
    assert out["pm25"].isna().all()


def test_pm25_above_pm10_blanks_both():
    out = c.remove_pm25_above_pm10(table([80.0, 40.0], [50.0, 90.0]))
    assert out.loc[0, ["pm25", "pm10"]].isna().all()
    assert out.loc[1, ["pm25", "pm10"]].tolist() == [40.0, 90.0]


def test_day_needs_sixteen_hours():
    assert len(c.daily_averages(table([20.0] * 16, freq="h"))) == 1
    assert len(c.daily_averages(table([20.0] * 15, freq="h"))) == 0


def test_busy_hour_does_not_outweigh_quiet_hours():
    # hour 0 has four readings of 100, the next 15 hours have one reading of 20 each
    times = list(pd.date_range("2025-01-01", periods=4, freq="15min")) + list(
        pd.date_range("2025-01-01 01:00", periods=15, freq="h"))
    df = pd.DataFrame({"station": "a", "time": times, "pm25": [100.0] * 4 + [20.0] * 15, "pm10": 200.0})
    assert c.daily_averages(df)["pm25"].iloc[0] == (100 + 15 * 20) / 16


def test_fixed_ratio_day_is_flagged_and_normal_day_is_not():
    pm10 = [60.0, 80.0, 120.0, 90.0]
    assert c.fixed_ratio_days(table([v * 0.57 for v in pm10], pm10))["fixed_ratio"].tolist() == [True]
    assert c.fixed_ratio_days(table([30.0, 50.0, 55.0, 60.0], pm10))["fixed_ratio"].tolist() == [False]
