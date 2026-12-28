# PAVANA: Asap dan Titik Panas Kalimantan

Dashboard analitik kualitas udara Kubu Raya (Kalimantan Barat) dan titik panas se-Kalimantan.
**Tugas 2 Analisis Big Data.**

> **Pertanyaan utama:** seburuk apa udara di Kubu Raya, apa yang bergerak bersamanya, dan bisakah PM2.5 besok diperkirakan?

---

## Anggota Kelompok dan Peran

Identitas lengkap (nama, NIM, akun GitHub, peran) ada di [`identitas.md`](identitas.md).

| No | Nama | Peran | Wilayah Kerja Utama |
|:--:|------|-------|---------------------|
| 1 | Mohammad Ravlindo Saputra | **Data Backend** | `src/`, `tests/`, `scripts/`,`docs/`, `data/README.md`, dataset di HuggingFace |
| 2 | Mukhamad Sofyan | **Aplikasi Frontend** dan **Repo & Deploy Maintainer** | `notebooks/`, `app.py`, `.streamlit/config.toml`, `.github/`, `Dockerfile`, `requirements.txt`, `README.md`, pengaturan repo dan Streamlit Community Cloud |

---

## Tautan Produk Data

- **Live Dashboard (Streamlit Community Cloud):** https://pavana-kalimantan.streamlit.app
- **Dataset Olahan (HuggingFace Datasets):** https://huggingface.co/datasets/SoftMottionn/karhutla-kalimantan
- **Video Presentasi (3–4 Menit):** https://youtu.be/Zmfal3tTNDs?is=J3oerrNyQU-An-PW

---

## Data

| Data | Isi |
|---|---|
| Hotspot Kalimantan | 1.156.755 deteksi titik panas (MODIS dan VIIRS, NASA FIRMS) |
| CAMS dan cuaca Kubu Raya | Data per jam, diolah menjadi 1.018 hari (Januari 2024 s/d Oktober 2026) |
| Observasi PM2.5 | Stasiun pemantau di Kalimantan, periode pendek |
| Prakiraan cuaca | Prakiraan untuk wilayah Kalimantan |

Data disalin dari [myudak/pavana](https://huggingface.co/datasets/myudak/pavana) pada revisi yang dikunci, lalu diperiksa (0 baris hotspot tidak valid, 0 duplikat persis).

### Berkas di HuggingFace

| Berkas | Ukuran | Kolom utama |
|---|---|---|
| `hotspot_kalimantan.parquet` | 26,7 MB | `lat`, `lon`, `acquired_at`, `frp_mw`, `confidence_class`, `source_sensor` |
| `weather_kubu_raya.parquet` | 431 kB | `valid_at`, `temperature_c`, `rh_pct`, `precip_mm`, `wind_speed_ms` |
| `cams_kubu_raya.parquet` | 286 kB | `valid_at`, `pm25_ug_m3`, `pm10_ug_m3` |
| `harian_kubu_raya.parquet` | 21,6 kB | satu baris per hari: PM2.5, cuaca, hotspot, FRP |
| `pm25_observasi_kalimantan.parquet` | 11,5 kB | `stasiun`, `tanggal`, `jam_sumber`, `pm25_ug_m3` |
| `prakiraan_cuaca_kalimantan.parquet` | 25,1 kB | prakiraan cuaca |
| `prediksi_pm25.parquet` | 4,4 kB | `tanggal`, `pm25_asli`, `pm25_prediksi`, `pm25_persistence` |

---

## Arsitektur dan Pipeline Data

```mermaid
flowchart LR
    A[myudak/pavana] -->|download_data.py| B[Data mentah lokal]
    B -->|olah_data.py| C[Parquet olahan]
    C -->|unggah| D[HuggingFace Datasets]
    D -->|DuckDB hf://| E[queries.py]
    E --> F[Dashboard Streamlit]
    D --> G[Notebook model]
    G -->|prediksi_pm25.parquet| D
```

Rincian ada di [`docs/architecture.md`](docs/architecture.md).

**Teknologi:** DuckDB, Polars, Streamlit, Plotly, scikit-learn, pytest, Docker, GitHub Actions.

1. **Unduh** (`scripts/download_data.py`): mengambil berkas sumber pada revisi (commit hash) yang dikunci, sehingga hasilnya bisa diulang.
2. **Validasi**: waktu dan koordinat wajib ada, koordinat di dalam kotak Kalimantan (lintang -4,5 s/d 7,5; bujur 108 s/d 119,5), FRP tidak negatif.
3. **Deduplikasi**: baris yang sama persis dibuang.
4. **Agregasi harian**: cuaca dan CAMS digabung per jam, lalu diringkas per hari (UTC). Hanya hari dengan 24 jam lengkap yang dipakai.
5. **Hotspot sekitar**: titik dalam kotak ±1 derajat dari lokasi Kubu Raya dijumlahkan per hari.
6. **Publikasi**: hasil disimpan sebagai Parquet di HuggingFace Datasets.

### Query Engine (`src/queries.py`)

- Data dibaca langsung dari `hf://` dengan DuckDB.
- Agregasi dikerjakan di DuckDB, sehingga hanya hasilnya yang masuk ke memori aplikasi.
- Nilai dari filter dikirim sebagai parameter (`?`), tidak disisipkan ke teks SQL.
- Hasil kueri di dashboard disimpan dengan `st.cache_data`.

---

## Fitur Dashboard

- **Kualitas udara:** AQI terbaru, anjuran kesehatan, tren harian, dan titik panas 7 hari terakhir
- **Tren dan analisis:** tren, pola musiman, faktor pendorong, dan hasil prediksi
- **Peta hotspot:** filter bulan, sensor, dan kekuatan api (FRP)
- **Stasiun pemantau, cuaca, dan data:** penjelajahan serta unduh cuplikan CSV

---

## Model Prediksi PM2.5

| Hal | Keterangan |
|---|---|
| Target | PM2.5 satu hari ke depan (diprediksi sebagai perubahan dari hari ini) |
| Model | Random Forest |
| Pembagian data | Urut waktu: 808 hari latih, 203 hari uji |
| Pembanding | Persistence (besok = hari ini) |

**Fitur (17):** PM2.5 hari ini, lag 1, 2, dan 6 hari, rata-rata 3 dan 7 hari, suhu, kelembapan, hujan, angin, jumlah hotspot, FRP, akumulasi hotspot 3 dan 7 hari, akumulasi hujan 7 hari, serta dua penanda musim.

**Pemilihan model** dengan `TimeSeriesSplit` 5 lipatan pada data latih saja:

| Model | RMSE validasi | Simpangan |
|---|---|---|
| Random Forest (dipilih) | 5,31 | 1,45 |
| Gradient Boosting | 5,44 | 1,27 |
| Ridge | 8,61 | 6,34 |
| Persistence (pembanding) | 5,42 | - |

| Metrik (data uji) | Model | Persistence |
|---|---|---|
| RMSE (µg/m³) | 21,79 | 21,76 |
| MAE (µg/m³) | 11,78 | 12,00 |
| R² | 0,716 | 0,717 |

Secara keseluruhan model **setara** dengan persistence. Rancangan target diubah setelah percobaan pertama gagal pada data uji, sehingga angka uji cenderung sedikit optimistis. Rincian: [`notebooks/model_prediksi.ipynb`](notebooks/model_prediksi.ipynb).

**Kinerja menurut tingkat pencemaran** (MAE, µg/m³):

| Hari pada data uji | Jumlah | Model | Persistence |
|---|---|---|---|
| Di bawah 55 µg/m³ | 139 | 4,18 | 5,23 |
| 55 µg/m³ atau lebih | 64 | 28,28 | 26,71 |

Model mendeteksi 46 dari 64 hari tercemar dengan 4 alarm palsu.

**Fitur terpenting** (permutation importance): PM2.5 hari ini, kelembapan, suhu, lalu FRP dan jumlah hotspot sekitar.

**Percobaan yang gagal:** versi pertama memprediksi nilai PM2.5 secara langsung. Pada data uji RMSE-nya 38,22 dan tidak ada hari tercemar yang terdeteksi, karena PM2.5 data latih maksimal 56,6 sedangkan data uji mencapai 202,3.

---

## Prasyarat dan Menjalankan Dashboard Secara Lokal

Memakai **Python 3.12**. Internet diperlukan karena data dibaca dari HuggingFace.

### 1. Menjalankan Langsung dengan Python

```bash
pip install -r requirements.txt
streamlit run app.py
```

### 2. Menjalankan dengan Docker

```bash
docker build -t bigdata-dashboard .
docker run -p 8501:8501 bigdata-dashboard
```

Akses dashboard di `http://localhost:8501`.

### Membangun Ulang Data

```bash
python scripts/download_data.py
python scripts/olah_data.py
```

### Test Otomatis

```bash
pytest -v
```

| Test | Yang diperiksa |
|---|---|
| `test_hotspot_harian_menjumlah_per_tanggal` | jumlah dan total FRP per tanggal |
| `test_filter_confidence_dan_null` | filter confidence dengan dan tanpa nilai kosong |
| `test_parameter_tidak_dibaca_sebagai_sql` | input berbahaya tidak dijalankan sebagai SQL |
| `test_hotspot_per_grid_mengurutkan_dan_membatasi` | urutan grid dan batas jumlah |
| `test_moving_average` | rata-rata bergerak |
| `test_deteksi_outlier_iqr` | deteksi nilai ekstrem |

Test memakai data kecil buatan, sehingga berjalan tanpa internet. Pemeriksaan pada data asli: `python src/queries.py`.

---

## Deploy dan CI/CD

Langkah lengkap ada di [`docs/tutorial_deploy.md`](docs/tutorial_deploy.md). Alurnya:

```text
branch fitur ──PR──▶ GitHub Actions (lint + test) ──lolos + review──▶ merge ke main ──▶ Streamlit Community Cloud deploy otomatis
                                                                                          │
                                         dataset olahan (Parquet) di HuggingFace Datasets ┘  dibaca lewat hf://
```

Streamlit Community Cloud membangun environment dari `requirements.txt` dan tidak memakai Docker. `Dockerfile` dipakai untuk menjalankan dashboard secara lokal.

---

## Struktur Folder Repositori

```text
.
├── .github/          # CI dan penjaga aplikasi tetap aktif
├── data/             # Petunjuk pengunduhan dataset
├── docs/             # Arsitektur dan panduan deploy
├── notebooks/        # Pelatihan dan evaluasi model
├── scripts/          # Unduh dan olah data
├── src/
│   └── queries.py    # Kueri DuckDB dan transformasi Polars
├── tests/            # Test otomatis (pytest)
├── app.py            # Dashboard Streamlit
├── Dockerfile        # Container untuk menjalankan lokal
├── identitas.md      # Identitas dan peran anggota
├── requirements.txt  # Daftar pustaka Python
└── README.md         # Laporan utama proyek
```

---

## Insight Utama

```mermaid
xychart-beta
    title "Rata-rata PM2.5 per periode (µg/m³)"
    x-axis ["Periode sebelumnya", "25 Mar-13 Okt 2026"]
    y-axis "PM2.5" 0 --> 50
    bar [13.9, 41.2]
```

```mermaid
xychart-beta
    title "MAE pada data uji (µg/m³), makin kecil makin baik"
    x-axis ["Model <55", "Persistence <55", "Model >=55", "Persistence >=55"]
    y-axis "MAE" 0 --> 30
    bar [4.18, 5.23, 28.28, 26.71]
```

1. **Rata-rata jauh di bawah puncak.** Rata-rata PM2.5 selama 1.018 hari adalah 19,3 µg/m³, sedangkan puncak harian mencapai 202,3 µg/m³ (halaman Tren dan analisis).
2. **Periode 2026 jauh lebih tercemar.** Rata-rata PM2.5 pada 25 Maret–13 Oktober 2026 sekitar 41,2 µg/m³, dibanding 13,9 µg/m³ pada periode sebelumnya. Sebanyak 64 dari 203 hari mencapai 55 µg/m³ atau lebih (tab Prediksi).
3. **Model membantu pada hari yang tidak tercemar berat.** Pada 139 hari uji di bawah 55 µg/m³, MAE model 4,18 µg/m³, lebih kecil daripada persistence (5,23).
4. **Secara keseluruhan, "besok sama dengan hari ini" sulit dikalahkan.** RMSE model 21,79 µg/m³ berbanding 21,76, dan MAE 11,78 berbanding 12,00 (tab Prediksi).
5. **Model belum andal saat udara buruk.** Model mengenali 46 dari 64 hari tercemar, tetapi MAE pada hari itu 28,28, lebih besar daripada persistence (26,71). Lonjakan sebesar itu tidak ada di data latih.

---

## Keterbatasan

- PM2.5 berasal dari model CAMS, bukan sensor di lokasi.
- Titik panas adalah anomali panas dari satelit, bukan luas terbakar, dan satu kebakaran bisa tercatat lebih dari sekali.
- Analisis mencakup satu lokasi udara dan kurang dari tiga tahun data.
- Hari dipotong menurut UTC, bukan WIB, sehingga satu "hari" dimulai pukul 07.00 waktu Kubu Raya.
- AQI dihitung dari rata-rata harian dengan skala US, bukan indeks resmi ISPU.
- Korelasi menunjukkan hubungan, bukan sebab-akibat.

---

## Etika Data dan UU PDP

Dataset berisi titik panas satelit, PM2.5, dan cuaca. Tidak ada kolom yang mengidentifikasi orang (nama, NIK, kontak, atau lokasi individu), sehingga menurut penilaian tim tidak memuat data pribadi sebagaimana dimaksud UU No. 27 Tahun 2022.

| Risiko | Penanganan |
|---|---|
| Koordinat titik panas dipakai untuk menuduh pemilik lahan | Tidak digabung dengan data kepemilikan. Titik panas bukan bukti pembakaran. |
| PM2.5 dianggap hasil sensor lokal | Sumber model CAMS dicantumkan di dashboard. |
| Prediksi terlalu dipercaya untuk keputusan kesehatan | Keterbatasan ditampilkan. Keputusan penting mengacu pada informasi resmi. |

---

## Pernyataan Penggunaan AI (AI Disclosure Statement)

- **Apakah menggunakan AI?** Ya
- **Alat yang digunakan:** Claude
- **Komponen yang dibantu AI:** `queries.py`, `app.py`, dan Dockerfile.
- **Komitmen Tim:** Seluruh anggota tim memahami sepenuhnya kode yang diserahkan dan bertanggung jawab penuh atas integritas serta fungsionalitas aplikasi saat evaluasi/presentasi.