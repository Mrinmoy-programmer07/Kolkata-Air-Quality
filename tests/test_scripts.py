import sys
from importlib import import_module
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def test_excel_step_names_the_missing_step_when_there_is_no_database(tmp_path, monkeypatch):
    excel = import_module("03_build_excel")
    clean = tmp_path / "data" / "clean"
    clean.mkdir(parents=True)
    monkeypatch.setattr(excel, "ROOT", tmp_path)
    with pytest.raises(SystemExit, match="02_build_database.py"):
        excel.main()
    assert list(clean.iterdir()) == []  # no empty database left behind


def test_download_rejects_a_mistyped_part_before_doing_any_work(tmp_path, monkeypatch, capsys):
    download = import_module("01_download")
    (tmp_path / "weather_daily.csv").touch()  # already there, so "weather" needs no internet
    monkeypatch.setattr(download, "RAW", tmp_path)
    with pytest.raises(SystemExit, match="wether"):
        download.main(["weather", "wether"])
    assert capsys.readouterr().out == ""


def test_download_rejects_a_year_this_project_does_not_use(tmp_path, monkeypatch):
    download = import_module("01_download")
    monkeypatch.setattr(download, "RAW", tmp_path)
    with pytest.raises(SystemExit, match="2018"):
        download.main(["2018"])
