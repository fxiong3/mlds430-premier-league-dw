"""Unit tests for the extraction layer.

Network is stubbed so tests are fast and deterministic.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from extract import extract as ex  # noqa: E402


class _FakeResponse:
    def __init__(self, content: bytes, status_code: int = 200):
        self.content = content
        self.status_code = status_code

    @property
    def ok(self) -> bool:
        return self.status_code < 400


_SAMPLE_CSV = (
    b"Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR,HS,AS,HST,AST,"
    b"HC,AC,HY,AY,HR,AR,B365H,B365D,B365A\n"
    b"E0,08/08/15,Arsenal,West Ham,0,2,A,22,8,6,4,11,2,1,2,0,0,1.30,5.0,10.0\n"
    b"E0,09/08/2015,Newcastle,Southampton,2,2,D,10,9,5,5,4,4,2,1,0,0,2.10,3.4,3.5\n"
)


def test_season_catalog_codes_and_labels():
    cat = ex.season_catalog(2015, 2017)
    assert cat == [("1516", "2015-16"), ("1617", "2016-17"), ("1718", "2017-18")]


def test_season_catalog_century_rollover():
    # 2019-20 -> code "1920", 2020-21 -> "2021"
    cat = dict(ex.season_catalog(2019, 2020))
    assert cat["1920"] == "2019-20"
    assert cat["2021"] == "2020-21"


def test_fetch_season_shapes_and_normalises_dates(monkeypatch):
    monkeypatch.setattr(ex.requests, "get", lambda *a, **k: _FakeResponse(_SAMPLE_CSV))
    df = ex.fetch_season("1516", "2015-16")

    assert df is not None
    assert len(df) == 2
    assert df["season"].unique().tolist() == ["2015-16"]
    # Mixed DD/MM/YY and DD/MM/YYYY both normalise to ISO.
    assert df["Date"].tolist() == ["2015-08-08", "2015-08-09"]
    assert "source_file" in df.columns and "load_ts" in df.columns
    assert df["FTR"].tolist() == ["A", "D"]


def test_fetch_season_missing_returns_none(monkeypatch):
    monkeypatch.setattr(
        ex.requests, "get", lambda *a, **k: _FakeResponse(b"", status_code=404)
    )
    assert ex.fetch_season("9999", "9999-00") is None


def test_extract_writes_combined_csv(tmp_path, monkeypatch):
    monkeypatch.setattr(ex.requests, "get", lambda *a, **k: _FakeResponse(_SAMPLE_CSV))
    out = tmp_path / "matches.csv"
    combined = ex.extract(2015, 2015, out)

    assert out.exists()
    on_disk = pd.read_csv(out)
    assert len(on_disk) == len(combined) == 2
    assert set(["season", "Date", "HomeTeam", "FTR", "B365H"]).issubset(on_disk.columns)


def test_extract_raises_when_nothing_downloaded(tmp_path, monkeypatch):
    monkeypatch.setattr(
        ex.requests, "get", lambda *a, **k: _FakeResponse(b"", status_code=404)
    )
    with pytest.raises(RuntimeError):
        ex.extract(2015, 2015, tmp_path / "matches.csv")
