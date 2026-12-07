import duckdb
import polars as pl

from queries import (
    HOTSPOT,
    PM25_OBS,
    dataset_harian_kubu_raya,
    hotspot_bulanan,
)

pl.Config.set_tbl_rows(60)
pl.Config.set_tbl_cols(-1)

con = duckdb.connect()

# ------------------------------------------------------------ 1. simpan tabel harian
ds = dataset_harian_kubu_raya(con)
ds.write_parquet("data/harian_kubu_raya.parquet")
print("tersimpan: data/harian_kubu_raya.parquet,", ds.height, "baris")

# ------------------------------------------------------------ 2. cek confidence null per sensor
print("\n== confidence_class per source_sensor")
print(con.sql(f"""
    SELECT source_sensor, confidence_class, COUNT(*) AS n,
           MIN(confidence_pct) AS pct_min, MAX(confidence_pct) AS pct_maks
    FROM {HOTSPOT}
    GROUP BY 1, 2 ORDER BY 1, 2
""").pl())

# ------------------------------------------------------------ 3. cek PM2.5 observasi
print("\n== rentang tanggal PM2.5 observasi")
print(con.sql(f"""
    SELECT MIN(tanggal) AS awal, MAX(tanggal) AS akhir,
           COUNT(DISTINCT tanggal) AS n_hari
    FROM {PM25_OBS}
""").pl())

print("\n== Palangkaraya (stasiun dengan nilai paling ekstrem)")
print(con.sql(f"""
    SELECT tanggal, jam_sumber, pm25_ug_m3, kondisi_terkini
    FROM {PM25_OBS}
    WHERE stasiun = 'Palangkaraya'
    ORDER BY tanggal, jam_sumber
""").pl())

# ------------------------------------------------------------ 4. hotspot bulanan
print("\n== hotspot per bulan (se-Kalimantan)")
print(hotspot_bulanan(con))

# ------------------------------------------------------------ 5. korelasi Spearman
print("\n== Spearman: PM2.5 CAMS vs hotspot sekitar (hotspot didahulukan 'lag' hari)")
hasil = []
for lag in range(0, 6):
    d = (
        ds.sort("tanggal")
          .with_columns(pl.col("n_hotspot_sekitar").shift(lag).alias("h"))
          .drop_nulls("h")
    )
    r = d.select(pl.corr("pm25_cams", "h", method="spearman")).item()
    hasil.append({"lag_hari": lag, "spearman": round(r, 3)})
print(pl.DataFrame(hasil))

print("\n== Spearman: PM2.5 CAMS vs variabel lain (lag 0)")
hasil = []
for kol in ["n_hotspot_sekitar", "frp_sekitar", "hujan_mm", "rh", "angin_ms", "suhu"]:
    r = ds.select(pl.corr("pm25_cams", kol, method="spearman")).item()
    hasil.append({"variabel": kol, "spearman": round(r, 3)})
print(pl.DataFrame(hasil))

# ------------------------------------------------------------ 6. rata-rata per bulan
print("\n== rata-rata bulanan tabel harian")
bulanan = (
    ds.with_columns(pl.col("tanggal").dt.truncate("1mo").alias("bulan"))
      .group_by("bulan")
      .agg(
          pl.col("pm25_cams").mean().round(2).alias("pm25_rata"),
          pl.col("pm25_cams").max().round(2).alias("pm25_maks"),
          pl.col("n_hotspot_sekitar").sum().alias("hotspot_total"),
          pl.col("hujan_mm").sum().round(1).alias("hujan_total"),
      )
      .sort("bulan")
)
print(bulanan)