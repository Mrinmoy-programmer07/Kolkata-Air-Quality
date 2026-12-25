import sqlite3
from pathlib import Path

import pytest

SQL = Path(__file__).resolve().parents[1] / "sql"
GOOD = {"station_id": 1, "date": "2025-01-01", "pm25": 40.0, "pm10": 80.0, "pm25_hours": 24, "pm10_hours": 24, "fixed_ratio": 0}


@pytest.fixture
def db():
    """An empty database with the real tables and views, and seven made-up stations."""
    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript((SQL / "01_schema.sql").read_text(encoding="utf-8"))
    connection.executemany("INSERT INTO stations VALUES (?, ?, 22.5, 88.3)", [(i, f"Station {i}") for i in range(1, 8)])
    yield connection
    connection.close()


def add(db, **changes):
    db.execute("""INSERT INTO readings (station_id, date, pm25, pm10, pm25_hours, pm10_hours, fixed_ratio)
                  VALUES (:station_id, :date, :pm25, :pm10, :pm25_hours, :pm10_hours, :fixed_ratio)""", GOOD | changes)


def test_normal_day_and_day_without_pm25_are_accepted(db):
    add(db)
    add(db, station_id=2, pm25=None, pm25_hours=0)
    assert db.execute("SELECT COUNT(*) FROM readings").fetchone() == (2,)


@pytest.mark.parametrize("mistake", [
    {"pm25": -5.0}, {"pm10": 0.0}, {"pm25_hours": 25}, {"pm10_hours": -1}, {"fixed_ratio": 2}, {"station_id": 99}])
def test_impossible_rows_are_refused(db, mistake):
    with pytest.raises(sqlite3.IntegrityError):
        add(db, **mistake)


def test_city_average_needs_five_stations(db):
    for station in range(1, 5):
        add(db, station_id=station, pm25=10.0 * station)
    assert db.execute("SELECT * FROM city_daily").fetchall() == []
    add(db, station_id=5, pm25=50.0)
    assert db.execute("SELECT * FROM city_daily").fetchall() == [("2025-01-01", 30.0, 5)]


def test_stations_are_compared_only_when_all_seven_have_pm25(db):
    for station in range(1, 7):
        add(db, station_id=station)
    add(db, station_id=7, pm25=None, pm25_hours=0)  # PM10 only
    assert db.execute("SELECT * FROM common_days").fetchall() == []
    db.execute("UPDATE readings SET pm25 = 40, pm25_hours = 24 WHERE station_id = 7")
    assert db.execute("SELECT * FROM common_days").fetchall() == [("2025-01-01",)]


def test_views_leave_out_2019(db):
    for station in range(1, 8):
        add(db, station_id=station, date="2019-12-31")
    assert db.execute("SELECT * FROM city_daily").fetchall() == []
    assert db.execute("SELECT * FROM common_days").fetchall() == []
