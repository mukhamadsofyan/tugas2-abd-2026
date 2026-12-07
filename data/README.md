# Panduan Dataset — Tugas 2 (Data Product)

Folder ini digunakan untuk menempatkan dataset yang dipakai dalam pengembangan dashboard analitik.

> **PENTING:** Jangan pernah melakukan `git commit` atau `git push` file dataset besar (>100MB) langsung ke repository GitHub! File data besar harus diabaikan melalui `.gitignore`.

---

## Informasi Dataset Kelompok

- **Nama Dataset:** Pavana, Titik Panas & Kualitas Udara Kalimantan (2024-2026)
- **Sumber Data:** https://huggingface.co/datasets/myudak/pavana (data asalnya dari NASA FIRMS, Open-Meteo/CAMS/ERA5, dan BMKG)
- **Ukuran File Mentah:** sekitar 201 MB (5 file Parquet, sudah terkompresi)
- **Jumlah Baris:** 1.230.444 baris. Tabel utamanya, `hotspots`, berisi 1.156.755 baris (>1 Juta Baris)
- **Format File:** Parquet

Data mencakup 1 Januari 2024 sampai 14 Oktober 2026, semua dalam UTC. Titik panas (`hotspots`) mencakup seluruh Kalimantan, sedangkan data CAMS dan cuaca ERA5 hanya untuk satu titik grid di Kubu Raya.

Tabel yang dipakai:

| Tabel | File di repo HuggingFace | Baris | Dipakai untuk |
|-------|--------------------------|------:|---------------|
| `hotspots` | `processed/hotspot_kalimantan.parquet` | 1.156.755 | tren, peta, distribusi FRP |
| `cams` | `raw/open_meteo/cams_kubu_raya_sungai_raya_2024-01-01_2026-10-14.parquet` | 24.432 | PM2.5 dan PM10 model CAMS (per jam) |
| `weather` | `raw/open_meteo/weather_kubu_raya_sungai_raya_2024-01-01_2026-10-14.parquet` | 24.432 | suhu, kelembapan, hujan, angin (per jam) |
| `bmkg_pm25` | `pm25/pm25_observasi_kalimantan.parquet` | 189 | PM2.5 observasi 9 stasiun BMKG |
| `bmkg_weather` | `prakiraan/prakiraan_cuaca_kalimantan.parquet` | 204 | prakiraan cuaca BMKG 2 hari |

Hal yang perlu diperhatikan saat memakai data ini:

- Titik panas adalah deteksi satelit, belum tentu kebakaran yang sebenarnya.
- PM2.5 dari `cams` adalah hasil model, bukan pengukuran langsung.
- Di `hotspots`, baris `SP` dan `NRT` bisa berisi deteksi yang sama, jadi dedup dulu lewat kolom `processing` (prioritaskan `SP`).
- `confidence_pct` (MODIS) dan `confidence_class` (VIIRS) skalanya beda, jadi jangan digabung.
- Nilai kosong dibiarkan `null`, tidak diisi 0.

---

## Instruksi Pengunduhan & Penyiapan Data

Data diunduh dari HuggingFace pakai library `huggingface_hub` (sudah ada di `requirements.txt`).

```bash
pip install -r requirements.txt
```

Lalu jalankan skrip berikut dari root repo (simpan sebagai file lokal, misalnya `download_data.py`, atau tempel ke terminal Python). File yang sudah ada tidak diunduh ulang.

```python
from pathlib import Path
import shutil
from huggingface_hub import hf_hub_download

REPO_ID = "myudak/pavana"
REVISION = "561c950e53753fe09e323ba5625ae3a4e3520496"  # commit hash dataset, supaya datanya tidak berubah
DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

FILES = {
    "processed/hotspot_kalimantan.parquet": "hotspot_kalimantan.parquet",
    "raw/open_meteo/cams_kubu_raya_sungai_raya_2024-01-01_2026-10-14.parquet": "cams_kubu_raya.parquet",
    "raw/open_meteo/weather_kubu_raya_sungai_raya_2024-01-01_2026-10-14.parquet": "weather_kubu_raya.parquet",
    "pm25/pm25_observasi_kalimantan.parquet": "pm25_observasi_kalimantan.parquet",
    "prakiraan/prakiraan_cuaca_kalimantan.parquet": "prakiraan_cuaca_kalimantan.parquet",
}

for remote, local in FILES.items():
    target = DATA_DIR / local
    if target.exists():
        print("skip", local)
        continue
    path = hf_hub_download(
        repo_id=REPO_ID,
        repo_type="dataset",
        filename=remote,
        revision=REVISION,
    )
    shutil.copy(path, target)
    print("selesai", local)
```

Untuk mengecek hasil unduhan, jumlah baris `hotspots` harus 1156755:

```bash
python -c "import duckdb; print(duckdb.sql(\"SELECT COUNT(*) FROM read_parquet('data/hotspot_kalimantan.parquet')\"))"
```

Pastikan file data tidak ikut ter-commit. Isi `.gitignore`:

```gitignore
data/*.parquet
data/*.csv
data/*.json
!data/README.md
```

---

## Skema Struktur Kolom Data

Tabel `hotspots` (tabel utama):

| Nama Kolom | Tipe Data | Deskripsi Makna Bisnis |
|------------|:---------:|------------------------|
| `lat` | Float64 | Lintang lokasi titik panas |
| `lon` | Float64 | Bujur lokasi titik panas |
| `acquired_at` | Datetime | Waktu satelit merekam deteksi (UTC) |
| `acq_date` | Date | Tanggal rekam deteksi |
| `instrument` | Utf8 | Instrumen sensor (MODIS atau VIIRS) |
| `satellite` | Utf8 | Satelit pembawa sensor |
| `frp_mw` | Float64 | Fire Radiative Power (MW), gambaran intensitas panas |
| `daynight` | Utf8 | Deteksi siang (D) atau malam (N) |
| `confidence_pct` | Float64 | Tingkat keyakinan deteksi dalam persen (MODIS) |
| `confidence_class` | Utf8 | Kelas keyakinan l / n / h (VIIRS) |
| `processing` | Utf8 | Jenis pemrosesan: SP atau NRT |
| `source_sensor` | Utf8 | Label sumber sensor |

Tabel `cams`:

| Nama Kolom | Tipe Data | Deskripsi Makna Bisnis |
|------------|:---------:|------------------------|
| `valid_at` | Datetime | Waktu berlaku data per jam (UTC) |
| `pm25_ug_m3` | Float64 | PM2.5 model CAMS (µg/m³) |
| `pm10_ug_m3` | Float64 | PM10 model CAMS (µg/m³) |

Tabel `weather`:

| Nama Kolom | Tipe Data | Deskripsi Makna Bisnis |
|------------|:---------:|------------------------|
| `valid_at` | Datetime | Waktu berlaku data per jam (UTC) |
| `temperature_c` | Float64 | Suhu udara (°C) |
| `rh_pct` | Float64 | Kelembapan relatif (%) |
| `precip_mm` | Float64 | Curah hujan (mm) |
| `wind_speed_ms` | Float64 | Kecepatan angin (m/s) |
| `wind_dir_from_deg` | Float64 | Arah asal angin (derajat) |
| `boundary_layer_height_m` | Float64 | Tinggi lapisan batas atmosfer (m), ada 4.368 jam yang kosong |

Tabel `bmkg_pm25`:

| Nama Kolom | Tipe Data | Deskripsi Makna Bisnis |
|------------|:---------:|------------------------|
| `stasiun` | Utf8 | Nama stasiun pengamatan |
| `lat` | Float64 | Lintang stasiun |
| `lon` | Float64 | Bujur stasiun |
| `valid_at_utc` | Datetime | Waktu pengamatan (UTC) |
| `pm25_ug_m3` | Float64 | PM2.5 hasil observasi (µg/m³) |
| `kondisi_terkini` | Utf8 | Kategori kualitas udara saat itu |

Tabel `bmkg_weather`:

| Nama Kolom | Tipe Data | Deskripsi Makna Bisnis |
|------------|:---------:|------------------------|
| `kotkab` | Utf8 | Kota/kabupaten |
| `desa` | Utf8 | Desa/kelurahan (adm4) |
| `valid_at_utc` | Datetime | Waktu berlaku prakiraan (UTC) |
| `suhu_c` | Float64 | Prakiraan suhu (°C) |
| `hujan_mm` | Float64 | Prakiraan curah hujan (mm) |
| `angin_ms` | Float64 | Kecepatan angin (m/s) |
| `cuaca` | Utf8 | Kondisi cuaca |
