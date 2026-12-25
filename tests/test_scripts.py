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
