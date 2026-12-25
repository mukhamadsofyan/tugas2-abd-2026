"""Test query engine memakai data kecil buatan, jadi tidak perlu internet atau file asli."""
import sys
from datetime import date
from pathlib import Path

import duckdb
import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import queries as q  # noqa: E402


@pytest.fixture
def con():
    koneksi = duckdb.connect()
    koneksi.sql("SET TimeZone = 'UTC'")
    return koneksi


@pytest.fixture
def hotspot(con, monkeypatch):
    """Ganti sumber hotspot dengan 4 titik: 3 pada 1 Januari, 1 pada 2 Januari."""
    con.execute("""
        CREATE TABLE hs AS SELECT * FROM (VALUES
            (0.1, 109.1, TIMESTAMPTZ '2024-01-01 01:00:00+00', 10.0, 'h'),
            (0.2, 109.2, TIMESTAMPTZ '2024-01-01 02:00:00+00', 20.0, 'n'),
            (0.3, 109.3, TIMESTAMPTZ '2024-01-01 03:00:00+00', 30.0, NULL),
            (2.1, 115.1, TIMESTAMPTZ '2024-01-02 01:00:00+00', 40.0, 'l')
        ) AS t(lat, lon, acquired_at, frp_mw, confidence_class)
    """)
    monkeypatch.setattr(q, "HOTSPOT", "hs")


def test_hotspot_harian_menjumlah_per_tanggal(con, hotspot):
    hasil = q.hotspot_harian(con)
    assert hasil["tanggal"].to_list() == [date(2024, 1, 1), date(2024, 1, 2)]
    assert hasil["n_hotspot"].to_list() == [3, 1]
    assert hasil["total_frp_mw"].to_list() == [60.0, 40.0]


def test_filter_confidence_dan_null(con, hotspot):
    assert q.hotspot_harian(con, ["h"])["n_hotspot"].sum() == 1
    assert q.hotspot_harian(con, ["h"], sertakan_null=True)["n_hotspot"].sum() == 2


def test_parameter_tidak_dibaca_sebagai_sql(con, hotspot):
    assert q.hotspot_harian(con, ["h') OR 1=1 --"]).height == 0


def test_hotspot_per_grid_mengurutkan_dan_membatasi(con, hotspot):
    hasil = q.hotspot_per_grid(con, res=0.5, top_n=1)
    assert hasil.height == 1
    assert hasil["n_hotspot"][0] == 3


def test_moving_average():
    df = pl.DataFrame({"tanggal": [3, 1, 2], "nilai": [30.0, 10.0, 20.0]})
    hasil = q.moving_average(df, "nilai", window=2)
    assert hasil["ma_2_nilai"].to_list() == [None, 15.0, 25.0]


def test_deteksi_outlier_iqr():
    df = pl.DataFrame({"nilai": [10.0, 11.0, 12.0, 13.0, 500.0]})
    hasil = q.deteksi_outlier_iqr(df, "nilai")
    assert hasil["is_outlier"].to_list() == [False, False, False, False, True]