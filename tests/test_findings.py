"""Check that the figures in the README still match the clean data."""
import re
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")
BLOCKS = (ROOT / "sql" / "02_analysis.sql").read_text(encoding="utf-8").split("-- name: ")[1:]
QUERIES = dict(block.split("\n", 1) for block in BLOCKS)


@pytest.fixture(scope="module")
def run():
    """Load the clean CSV files into a temporary database, and return a function that runs a query on it."""
    db = sqlite3.connect(":memory:")
    db.executescript((ROOT / "sql" / "01_schema.sql").read_text(encoding="utf-8"))
    for name in ["stations", "weather", "consulate_daily", "readings"]:
        pd.read_csv(ROOT / "data" / "clean" / f"{name}.csv").to_sql(name, db, if_exists="append", index=False)
    yield lambda query: pd.read_sql(QUERIES.get(query, query), db)
    db.close()


def test_winter_and_monsoon(run):
    seasons = run("seasons").set_index("season")
    assert seasons.loc["Winter (Nov-Feb)"].tolist() == [86.5, 675, 820]
    assert seasons.loc["Monsoon (Jun-Sep)"].tolist() == [20.7, 4, 845]


def test_sql_example_gives_the_table_below_it(run):
    result = run(re.search(r"```sql\n(.*?)```", README, re.DOTALL).group(1))
    shown = {line.split("|")[1].strip(): [cell.strip() for cell in line.split("|")[2:-1]]
             for line in README.splitlines() if line.startswith(("| Year", "| Average PM2.5", "| Change"))}
    assert result["year"].tolist() == shown["Year"]
    assert result["avg_pm25"].tolist() == [float(value) for value in shown["Average PM2.5"]]
    assert result["change"].tolist()[1:] == [float(value) for value in shown["Change"][1:]]


def test_one_station_exaggerates_the_fall(run):
    def fall(query):
        by_year = run(query).set_index("year")["avg_pm25"]
        return round(100 * (1 - by_year["2023"] / by_year["2021"]))
    assert fall("yearly_trend") == 17
    assert fall("yearly_trend_without_rabindra_bharati") == 8


def test_rabindra_sarobar_is_cleanest_overall_and_every_year(run):
    lowest = run("station_ranking").iloc[-1]
    assert (lowest["station"], lowest["avg_pm25"], lowest["days"]) == ("Rabindra Sarobar", 39.1, 1672)
    by_year = run("ranking_by_year")
    assert by_year.loc[by_year["place"] == 7, "station"].tolist() == ["Rabindra Sarobar"] * 7


def test_drier_half_was_dirtier(run):
    halves = run("dry_vs_humid")
    assert ((halves["drier_half"] > halves["humid_half"]).sum(), len(halves)) == (70, 84)


def test_consulate_agrees_on_the_pattern(run):
    check = run("consulate_check")
    assert (len(check), round(check["city"].corr(check["consulate"]), 2)) == (733, 0.97)
