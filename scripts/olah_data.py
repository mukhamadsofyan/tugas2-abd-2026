"""Bersihkan hotspot mentah lalu buat tabel harian.

Jalankan dari folder repo: python scripts/download_data.py && python scripts/bersihkan_data.py
"""
import os
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
MENTAH = (DATA / "raw" / "hotspot_kalimantan.parquet").as_posix()
BERSIH = (DATA / "hotspot_kalimantan.parquet").as_posix()

# Aturan validasi: waktu dan koordinat wajib ada, koordinat di kotak Kalimantan, FRP tidak negatif.
VALID = """
    acquired_at IS NOT NULL
    AND lat BETWEEN -4.5 AND 7.5
    AND lon BETWEEN 108.0 AND 119.5
    AND (frp_mw IS NULL OR frp_mw >= 0)
"""


def bersihkan(con, sumber: str, tujuan: str) -> dict:
    """Buang baris tidak valid dan duplikat persis, lalu tulis Parquet (diproses DuckDB, out-of-core)."""
    baca = f"read_parquet('{sumber}')"
    total = con.sql(f"SELECT COUNT(*) FROM {baca}").fetchall()[0][0]
    valid = con.sql(f"SELECT COUNT(*) FROM {baca} WHERE {VALID}").fetchall()[0][0]
    con.execute(f"COPY (SELECT DISTINCT * FROM {baca} WHERE {VALID}) TO '{tujuan}' (FORMAT PARQUET)")
    akhir = con.sql(f"SELECT COUNT(*) FROM read_parquet('{tujuan}')").fetchall()[0][0]
    return {"mentah": total, "tidak_valid": total - valid, "duplikat": valid - akhir, "bersih": akhir}


def main() -> None:
    con = duckdb.connect()
    print(bersihkan(con, MENTAH, BERSIH))

    # queries.py membaca DATA_DIR saat di-import, jadi diatur dulu agar memakai data lokal
    os.environ["DATA_DIR"] = DATA.as_posix()
    sys.path.insert(0, str(ROOT / "src"))
    from queries import dataset_harian_kubu_raya

    harian = dataset_harian_kubu_raya(con)
    harian.write_parquet(DATA / "harian_kubu_raya.parquet")
    print("harian_kubu_raya:", harian.height, "baris")


if __name__ == "__main__":
    main()