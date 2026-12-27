import os

import duckdb
import polars as pl

# Data dibaca dari HuggingFace Datasets. Untuk uji lokal, set environment variable DATA_DIR=data
DATA_DIR = os.getenv("DATA_DIR", "hf://datasets/SoftMottionn/karhutla-kalimantan")


def _src(nama_file: str) -> str:
    return f"read_parquet('{DATA_DIR}/{nama_file}')"


HOTSPOT_RAW = _src("hotspot_kalimantan.parquet")
PM25_OBS = _src("pm25_observasi_kalimantan.parquet")
WEATHER = _src("weather_kubu_raya.parquet")
CAMS = _src("cams_kubu_raya.parquet")
PRAKIRAAN = _src("prakiraan_cuaca_kalimantan.parquet")

# Zona waktu untuk memotong tanggal. Data cuaca/CAMS = 1018 hari penuh di UTC.
# Kalau diganti ke 'Asia/Pontianak' (WIB), hari pertama dan terakhir tidak penuh 24 jam;
# fungsi harian memberi kolom n_jam dan membuang hari tidak penuh secara default.
TZ = "UTC"
if TZ not in {"UTC", "Asia/Jakarta", "Asia/Pontianak"}:
    raise ValueError("TZ tidak dikenal")

# Deduplikasi hotspot. Ubah ke True HANYA kalau cek_duplikat() menunjukkan ada duplikat.
# Aturan: titik dengan (lat, lon, acquired_at) sama dianggap satu; kalau ada beberapa sensor,
# baris yang source_sensor-nya BUKAN 'NRT' diutamakan (asumsi: SP lebih final dari NRT).
# Cek dulu nilai source_sensor yang sebenarnya, sesuaikan kalau penamaannya beda.
DEDUP = False

if DEDUP:
    HOTSPOT = f"""(
        SELECT * FROM {HOTSPOT_RAW}
        QUALIFY ROW_NUMBER() OVER (
            PARTITION BY lat, lon, acquired_at
            ORDER BY (source_sensor ILIKE '%NRT%') ASC
        ) = 1
    )"""
else:
    HOTSPOT = HOTSPOT_RAW


def _sql(con: duckdb.DuckDBPyConnection, sql: str, params: list | None = None) -> pl.DataFrame:
    """Jalankan kueri. Nilai dari pengguna dikirim lewat params (tanda ?), bukan disisipkan ke teks SQL."""
    return con.sql(sql, params=params).pl()


# ---------------------------------------------------------------- utilitas

def cek_nilai_unik(con, source: str, kolom: str) -> pl.DataFrame:
    """Nilai unik suatu kolom beserta jumlahnya (NULL ikut dihitung)."""
    return _sql(con, f"SELECT {kolom}, COUNT(*) AS n FROM {source} GROUP BY 1 ORDER BY n DESC")


def cek_duplikat(con) -> pl.DataFrame:
    """Diagnosis duplikat hotspot pada data mentah (hanya memakai kolom yang pasti ada)."""
    return _sql(con, f"""
        SELECT
            (SELECT COUNT(*) FROM {HOTSPOT_RAW}) AS total,
            (SELECT COUNT(*) FROM (SELECT DISTINCT * FROM {HOTSPOT_RAW})) AS unik_semua_kolom,
            (SELECT COUNT(*) FROM (SELECT DISTINCT lat, lon, acquired_at FROM {HOTSPOT_RAW})) AS unik_lat_lon_waktu
    """)


def periode_per_sensor(con) -> pl.DataFrame:
    """Rentang waktu dan jumlah baris tiap source_sensor (apakah NRT dan SP berbagi periode)."""
    return _sql(con, f"""
        SELECT source_sensor, MIN(acquired_at) AS awal, MAX(acquired_at) AS akhir, COUNT(*) AS n
        FROM {HOTSPOT_RAW}
        GROUP BY 1 ORDER BY 1
    """)


# ---------------------------------------------------------------- hotspot

def hotspot_harian(con, confidence=None, sertakan_null: bool = False) -> pl.DataFrame:
    """Jumlah hotspot dan total FRP per hari se-Kalimantan.

    confidence: list confidence_class, mis. ['h', 'n']. None = semua baris (termasuk NULL).
    sertakan_null: kalau confidence diberikan, True = baris confidence NULL ikut dihitung.
    """
    filt, params = "", None
    if confidence:
        kondisi = "list_contains(?, confidence_class)"
        if sertakan_null:
            kondisi += " OR confidence_class IS NULL"
        filt = f"WHERE {kondisi}"
        params = [list(confidence)]
    return _sql(con, f"""
        SELECT CAST(acquired_at AT TIME ZONE '{TZ}' AS DATE) AS tanggal,
               COUNT(*) AS n_hotspot,
               ROUND(SUM(frp_mw), 2) AS total_frp_mw
        FROM {HOTSPOT} {filt}
        GROUP BY 1 ORDER BY 1
    """, params)


def hotspot_bulanan(con) -> pl.DataFrame:
    """Jumlah hotspot per bulan."""
    return _sql(con, f"""
        SELECT date_trunc('month', CAST(acquired_at AT TIME ZONE '{TZ}' AS DATE)) AS bulan,
               COUNT(*) AS n_hotspot
        FROM {HOTSPOT}
        GROUP BY 1 ORDER BY 1
    """)


def hotspot_per_grid(con, res: float = 0.5, top_n: int = 20) -> pl.DataFrame:
    """Pengganti 'per wilayah': grid res x res derajat (0.5 derajat sekitar 55 km)."""
    return _sql(con, f"""
        SELECT FLOOR(lat / ?) * ? AS lat_grid,
               FLOOR(lon / ?) * ? AS lon_grid,
               COUNT(*) AS n_hotspot,
               ROUND(AVG(frp_mw), 2) AS rata_frp
        FROM {HOTSPOT}
        GROUP BY 1, 2
        ORDER BY n_hotspot DESC
        LIMIT ?
    """, [res, res, res, res, top_n])


# ---------------------------------------------------------------- PM2.5 observasi

def pm25_per_stasiun(con) -> pl.DataFrame:
    """Ringkasan PM2.5 observasi per stasiun (n kecil, hati-hati menafsirkan)."""
    return _sql(con, f"""
        SELECT stasiun,
               COUNT(*) AS n,
               ROUND(AVG(pm25_ug_m3), 2) AS rata_pm25,
               ROUND(MEDIAN(pm25_ug_m3), 2) AS median_pm25,
               ROUND(MAX(pm25_ug_m3), 2) AS maks_pm25
        FROM {PM25_OBS}
        GROUP BY 1 ORDER BY rata_pm25 DESC
    """)


# ---------------------------------------------------------------- cuaca + CAMS

def cuaca_cams_harian(con, hanya_hari_penuh: bool = True) -> pl.DataFrame:
    """Gabungan cuaca + CAMS Kubu Raya per hari (join per jam lalu diagregasi).

    n_jam = jumlah jam yang tergabung pada hari itu. hanya_hari_penuh=True membuang hari
    dengan n_jam < 24 (relevan kalau TZ bukan UTC).
    """
    having = "HAVING COUNT(*) = 24" if hanya_hari_penuh else ""
    return _sql(con, f"""
        SELECT CAST(w.valid_at AT TIME ZONE '{TZ}' AS DATE) AS tanggal,
               COUNT(*) AS n_jam,
               ROUND(AVG(c.pm25_ug_m3), 2) AS pm25_cams,
               ROUND(AVG(w.temperature_c), 2) AS suhu,
               ROUND(AVG(w.rh_pct), 1) AS rh,
               ROUND(SUM(w.precip_mm), 2) AS hujan_mm,
               ROUND(AVG(w.wind_speed_ms), 2) AS angin_ms,
               ROUND(AVG(w.boundary_layer_height_m), 0) AS pblh
        FROM {WEATHER} w
        JOIN {CAMS} c USING (valid_at)
        GROUP BY 1
        {having}
        ORDER BY 1
    """)


def dataset_harian_kubu_raya(con, radius_deg: float = 1.0, hanya_hari_penuh: bool = True) -> pl.DataFrame:
    """Tabel analisis utama: cuaca + CAMS per hari, ditambah hotspot di sekitar Kubu Raya."""
    having = "HAVING COUNT(*) = 24" if hanya_hari_penuh else ""
    return _sql(con, f"""
        WITH pusat AS (
            SELECT AVG(lat) AS lat0, AVG(lon) AS lon0 FROM {WEATHER}
        ),
        hs AS (
            SELECT CAST(h.acquired_at AT TIME ZONE '{TZ}' AS DATE) AS tanggal,
                   COUNT(*) AS n_hotspot_sekitar,
                   SUM(h.frp_mw) AS frp_sekitar
            FROM {HOTSPOT} h, pusat p
            WHERE h.lat BETWEEN p.lat0 - ? AND p.lat0 + ?
              AND h.lon BETWEEN p.lon0 - ? AND p.lon0 + ?
            GROUP BY 1
        ),
        cw AS (
            SELECT CAST(w.valid_at AT TIME ZONE '{TZ}' AS DATE) AS tanggal,
                   COUNT(*) AS n_jam,
                   AVG(c.pm25_ug_m3) AS pm25_cams,
                   AVG(w.temperature_c) AS suhu,
                   AVG(w.rh_pct) AS rh,
                   SUM(w.precip_mm) AS hujan_mm,
                   AVG(w.wind_speed_ms) AS angin_ms
            FROM {WEATHER} w
            JOIN {CAMS} c USING (valid_at)
            GROUP BY 1
            {having}
        )
        SELECT cw.tanggal,
               cw.n_jam,
               ROUND(cw.pm25_cams, 2) AS pm25_cams,
               ROUND(cw.suhu, 2) AS suhu,
               ROUND(cw.rh, 1) AS rh,
               ROUND(cw.hujan_mm, 2) AS hujan_mm,
               ROUND(cw.angin_ms, 2) AS angin_ms,
               COALESCE(hs.n_hotspot_sekitar, 0) AS n_hotspot_sekitar,
               ROUND(COALESCE(hs.frp_sekitar, 0), 2) AS frp_sekitar
        FROM cw
        LEFT JOIN hs USING (tanggal)
        ORDER BY cw.tanggal
    """, [radius_deg] * 4)


# ---------------------------------------------------------------- akses data untuk dashboard

TABEL = {
    "harian": _src("harian_kubu_raya.parquet"),
    "cams": CAMS,
    "cuaca": WEATHER,
    "hotspot": HOTSPOT,
    "pm25": PM25_OBS,
    "prakiraan": PRAKIRAAN,
    "prediksi": _src("prediksi_pm25.parquet"),
}


def koneksi() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.sql("SET TimeZone = 'UTC'")
    return con


def baca_tabel(con, nama: str, limit: int | None = None) -> pl.DataFrame:
    """Isi salah satu tabel di TABEL (nama di luar daftar ditolak)."""
    if limit is None:
        return _sql(con, f"SELECT * FROM {TABEL[nama]}")
    return _sql(con, f"SELECT * FROM {TABEL[nama]} LIMIT ?", [limit])


def jumlah_baris(con, nama: str) -> int:
    return con.sql(f"SELECT COUNT(*) FROM {TABEL[nama]}").fetchall()[0][0]


def skema(con, nama: str) -> pl.DataFrame:
    return _sql(con, f"SELECT column_name AS kolom, column_type AS tipe FROM (DESCRIBE SELECT * FROM {TABEL[nama]})")


def hotspot_bulanan_sensor(con) -> pl.DataFrame:
    return _sql(con, f"""
        SELECT date_trunc('month', CAST(acquired_at AT TIME ZONE '{TZ}' AS DATE)) AS bulan,
               source_sensor AS sensor, COUNT(*) AS n
        FROM {HOTSPOT}
        GROUP BY 1, 2 ORDER BY 1, 2
    """)


def hotspot_titik(con, awal, akhir, sensors=(), frp_min: float = 0, batas: int = 8000):
    """Titik hotspot pada rentang tanggal. Mengembalikan (sampel acak maks. `batas` baris, total)."""
    where = [f"CAST(acquired_at AT TIME ZONE '{TZ}' AS DATE) BETWEEN ? AND ?"]
    params = [awal, akhir]
    if sensors:
        where.append("list_contains(?, source_sensor)")
        params.append(list(sensors))
    if frp_min > 0:
        where.append("COALESCE(frp_mw, 0) >= ?")
        params.append(float(frp_min))
    sql = f"SELECT lat, lon, frp_mw AS frp FROM {HOTSPOT} WHERE {' AND '.join(where)}"
    total = _sql(con, f"SELECT COUNT(*) AS n FROM ({sql})", params)["n"][0]
    return _sql(con, f"{sql} ORDER BY random() LIMIT ?", params + [int(batas)]), total


# ---------------------------------------------------------------- Polars

def moving_average(df: pl.DataFrame, kolom: str, window: int = 7, urut: str = "tanggal") -> pl.DataFrame:
    """Rata-rata bergerak (trailing). window-1 baris pertama bernilai null."""
    return (
        df.sort(urut)
          .with_columns(
              pl.col(kolom).rolling_mean(window_size=window).round(2).alias(f"ma_{window}_{kolom}")
          )
    )


def deteksi_outlier_iqr(df: pl.DataFrame, kolom: str, k: float = 1.5) -> pl.DataFrame:
    """Tandai outlier dengan metode IQR di kolom `is_outlier` (null tetap null)."""
    q1, q3 = df[kolom].quantile(0.25), df[kolom].quantile(0.75)
    iqr = q3 - q1
    return df.with_columns(
        ((pl.col(kolom) < q1 - k * iqr) | (pl.col(kolom) > q3 + k * iqr)).alias("is_outlier")
    )


# ---------------------------------------------------------------- pengecekan

if __name__ == "__main__":
    con = duckdb.connect()
    pl.Config.set_tbl_rows(50)
    pl.Config.set_tbl_cols(-1)

    # 0. diagnosis duplikat (data mentah) dan status DEDUP
    print("DEDUP aktif:", DEDUP)
    print(periode_per_sensor(con))
    dup = cek_duplikat(con)
    print(dup)

    # Total dihitung langsung dari sumber yang dipakai, bukan angka yang ditulis manual.
    total = con.sql(f"SELECT COUNT(*) FROM {HOTSPOT}").fetchall()[0][0]
    print("total hotspot dipakai:", total)
    if DEDUP:
        assert total == dup["unik_lat_lon_waktu"][0], "hasil dedup tidak sama dengan unik_lat_lon_waktu"

    # 1-3. semua agregasi hotspot harus menjumlah ke total baris
    hh = hotspot_harian(con)
    assert hh["n_hotspot"].sum() == total, "hotspot_harian tidak cocok"
    assert hotspot_bulanan(con)["n_hotspot"].sum() == total, "hotspot_bulanan tidak cocok"
    assert hotspot_per_grid(con, top_n=10**9)["n_hotspot"].sum() == total, "hotspot_per_grid tidak cocok"

    # 4. filter confidence + NULL harus menjumlah ke total
    tanpa_null = hotspot_harian(con, ["l", "n", "h"])["n_hotspot"].sum()
    dengan_null = hotspot_harian(con, ["l", "n", "h"], sertakan_null=True)["n_hotspot"].sum()
    n_null = con.sql(f"SELECT COUNT(*) FROM {HOTSPOT} WHERE confidence_class IS NULL").fetchall()[0][0]
    assert tanpa_null + n_null == total and dengan_null == total, "filter confidence tidak konsisten"

    # 5. join cuaca+CAMS: jumlah hari = jumlah jam / 24 (hanya valid untuk TZ=UTC)
    n_jam_join = con.sql(f"SELECT COUNT(*) FROM {WEATHER} w JOIN {CAMS} c USING (valid_at)").fetchall()[0][0]
    cc = cuaca_cams_harian(con)
    print("jam join:", n_jam_join, "| hari penuh:", cc.height)
    if TZ == "UTC":
        assert cc.height == n_jam_join // 24, "jumlah hari cuaca+CAMS tidak cocok"
    assert (cc["n_jam"] == 24).all(), "ada hari tidak penuh"

    # 6. dataset utama: satu baris per hari, tidak ada tanggal ganda
    ds = dataset_harian_kubu_raya(con)
    assert ds.height == cc.height and ds["tanggal"].is_unique().all(), "dataset harian tidak konsisten"

    # 7. nilai unik
    print(cek_nilai_unik(con, HOTSPOT, "confidence_class"))
    print(cek_nilai_unik(con, PM25_OBS, "is_demo"))
    print(cek_nilai_unik(con, PRAKIRAAN, "is_demo"))

    # 8. rentang waktu
    print(con.sql(f"SELECT MIN(acquired_at) AS awal, MAX(acquired_at) AS akhir FROM {HOTSPOT}").pl())
    print(con.sql(f"SELECT MIN(valid_at) AS awal, MAX(valid_at) AS akhir FROM {WEATHER}").pl())

    # 9. cek mata
    print(hh.head())
    print(pm25_per_stasiun(con))
    print(ds.head(10))
    print(ds.describe())

    print("semua cek lolos")