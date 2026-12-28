import base64
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src import queries as q

st.set_page_config(page_title="PAVANA | Kualitas Udara Kubu Raya", layout="wide",
                   initial_sidebar_state="expanded")

# --------------------------------------------------------------------------
# Tema terang / gelap
# --------------------------------------------------------------------------
TEMA = {
    True: dict(  # gelap
        base="dark", bg="#0e1b1e", top="#24393a", side="#0a1517", card="#15272a", line="#27403f",
        ink="#eef3ee", soft="#93aaa6", brand="#f2a65a", grid="#223a3b", muted="#3f5a59",
        raw="#5f7c79", strong="#eef3ee", avg="#ffd29c"),
    False: dict(  # terang
        base="light", bg="#f3f7f5", top="#d3e6e2", side="#e7efec", card="#ffffff", line="#cbdcd7",
        ink="#122a2c", soft="#4f6b69", brand="#a9540f", grid="#dde9e5", muted="#b4c9c4",
        raw="#98ada9", strong="#1d4547", avg="#a9540f"),
}
st.session_state.setdefault("gelap", True)
st.session_state.setdefault("buka", False)
if "menu" in st.session_state:  # jaga halaman aktif saat script diulang
    st.session_state["menu"] = st.session_state["menu"]
P = TEMA[st.session_state["gelap"]]

# Komponen bawaan (tabel, dropdown, kalender) mengikuti konfigurasi tema Streamlit
OPSI = {"theme.base": P["base"], "theme.primaryColor": P["brand"], "theme.backgroundColor": P["bg"],
        "theme.secondaryBackgroundColor": P["card"], "theme.textColor": P["ink"]}
if any(st.get_option(k) != v for k, v in OPSI.items()):
    for k, v in OPSI.items():
        st._config.set_option(k, v)
    st.rerun()

INK, SOFT, LINE, BRAND, GRID = P["ink"], P["soft"], P["line"], P["brand"], P["grid"]

REPO_HF = "SoftMottionn/karhutla-kalimantan"
FILES = {
    "Harian Kubu Raya": "harian",
    "CAMS Kubu Raya": "cams",
    "Cuaca Kubu Raya": "cuaca",
    "Hotspot Kalimantan": "hotspot",
    "Observasi PM2.5 stasiun": "pm25",
    "Prakiraan cuaca Kalimantan": "prakiraan",
}

# (batas atas AQI, nama, warna latar, warna teks, anjuran)
KAT = [
    (50, "Baik", "#a8e05f", "#16191f", "Udara bersih. Aman untuk semua aktivitas di luar ruangan."),
    (100, "Sedang", "#fdd64b", "#16191f", "Kelompok yang sangat sensitif sebaiknya mengurangi aktivitas berat di luar."),
    (150, "Tidak sehat bagi kelompok sensitif", "#ff9b57", "#16191f", "Anak, lansia, dan penderita gangguan napas perlu membatasi waktu di luar ruangan."),
    (200, "Tidak sehat", "#fe6a69", "#16191f", "Gunakan masker N95 di luar ruangan, tutup jendela, dan kurangi olahraga di luar."),
    (300, "Sangat tidak sehat", "#a97abc", "#ffffff", "Tetap di dalam ruangan, gunakan pembersih udara, dan hindari aktivitas di luar."),
    (999, "Berbahaya", "#a06a7b", "#ffffff", "Darurat kesehatan. Semua orang sebaiknya tidak keluar rumah dan memakai N95 bila terpaksa."),
]
BP = [(0, 9.0, 0, 50), (9.1, 35.4, 51, 100), (35.5, 55.4, 101, 150), (55.5, 125.4, 151, 200),
      (125.5, 225.4, 201, 300), (225.5, 500.4, 301, 500)]
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

MENU = ["Kualitas udara", "Tren dan analisis", "Peta hotspot", "Stasiun pemantau", "Cuaca",
        "Data CAMS", "Semua data", "Tentang"]

# Ikon Material per menu, urutannya sama dengan MENU
IKON = ["air", "monitoring", "map", "sensors", "partly_cloudy_day", "layers", "database", "info"]


VARS = ":root {" + "".join(f"--{k}:{v};" for k, v in P.items() if k != "base") + "}"

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,650&family=Manrope:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, label, button, input {font-family:'Manrope',sans-serif !important;}
#MainMenu, footer {visibility:hidden;}
header[data-testid="stHeader"] {background:transparent;}
.stApp {background:linear-gradient(180deg,var(--top) 0,var(--bg) 420px); color:var(--ink);}
.block-container {padding:2.6rem 2.4rem 4rem; max-width:1440px;}

section[data-testid="stSidebar"] {background:var(--side); border-right:1px solid var(--line);}
section[data-testid="stSidebar"] > div {padding-top:.6rem;}
.logo {display:flex; align-items:center; gap:.65rem; margin:.4rem 0 1.2rem .3rem;}
.logo .mk {width:34px; height:34px; border-radius:50% 50% 50% 8px; background:#f2a65a; display:grid; place-items:center;}
.logo .mk svg {width:19px; height:19px; stroke:#0a1517; fill:none; stroke-width:2.2; stroke-linecap:round;}
.logo .t {font-weight:650; font-size:1.2rem; line-height:1; color:var(--ink);}
.logo .s {font-size:.7rem; color:var(--soft); margin-top:.2rem; line-height:1.25;}
.logo .t, .ttl, .sec, .hero .nm, .hero .aqi .n, .tile .v, .card h4 {font-family:'Fraunces',Georgia,serif !important;}
.sidecard {margin-top:2rem; border-top:1px solid var(--line); padding:1rem 0;}
.sidecard .a, .sidecard .c {font-size:.74rem; color:var(--soft); line-height:1.5;}
.sidecard .b {font-size:1.02rem; font-weight:700; margin:.15rem 0 .6rem; color:var(--ink);}
.dot {display:inline-block; width:8px; height:8px; border-radius:50%; background:#6fae2f; margin-right:.4rem;}

.top {display:flex; justify-content:space-between; align-items:flex-end; gap:1rem; margin-bottom:1.3rem; flex-wrap:wrap;}
.ttl {font-size:clamp(2rem,4vw,3.1rem); font-weight:500; line-height:1.15; color:var(--ink);}
.sub {font-size:.92rem; color:var(--soft); margin-top:.35rem; max-width:760px; line-height:1.55;}
.chip {border:1px solid var(--line); color:var(--soft); border-radius:99px; padding:.5rem .9rem; font-size:.8rem; white-space:nowrap;}
.card, .guide, div[data-testid="stPlotlyChart"] {background:var(--card); border:1px solid var(--line);}
.card {border-radius:20px; padding:1.2rem 1.3rem; color:var(--ink);}
.card h4 {margin:0 0 .7rem; font-size:1rem; color:var(--ink);}
.body {line-height:1.75; font-size:.93rem; color:var(--ink);}

.hero {border-radius:28px 28px 28px 6px; padding:2.2rem; position:relative; overflow:hidden;}
.hero .row {display:flex; align-items:center; gap:1.3rem;}
.hero .aqi {border-right:1px solid currentColor; padding-right:1.8rem; text-align:center;}
.hero .aqi .n {font-size:5.6rem; font-weight:500; line-height:1;}
.hero .aqi .u {font-size:.72rem; margin-top:.2rem;}
.hero .nm {font-size:2.1rem; line-height:1.15;}
.hero .adv {margin-top:.4rem; font-size:.92rem; line-height:1.5; max-width:520px;}
.hero svg.mask {position:absolute; right:1.4rem; top:50%; transform:translateY(-50%); width:92px; height:92px;
  fill:none; stroke:currentColor; stroke-width:2; stroke-linecap:round; stroke-linejoin:round; opacity:.5;}
.hero .pl {display:flex; flex-wrap:wrap; gap:2rem; border-top:1px solid currentColor; margin-top:1.2rem; padding-top:.85rem; font-size:.92rem;}

div[data-testid="stMetric"] {border-top:2px solid var(--line); padding:.8rem .1rem;}
div[data-testid="stMetricValue"] {font-family:'Fraunces',Georgia,serif; font-size:1.6rem;}
.legend {display:flex; flex-wrap:wrap; gap:.4rem 1rem; margin:.7rem 0 0 .2rem; font-size:.76rem; color:var(--soft);}
.legend i {display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:.4rem;}
.note {font-size:.8rem; color:var(--soft); line-height:1.55; max-width:900px; margin:.5rem 0 0 .2rem;}
.sec {font-weight:500; font-size:1.35rem; margin:2.4rem 0 .9rem; color:var(--ink);}
.row2 {display:flex; justify-content:space-between; padding:.55rem 0; font-size:.88rem; border-bottom:1px solid var(--line);}
.row2:last-child {border-bottom:0;}
.row2 span i {display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:.6rem;}
.guide {border-radius:14px; padding:.65rem .9rem; margin-bottom:.55rem; border-left-width:6px; color:var(--ink);}
.guide b {font-size:.86rem;}
.guide span {display:block; font-size:.76rem; color:var(--soft); line-height:1.45; margin-top:.15rem;}
div[data-testid="stPlotlyChart"] {border-radius:20px; overflow:hidden;}
div[data-testid="stDataFrame"], div[data-testid="stExpander"] {border:1px solid var(--line); border-radius:14px; overflow:hidden;}
button[data-baseweb="tab"] {font-weight:600;}
@media (max-width:700px) {.block-container {padding:3rem 1rem;} .hero .row {flex-wrap:wrap;} .hero svg.mask {display:none;}}
"""
CSS += """
.tim {display:grid; grid-template-columns:1fr 1fr; gap:1rem;}
.tim .card {text-align:center;}
.tim img, .tim .av {width:100%; aspect-ratio:16/10; border-radius:14px; object-fit:cover; margin:0 0 .8rem;
  display:grid; place-items:center; font-size:3rem; color:var(--brand); border:1px solid var(--line);}
.tim .nama {font-family:'Fraunces',Georgia,serif; font-weight:650; font-size:1.1rem; text-align:center;}
.tim .nim {font-size:.85rem; color:var(--soft);}
@media (max-width:700px) {.tim {grid-template-columns:1fr;}}
@supports (animation-timeline: view()) {
  @media (prefers-reduced-motion: no-preference) {
    @keyframes muncul {from {opacity:0; transform:translateY(28px);} to {opacity:1; transform:none;}}
    .hero, .card, .sec, .guide, div[data-testid="stPlotlyChart"], div[data-testid="stMetric"] {
      animation:muncul linear both; animation-timeline:view(); animation-range:entry 0% entry 70%;}
  }
}
"""
st.markdown(f"<style>{VARS}{CSS}</style>", unsafe_allow_html=True)

MASK = ('<svg class="mask" viewBox="0 0 64 64"><path d="M12 22c8-4 32-4 40 0v12c0 10-9 18-20 18S12 44 12 34z"/>'
        '<path d="M12 28H5M52 28h7M20 34h24M22 40h20"/></svg>')


# --------------------------------------------------------------------------
# Utilitas
# --------------------------------------------------------------------------
def html(s):
    st.markdown("".join(x.strip() for x in s.splitlines()), unsafe_allow_html=True)


def head(t, s="", chip=""):
    c = f'<div class="chip">{chip}</div>' if chip else ""
    html(f'<div class="top"><div><div class="ttl">{t}</div><div class="sub">{s}</div></div>{c}</div>')


def note(t):
    html(f'<div class="note">{t}</div>')


def footer():
    html('''<div style="margin-top:3rem; padding-top:1rem; border-top:1px solid var(--line); text-align:center;
        font-size:.8rem; color:var(--soft)">Dibuat oleh <b style="color:var(--ink)">Ravlindo &amp; Sofyan</b></div>''')


def pick(cols, *keys):
    for k in keys:
        for c in cols:
            if k in c.lower():
                return c
    return None


def to_dt(s):
    if pd.api.types.is_datetime64_any_dtype(s):
        return s
    out = pd.to_datetime(s, format="%d-%m-%Y", errors="coerce")
    if out.isna().mean() > 0.5:
        out = pd.to_datetime(s, errors="coerce")
    return out


def fmt(n, d=0):
    return f"{n:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def aqi_us(c):
    if pd.isna(c):
        return np.nan
    c = np.floor(c * 10) / 10
    for lo, hi, a, b in BP:
        if c <= hi:
            return round((b - a) / (hi - lo) * (c - lo) + a)
    return 500


def kat(a):
    for row in KAT:
        if a <= row[0]:
            return row
    return KAT[-1]


def show(fig):
    cfg = {"displayModeBar": False}
    try:
        st.plotly_chart(fig, width="stretch", theme=None, config=cfg)
    except TypeError:
        st.plotly_chart(fig, use_container_width=True, theme=None, config=cfg)


def table(df, **kw):
    try:
        st.dataframe(df, width="stretch", hide_index=True, **kw)
    except TypeError:
        st.dataframe(df, use_container_width=True, hide_index=True, **kw)


def style(fig, h=380, legend=True, unified=True):
    fig.update_layout(
        template="plotly_dark" if P["base"] == "dark" else "plotly_white",
        height=h, margin=dict(l=50, r=36, t=60, b=40),
        font=dict(family="Manrope", size=12, color=SOFT),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=legend,
        hovermode="x unified" if unified else "closest",
        hoverlabel=dict(bgcolor=P["card"], font_color=INK, bordercolor=LINE),
        legend=dict(orientation="h", y=1.14, x=0, bgcolor="rgba(0,0,0,0)"))
    fig.update_xaxes(showgrid=False, linecolor=LINE, zeroline=False, automargin=True)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, automargin=True)
    return fig


def judul(t):
    return dict(text=t, font=dict(size=15, color=INK), x=0.02, xanchor="left")


def legend():
    items = "".join(f'<span><i style="background:{k[2]}"></i>{k[1]}</span>' for k in KAT)
    html(f'<div class="legend">{items}</div>')


def metric(wadah, label, value, unit=""):
    wadah.metric(label, f"{value} {unit}".strip())


def insight(teks):
    st.info(teks, icon="💡")


def korelasi(a, b):
    """Spearman = Pearson atas peringkat (tidak butuh scipy)."""
    d = pd.DataFrame({"a": a, "b": b}).dropna()
    return d["a"].rank().corr(d["b"].rank())


# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------
@st.cache_data(show_spinner="Memuat data harian")
def load_harian():
    df = q.baca_tabel(q.koneksi(), "harian").to_pandas()
    k = {"tgl": "tanggal", "pm": "pm25_cams", "hot": "n_hotspot_sekitar", "frp": "frp_sekitar",
         "hujan": "hujan_mm", "rh": "rh", "angin": "angin_ms", "suhu": "suhu"}
    df[k["tgl"]] = to_dt(df[k["tgl"]])
    df = df.dropna(subset=[k["tgl"]]).sort_values(k["tgl"]).reset_index(drop=True)
    df["aqi"] = df[k["pm"]].apply(aqi_us)
    return df, k


@st.cache_data(show_spinner="Memuat data")
def load_any(nama):
    return q.baca_tabel(q.koneksi(), nama).to_pandas()


@st.cache_data(show_spinner="Menghitung hotspot per bulan")
def hotspot_bulanan():
    out = q.hotspot_bulanan_sensor(q.koneksi()).to_pandas()
    out["bulan"] = pd.to_datetime(out["bulan"])
    return out


@st.cache_data(show_spinner="Mengambil titik hotspot")
def hotspot_titik(awal, akhir, sensors, frp_min, batas):
    pts, total = q.hotspot_titik(q.koneksi(), awal, akhir, sensors, frp_min, batas)
    return pts.to_pandas(), total


@st.cache_data(show_spinner="Memeriksa berkas")
def info_berkas():
    con = q.koneksi()
    return [(n, q.jumlah_baris(con, t), q.skema(con, t).height) for n, t in FILES.items()]


@st.cache_data
def skema_dan_cuplikan(nama, n):
    con = q.koneksi()
    return q.skema(con, nama).to_pandas(), q.baca_tabel(con, nama, n).to_pandas()


def tab_prediksi():
    """Hasil model pada data uji. Pelatihan dilakukan offline di notebooks/model_prediksi.ipynb."""
    try:
        p = load_any("prediksi")
    except Exception:
        st.info("Hasil prediksi belum tersedia di Hugging Face (prediksi_pm25.parquet).")
        return
    p["tanggal"] = to_dt(p["tanggal"])
    p = p.sort_values("tanggal")
    asli = p["pm25_asli"]
    galat, naif = p["pm25_prediksi"] - asli, p["pm25_persistence"] - asli
    rmse_m, rmse_n = np.sqrt((galat ** 2).mean()), np.sqrt((naif ** 2).mean())
    mae_m, mae_n = galat.abs().mean(), naif.abs().mean()

    st.caption(f"Prediksi PM2.5 satu hari ke depan, data uji {p['tanggal'].min():%d-%m-%Y} s/d "
               f"{p['tanggal'].max():%d-%m-%Y}. Tab ini tidak mengikuti filter rentang tanggal.")
    k = st.columns(4)
    metric(k[0], "RMSE model", fmt(rmse_m, 2), "µg/m³")
    metric(k[1], "RMSE persistence", fmt(rmse_n, 2), "µg/m³")
    metric(k[2], "MAE model", fmt(mae_m, 2), "µg/m³")
    metric(k[3], "MAE persistence", fmt(mae_n, 2), "µg/m³")

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=p["tanggal"], y=asli, name="Asli (CAMS)", line=dict(color=P["strong"], width=2.2)))
    fig.add_trace(go.Scatter(x=p["tanggal"], y=p["pm25_prediksi"], name="Prediksi model", line=dict(color="#ff9b57", width=1.8)))
    fig.add_trace(go.Scatter(x=p["tanggal"], y=p["pm25_persistence"], name="Persistence", visible="legendonly",
                             line=dict(color=P["raw"], width=1, dash="dot")))
    fig.update_layout(title=judul("PM2.5 asli dan prediksi"), xaxis=dict(title="Tanggal"), yaxis=dict(title="µg/m³"))
    show(style(fig, 420))
    note("Model Random Forest memprediksi perubahan PM2.5 dari hari ini ke besok. "
         "Persistence berarti menebak besok sama dengan hari ini.")

    tinggi = asli >= 55
    teks = (f"Selisih MAE model terhadap persistence {fmt(mae_m - mae_n, 2)} µg/m³ (negatif berarti model lebih baik). "
            f"RMSE {fmt(rmse_m, 2)} berbanding {fmt(rmse_n, 2)}.")
    if tinggi.any() and (~tinggi).any():
        teks += (f" Pada hari di bawah 55 µg/m³, MAE model {fmt(galat[~tinggi].abs().mean(), 2)} "
                 f"(persistence {fmt(naif[~tinggi].abs().mean(), 2)}). Pada hari tercemar, "
                 f"{fmt(galat[tinggi].abs().mean(), 2)} (persistence {fmt(naif[tinggi].abs().mean(), 2)}).")
    insight(teks)
    if tinggi.any():
        kena = int((p.loc[tinggi, "pm25_prediksi"] >= 55).sum())
        insight(f"Model mengenali {kena} dari {int(tinggi.sum())} hari tercemar (≥ 55 µg/m³). "
                "Lonjakan asap besar tidak ada di data latih, sehingga hasil pada hari ekstrem perlu dibaca hati-hati.")


def peta(pts, mode="Kepadatan", h=520):
    baru = hasattr(px, "density_map")
    gelap = P["base"] == "dark"
    gaya = "carto-darkmatter" if gelap else "carto-positron"
    pusat = dict(lat=-0.5, lon=112.5)
    if mode == "Kepadatan":
        kw = dict(lat="lat", lon="lon", radius=8, zoom=4.6, center=pusat,
                  color_continuous_scale=[[0, "rgba(255,200,0,0)"], [0.25, "#ffb454"], [0.6, "#ff5a2c"],
                                          [0.85, "#e5174a"], [1, "#ffffff" if gelap else "#6b0022"]])
        if pts["frp"].notna().any():
            kw["z"] = "frp"
        mp = (px.density_map(pts, map_style=gaya, **kw) if baru
              else px.density_mapbox(pts, mapbox_style=gaya, **kw))
        mp.update_layout(coloraxis_showscale=False)
    else:
        kw = dict(lat="lat", lon="lon", zoom=4.6, center=pusat, opacity=0.75,
                  color_discrete_sequence=["#ff6b57" if gelap else "#d63a24"])
        mp = (px.scatter_map(pts, map_style=gaya, **kw) if baru
              else px.scatter_mapbox(pts, mapbox_style=gaya, **kw))
    mk = dict(lat=[-0.2], lon=[109.4], mode="markers+text", text=["Kubu Raya"], textposition="top right",
              textfont=dict(color=INK, size=12),
              marker=dict(size=12, color="#6b72d6"), showlegend=False, hoverinfo="skip")
    mp.add_trace(go.Scattermap(**mk) if baru else go.Scattermapbox(**mk))
    mp.update_layout(height=h, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)")
    return mp


try:
    df, K = load_harian()
except Exception as err:
    st.error(f"Data tidak bisa dibaca dari Hugging Face ({REPO_HF}). Coba muat ulang halaman.")
    st.exception(err)
    st.stop()
T, PM = K["tgl"], K["pm"]
last = df.iloc[-1]


# --------------------------------------------------------------------------
# Menu samping
# --------------------------------------------------------------------------
def ganti_tema():
    st.session_state["gelap"] = not st.session_state["gelap"]


def buka_tutup():
    st.session_state["buka"] = not st.session_state["buka"]


# Sidebar ringkas (rel ikon) atau lebar, mengikuti st.session_state["buka"]
def pilih_menu(nama):
    st.session_state["menu"] = nama


# Halaman aktif disimpan di alamat (?halaman=...) supaya tetap sama setelah refresh
if "menu" not in st.session_state:
    dari_url = st.query_params.get("halaman")
    st.session_state["menu"] = dari_url if dari_url in MENU else MENU[0]
page = st.session_state["menu"]
st.query_params["halaman"] = page
buka, gelap = st.session_state["buka"], st.session_state["gelap"]
aktif = f".st-key-rail_menu{MENU.index(page)}"

SB = 'section[data-testid="stSidebar"]'
LEBAR = "272px" if buka else "96px"
RAIL = f"""
{SB}:not([data-collapsed="true"]):not([aria-expanded="false"]) {{width:{LEBAR} !important; min-width:{LEBAR} !important; max-width:{LEBAR} !important;}}
{SB} {{background:transparent; border:0;}}
{SB} [data-testid="stSidebarContent"] {{background:var(--side); border:1px solid var(--line); border-radius:20px;
  margin:12px 0 12px 12px; height:calc(100% - 24px); overflow-x:hidden; scrollbar-width:none;}}
{SB} [data-testid="stSidebarHeader"], {SB} [data-testid="stSidebarResizeHandle"] {{display:none;}}
{SB} [data-testid="stSidebarUserContent"] {{padding:20px 12px;}}
{SB} [data-testid="stVerticalBlock"] {{gap:.25rem;}}
{SB} .logo {{height:36px; margin:0 0 28px; padding:0 0 16px; box-sizing:content-box;
  border-bottom:1px solid var(--line);}}

/* Semua tombol sidebar */
{SB} [class*="st-key-rail_"], {SB} [class*="st-key-rail_"] div:has(button) {{width:100% !important;}}
{SB} [class*="st-key-rail_"] button {{width:100%; height:44px; min-height:44px; background:transparent;
  border:0; border-radius:12px; box-shadow:none; color:var(--soft); transition:background .15s, color .15s;}}
{SB} [class*="st-key-rail_"] button:hover {{background:var(--card); color:var(--ink);}}
{SB} [class*="st-key-rail_"] button p {{font-size:.92rem; font-weight:600; white-space:nowrap;}}
{SB} [class*="st-key-rail_"] button span[data-testid="stIconMaterial"] {{font-size:1.3rem;}}
{SB} {aktif} button, {SB} {aktif} button:hover {{color:var(--brand);
  background:color-mix(in srgb, var(--brand) 15%, transparent);}}
{SB} .st-key-rail_tema {{margin-top:12px; padding-top:12px; border-top:1px solid var(--line);}}
"""
if buka:  # tombol tutup sejajar dengan logo, semua ikon menu rata kiri
    RAIL += f"""
{SB} [class*="st-key-rail_"] button, {SB} [class*="st-key-rail_"] button > div {{justify-content:flex-start; gap:.75rem;}}
{SB} [class*="st-key-rail_"] button {{padding:0 12px;}}
{SB} [data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] {{position:relative;}}
{SB} .logo {{margin-left:4px; padding-right:44px;}}
{SB} .st-key-rail_buka {{position:absolute; top:0; right:0; width:36px !important; z-index:5;}}
{SB} .st-key-rail_buka button {{width:36px; height:36px; min-height:36px; padding:0;
  border:1px solid var(--line); border-radius:10px;}}
{SB} .st-key-rail_buka button, {SB} .st-key-rail_buka button > div {{justify-content:center; gap:0;}}
"""
else:  # rel ikon: semua tombol selebar 44px dan di tengah
    RAIL += f"""
{SB} [data-testid="stVerticalBlock"] > div:not([class*="st-key-rail_"]):not(:has(.logo)) {{display:none;}}
{SB} [data-testid="stSidebarUserContent"] {{padding:20px 0;}}
{SB} .logo {{justify-content:center; margin-left:0; margin-right:0;}}
{SB} .logo > div:not(.mk) {{display:none;}}
{SB} [class*="st-key-rail_"] button {{width:44px; margin:0 auto; padding:0; display:flex; justify-content:center;}}
{SB} [class*="st-key-rail_"] button > div {{justify-content:center; gap:0;}}
{SB} .st-key-rail_buka button {{border:1px solid var(--line);}}
{SB} .st-key-rail_buka {{margin-bottom:8px;}}
"""
# Teks tombol disembunyikan secara visual (tetap terbaca pembaca layar)
sembunyi = f"{SB} .st-key-rail_buka" if buka else f'{SB} [class*="st-key-rail_"]'
RAIL += f"""
{sembunyi} button [data-testid="stMarkdownContainer"] {{position:absolute; width:1px; height:1px;
  overflow:hidden; clip-path:inset(50%);}}
"""
st.markdown(f"<style>{RAIL}</style>", unsafe_allow_html=True)

# --------------------------------------------------------------------------
# Tampilan HP (maks. 700px)
# --------------------------------------------------------------------------
M = 'body section[data-testid="stSidebar"][data-testid][data-testid]'
HP = f"""
header[data-testid="stHeader"] {{background:var(--top);}}
{M} {{position:fixed !important; top:3.75rem; left:0; transform:none !important; visibility:visible !important;
  width:100vw !important; min-width:100vw !important; max-width:100vw !important; z-index:999980;}}
{M} [data-testid="stSidebarContent"] {{margin:0; height:100%; border-radius:0; border-width:0 0 1px;}}
.block-container {{padding:8.5rem .9rem 5rem !important;}}
.ttl {{font-size:1.75rem;}}
.sub {{font-size:.85rem;}}
.hero {{padding:1.3rem; border-radius:20px 20px 20px 6px;}}
.hero .row {{flex-wrap:wrap; gap:.8rem;}}
.hero .aqi {{border-right:0; padding-right:0; text-align:left;}}
.hero .aqi .n {{font-size:4.2rem;}}
.hero .nm {{font-size:1.6rem;}}
.hero .pl {{gap:.4rem 1.2rem;}}
.hero svg.mask {{display:none;}}
[data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) > div {{
  min-width:calc(50% - 1rem) !important; flex:1 1 calc(50% - 1rem) !important;}}
div[data-testid="stMetricValue"] {{font-size:1.3rem;}}
"""
if buka:  # panel menu di kiri, lengkap dengan filter
    HP += f"""
{M} {{width:272px !important; min-width:272px !important; max-width:85vw !important;
  height:calc(100dvh - 3.75rem) !important; box-shadow:12px 0 40px rgba(0,0,0,.45);}}
{M} [data-testid="stSidebarContent"] {{overflow-y:auto; border-width:0 1px 0 0;}}
"""
else:  # hanya tombol buka menu
    HP += f"""
{M} {{width:68px !important; min-width:68px !important; max-width:68px !important;
  height:60px !important; min-height:0 !important;}}
{M} [data-testid="stSidebarContent"] {{background:transparent; border:0; overflow:hidden;}}
{M} [data-testid="stSidebarUserContent"] {{padding:8px 0 !important;}}
{M} [data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] > div:not(.st-key-rail_buka) {{display:none !important;}}
{M} .st-key-rail_buka {{margin:0;}}
{M} .st-key-rail_buka button {{background:var(--side);}}
"""
st.markdown(f"<style>@media (max-width:700px) {{{HP}}}</style>", unsafe_allow_html=True)


with st.sidebar:
    html('''<div class="logo"><div class="mk"><svg viewBox="0 0 24 24"><path d="M3 8h11a3 3 0 1 0-3-3M3 12h16a3 3 0 1 1-3 3M3 16h8"/></svg></div>
        <div><div class="t">PAVANA</div><div class="s">Asap dan titik panas</div></div></div>''')
    st.button("Tutup menu" if buka else "Buka menu", key="rail_buka", on_click=buka_tutup,
              icon=":material/left_panel_close:" if buka else ":material/left_panel_open:",
              help="Tutup menu" if buka else "Buka menu")
    for i, (nama, ikon) in enumerate(zip(MENU, IKON)):
        st.button(nama, icon=f":material/{ikon}:", key=f"rail_menu{i}", on_click=pilih_menu,
                  args=(nama,), help=None if buka else nama)
    st.button("Mode terang" if gelap else "Mode gelap", key="rail_tema", on_click=ganti_tema,
              icon=":material/light_mode:" if gelap else ":material/dark_mode:",
              help=None if buka else ("Mode terang" if gelap else "Mode gelap"))


def explorer(nama, judul_, key):
    """Penjelajah generik untuk berkas yang skemanya tidak tetap."""
    d = load_any(nama).copy()
    tc = next((c for c in d.columns if any(k in c.lower() for k in ("tanggal", "date", "time", "waktu", "tgl"))), None)
    if tc is None:
        tc = next((c for c in d.columns if pd.api.types.is_datetime64_any_dtype(d[c])), None)
    if tc is not None:
        d[tc] = to_dt(d[tc])
        if d[tc].isna().mean() > 0.5:
            tc = None
    num = [c for c in d.columns if pd.api.types.is_numeric_dtype(d[c]) and not pd.api.types.is_bool_dtype(d[c]) and c != tc]
    d[num] = d[num].astype(float)  # Plotly menolak campuran int dan float pada satu grafik
    cats = [c for c in d.columns if c not in num and c != tc and d[c].nunique() <= 60]
    c1, c2, c3 = st.columns(3)
    metric(c1, "Baris", fmt(len(d)))
    metric(c2, "Kolom", len(d.columns))
    if tc:
        metric(c3, "Data terakhir", f"{d[tc].max():%d-%m-%Y}")
    if tc and num:
        st.markdown("")
        sb = st.sidebar
        pilih = sb.multiselect("Variabel", num, default=num[:3], key=f"v{key}")
        harian = sb.checkbox("Rata-rata harian", value=len(d) > 5000, key=f"h{key}")
        filt = None
        if cats:
            kc = sb.selectbox("Filter berdasarkan", ["(tidak ada)"] + cats, key=f"fc{key}")
            if kc != "(tidak ada)":
                opsi = sorted(d[kc].dropna().unique().tolist())
                filt = (kc, sb.multiselect(kc, opsi, default=opsi[:3], key=f"fv{key}"))
        s = d if not filt else d[d[filt[0]].isin(filt[1])]
        if pilih and not s.empty:
            if harian:
                s = s.set_index(tc)[pilih].resample("D").mean().reset_index()
            fig = px.line(s.sort_values(tc), x=tc, y=pilih, labels={"value": "", "variable": ""},
                          color=filt[0] if (filt and not harian and len(pilih) == 1) else None)
            fig.update_traces(line=dict(width=1.8))
            fig.update_layout(xaxis=dict(rangeslider=dict(visible=True, thickness=0.05)))
            fig.update_layout(title=judul(judul_))
            show(style(fig, 400))
        else:
            st.warning("Tidak ada data untuk pilihan ini. Pilih minimal satu variabel dan nilai filter.")
    elif num:
        st.markdown("")
        sx = st.selectbox("Variabel", num, key=f"s{key}")
        show(style(px.histogram(d, x=sx, nbins=40, color_discrete_sequence=[BRAND], title=f"Sebaran {sx}"), 320, legend=False, unified=False))
    st.markdown("**Tabel**")
    table(d.head(1000), height=320)
    st.download_button("Unduh CSV (1.000 baris pertama)", d.head(1000).to_csv(index=False).encode("utf-8"),
                       file_name=f"{judul_.lower().replace(' ', '_')}.csv", mime="text/csv", key=f"d{key}")
    with st.expander("Ringkasan statistik"):
        st.dataframe(d.describe(include="all").T.astype(str))


# --------------------------------------------------------------------------
# Kualitas udara (beranda): kolom utama + panel kanan
# --------------------------------------------------------------------------
if page == "Kualitas udara":
    a = int(last["aqi"])
    _, nm, bg, fg, adv = kat(a)
    head("Kualitas udara Kubu Raya",
         "Indeks dihitung dari PM2.5 model CAMS dengan skala AQI US.",
         f"Data terakhir {last[T].strftime('%d-%m-%Y')}")
    main, side = st.columns([2.7, 1.05], gap="large")

    with main:
        html(f"""<div class="hero" style="background:{bg}; color:{fg};">
            {MASK}
            <div class="row"><div class="aqi"><div class="n">{a}</div><div class="u">AQI US</div></div>
            <div><div class="nm">{nm}</div><div class="adv">{adv}</div></div></div>
            <div class="pl"><span>Polutan utama: <b>PM2.5</b></span><b>{fmt(last[PM], 1)} µg/m³</b>
            <span>{fmt(last[PM] / 15, 1)}× pedoman WHO 24 jam</span></div></div>""")

        st.markdown("")
        items = [("Hotspot sekitar", K["hot"], ""), ("Curah hujan", K["hujan"], "mm"), ("Kelembapan", K["rh"], "%"),
                 ("Angin", K["angin"], ""), ("Suhu", K["suhu"], "°"), ("FRP", K["frp"], "MW")]
        ada = [(lab, col, u) for lab, col, u in items if col and pd.notna(last[col])]
        if ada:
            tc_ = st.columns(len(ada))
            for cc, (lab, col, u) in zip(tc_, ada):
                metric(cc, lab, fmt(last[col], 0 if lab == "Hotspot sekitar" else 1), u)

        html('<div class="sec">Indeks harian</div>')
        n30 = st.sidebar.selectbox("Rentang indeks harian", [30, 60, 90], format_func=lambda x: f"{x} hari terakhir")
        x = df.tail(n30)
        fig = go.Figure(go.Bar(x=x[T], y=x["aqi"], marker_color=[kat(v)[2] for v in x["aqi"]],
                               marker_cornerradius=4,
                               hovertemplate="%{x|%d-%m-%Y}: AQI %{y}<extra></extra>"))
        fig.update_layout(title=judul("AQI harian Kubu Raya"), yaxis=dict(title="AQI US"), xaxis=dict(tickformat="%d %b"), bargap=0.25)
        show(style(fig, 300, legend=False, unified=False))
        legend()
        buruk = int((x["aqi"] > 100).sum())
        insight(f"Dalam {len(x)} hari terakhir, {buruk} hari ber-AQI di atas 100. Rata-rata PM2.5 {fmt(x[PM].mean(), 1)} µg/m³, "
                f"dibandingkan {fmt(df[PM].mean(), 1)} µg/m³ pada seluruh periode.")

        html('<div class="sec">Hotspot 7 hari terakhir di Kalimantan</div>')
        ak = last[T].date()
        pts, tot = hotspot_titik(ak - pd.Timedelta(days=6), ak, (), 0, 8000)
        if pts.empty:
            st.info("Tidak ada hotspot pada 7 hari terakhir.")
        else:
            show(peta(pts, "Titik", 400))
            note(f"{fmt(tot)} deteksi satelit pada 7 hari hingga {ak:%d-%m-%Y}. Titik ungu adalah Kubu Raya.")

    with side:
        # Laporan PM2.5 (garis halus + titik terakhir)
        x60 = df.tail(60)
        ma = x60[PM].rolling(7, min_periods=1).mean()
        f = go.Figure()
        f.add_trace(go.Scatter(x=x60[T], y=ma, mode="lines", line=dict(color=P["strong"], width=2.6, shape="spline"),
                               fill="tozeroy", fillcolor="rgba(124,131,230,.14)",
                               hovertemplate="%{x|%d-%m-%Y}<br>%{y:.1f} µg/m³<extra></extra>"))
        f.add_trace(go.Scatter(x=[x60[T].iloc[-1]], y=[ma.iloc[-1]], mode="markers",
                               marker=dict(size=11, color="#ff9b57", line=dict(color=P["card"], width=2)),
                               hoverinfo="skip"))
        f.add_annotation(x=x60[T].iloc[-1], y=ma.iloc[-1], text=f"{fmt(ma.iloc[-1], 1)} µg/m³", showarrow=False,
                         yshift=26, xshift=-30, bgcolor=P["card"], bordercolor=LINE, borderpad=6,
                         font=dict(color=INK, size=11))
        f.update_layout(title=judul("PM2.5, rata-rata 7 hari"), yaxis=dict(title="µg/m³"), xaxis=dict(tickformat="%d %b", nticks=4, tickangle=0))
        show(style(f, 280, legend=False, unified=False))

        # Donut sebaran kategori 90 hari
        x90 = df.tail(90).copy()
        x90["kat"] = x90["aqi"].apply(lambda v: kat(v)[1])
        cnt = x90["kat"].value_counts()
        urut = [k for k in KAT if k[1] in cnt.index]
        top = max(urut, key=lambda k: cnt[k[1]])
        dn = go.Figure(go.Pie(labels=[k[1] for k in urut], values=[int(cnt[k[1]]) for k in urut], hole=0.74,
                              marker=dict(colors=[k[2] for k in urut], line=dict(color=P["card"], width=3)),
                              sort=False, textinfo="none",
                              hovertemplate="%{label}: %{value} hari<extra></extra>"))
        dn.add_annotation(text=f"<b style='font-size:26px;color:{INK}'>{cnt[top[1]] / cnt.sum() * 100:.0f}%</b>"
                               f"<br><span style='font-size:11px'>{top[1] if len(top[1]) < 14 else 'Dominan'}</span>",
                          showarrow=False)
        dn.update_layout(title=judul("Sebaran 90 hari"))
        show(style(dn, 270, legend=False, unified=False))
        rows = "".join(f'<div class="row2"><span><i style="background:{k[2]}"></i>{k[1]}</span>'
                       f'<b>{int(cnt[k[1]])} hari</b></div>' for k in urut)
        html(f'<div class="card" style="margin-top:.6rem">{rows}</div>')

        html('<div class="sec">Panduan kesehatan</div>')
        for row in KAT[:5]:
            aktif = f"border-color:{row[2]};" if row[1] == nm else ""
            html(f'<div class="guide" style="{aktif}border-left-color:{row[2]}"><b>{row[1]}</b>'
                 f'<span>{row[4]}</span></div>')

# --------------------------------------------------------------------------
# Tren dan analisis
# --------------------------------------------------------------------------
elif page == "Tren dan analisis":
    head("Tren dan analisis", "Telusuri PM2.5 dari waktu ke waktu dan faktor yang bergerak bersamanya.")
    tmin, tmax = df[T].min().date(), df[T].max().date()
    rg = st.sidebar.date_input("Rentang tanggal", value=(tmin, tmax), min_value=tmin, max_value=tmax)
    s, e = rg if isinstance(rg, tuple) and len(rg) == 2 else (tmin, tmax)
    ambang = st.sidebar.selectbox("Ambang hari tercemar (µg/m³)", [15, 55, 150], index=1)
    jend = st.sidebar.slider("Rata-rata bergerak (hari)", 1, 30, 7)
    d = df[(df[T].dt.date >= s) & (df[T].dt.date <= e)].copy()
    if d.empty:
        st.warning("Tidak ada data pada rentang ini.")
        footer()
        st.stop()
    d["ma"] = d[PM].rolling(jend, min_periods=1).mean()
    d["tahun"], d["bln"] = d[T].dt.year, d[T].dt.month
    pk = d.loc[d[PM].idxmax()]
    k = st.columns(4)
    metric(k[0], "PM2.5 rata-rata", fmt(d[PM].mean(), 1), "µg/m³")
    metric(k[1], f"Puncak ({pk[T]:%d-%m-%Y})", fmt(pk[PM], 0), "µg/m³")
    metric(k[2], f"Hari ≥ {ambang} µg/m³", int((d[PM] >= ambang).sum()), "hari")
    metric(k[3], "Total hotspot sekitar", fmt(d[K["hot"]].sum()))
    st.markdown("")

    t1, t2, t3, t4 = st.tabs(["Tren harian", "Pola musiman", "Pendorong", "Prediksi"])
    with t1:
        fig = go.Figure()
        ymax = float(d[PM].max()) * 1.08
        for lo, hi, c in [(0, 9, KAT[0][2]), (9, 35.4, KAT[1][2]), (35.4, 55.4, KAT[2][2]), (55.4, 125.4, KAT[3][2]),
                          (125.4, 225.4, KAT[4][2]), (225.4, 1e4, KAT[5][2])]:
            if lo < ymax:
                fig.add_hrect(y0=lo, y1=min(hi, ymax), fillcolor=c, opacity=0.09 if P["base"] == "dark" else 0.16,
                              line_width=0, layer="below")
        if K["hot"]:
            fig.add_trace(go.Scatter(x=d[T], y=d[K["hot"]], name="Hotspot (kanan)", yaxis="y2", fill="tozeroy",
                                     line=dict(color="rgba(255,107,87,.6)", width=1), fillcolor="rgba(255,107,87,.15)"))
        fig.add_trace(go.Scatter(x=d[T], y=d[PM], name="PM2.5 harian", line=dict(color=P["raw"], width=1)))
        fig.add_trace(go.Scatter(x=d[T], y=d["ma"], name=f"Rata-rata {jend} hari", line=dict(color=P["avg"], width=2.6)))
        fig.update_layout(title=judul("PM2.5 harian dan hotspot sekitar"), yaxis=dict(title="µg/m³", range=[0, ymax]),
                          yaxis2=dict(title="hotspot", overlaying="y", side="right", showgrid=False),
                          xaxis=dict(rangeslider=dict(visible=True, thickness=0.05)))
        show(style(fig, 450))
        note("Pita warna latar mengikuti kategori AQI US untuk PM2.5. Nilai PM2.5 berasal dari model CAMS, bukan sensor lokal.")
        n_atas = int((d[PM] >= ambang).sum())
        insight(f"{n_atas} dari {len(d)} hari ({fmt(n_atas / len(d) * 100, 1)}%) mencapai {ambang} µg/m³ atau lebih. "
                f"Puncaknya {fmt(pk[PM], 0)} µg/m³ pada {pk[T]:%d-%m-%Y}.")
    with t2:
        pv = d.pivot_table(index="tahun", columns="bln", values=PM, aggfunc="mean").reindex(columns=range(1, 13))
        h = go.Figure(go.Heatmap(z=pv.values, x=BULAN, y=[str(i) for i in pv.index], xgap=4, ygap=4,
                                 colorscale=[[0, "#a8e05f"], [0.25, "#fdd64b"], [0.5, "#ff9b57"], [0.75, "#fe6a69"], [1, "#a97abc"]],
                                 texttemplate="%{z:.0f}", textfont=dict(color="#16191f"),
                                 colorbar=dict(title="µg/m³", thickness=8)))
        h.update_layout(yaxis=dict(autorange="reversed", title="Tahun"), xaxis=dict(title="Bulan"), title=judul("PM2.5 rata-rata per bulan"))
        show(style(h, 300, legend=False, unified=False))
        st.markdown("")
        d["kat"] = d["aqi"].apply(lambda v: kat(v)[1])
        ct = d.groupby(["tahun", "kat"]).size().reset_index(name="hari")
        b = px.bar(ct, x="hari", y=ct["tahun"].astype(str), color="kat", orientation="h",
                   color_discrete_map={k[1]: k[2] for k in KAT}, category_orders={"kat": [k[1] for k in KAT]},
                   labels={"y": "", "hari": "jumlah hari", "kat": ""})
        b.update_layout(barmode="stack", yaxis=dict(autorange="reversed"), title=judul("Hari per kategori"))
        show(style(b, 300, unified=False))
        per_bulan = d.groupby("bln")[PM].mean()
        insight(f"Secara rata-rata, bulan paling tercemar pada rentang ini adalah {BULAN[per_bulan.idxmax() - 1]} "
                f"({fmt(per_bulan.max(), 1)} µg/m³) dan paling bersih {BULAN[per_bulan.idxmin() - 1]} "
                f"({fmt(per_bulan.min(), 1)} µg/m³).")
    with t3:
        var = {"Hotspot": K["hot"], "FRP": K["frp"], "Curah hujan": K["hujan"], "Kelembapan": K["rh"],
               "Angin": K["angin"], "Suhu": K["suhu"]}
        var = {n: c for n, c in var.items() if c}
        l, r = st.columns(2, gap="large")
        with l:
            if K["hot"]:
                mx = st.sidebar.slider("Jeda maksimum (hari)", 3, 14, 7)
                lag = pd.DataFrame([(i, korelasi(df[K["hot"]].shift(i), df[PM])) for i in range(mx + 1)],
                                   columns=["jeda", "rho"])
                bt = lag.loc[lag["rho"].idxmax()]
                f = go.Figure(go.Bar(x=lag["jeda"], y=lag["rho"], text=lag["rho"].round(2), textposition="outside",
                                     marker_color=[BRAND if j == bt["jeda"] else P["muted"] for j in lag["jeda"]],
                                     marker_cornerradius=5))
                f.update_layout(title=judul("Hotspot terhadap PM2.5 menurut jeda"),
                                xaxis=dict(title="jeda (hari)", dtick=1), yaxis=dict(title="rho Spearman"))
                show(style(f, 340, legend=False, unified=False))
                note(f"Korelasi tertinggi pada jeda {int(bt['jeda'])} hari (ρ = {fmt(bt['rho'], 2)}).")
        with r:
            st.markdown('<div style="height:3.4rem"></div>', unsafe_allow_html=True)
            rows = pd.DataFrame([(n, korelasi(df[c], df[PM])) for n, c in var.items()],
                                columns=["variabel", "rho"]).sort_values("rho")
            f = go.Figure(go.Bar(y=rows["variabel"], x=rows["rho"], orientation="h", text=rows["rho"].round(2),
                                 textposition="outside", marker_cornerradius=5,
                                 marker_color=["#2e90fa" if v < 0 else "#f0605d" for v in rows["rho"]]))
            f.update_layout(title=judul("Korelasi variabel lain dengan PM2.5"),
                            xaxis=dict(range=[-0.8, 0.8], title="rho Spearman"))
            show(style(f, 340, legend=False, unified=False))
            note("Biru negatif, merah positif. Ini asosiasi, bukan sebab-akibat. Kedua grafik korelasi memakai seluruh periode.")
        if var:
            st.markdown("")
            sx = st.sidebar.selectbox("Sumbu X grafik sebaran", list(var))
            sc = px.scatter(d, x=var[sx], y=PM, color=d["tahun"].astype(str), opacity=0.7,
                            labels={var[sx]: sx, PM: "PM2.5 (µg/m³)", "color": ""})
            sc.update_layout(title=judul(f"PM2.5 terhadap {sx}"))
            show(style(sc, 380, unified=False))
        kering, basah = d[d[K["hujan"]] < 1][PM], d[d[K["hujan"]] >= 1][PM]
        if len(kering) and len(basah):
            insight(f"Pada hari kering (hujan < 1 mm) PM2.5 rata-rata {fmt(kering.mean(), 1)} µg/m³ ({len(kering)} hari), "
                    f"sedangkan hari hujan {fmt(basah.mean(), 1)} µg/m³ ({len(basah)} hari). Ini asosiasi, bukan bukti sebab-akibat.")

    with t4:
        tab_prediksi()

# --------------------------------------------------------------------------
# Peta hotspot
# --------------------------------------------------------------------------
elif page == "Peta hotspot":
    head("Peta hotspot Kalimantan", "Deteksi titik panas satelit (MODIS dan VIIRS) per bulan, dari berkas parquet via DuckDB.")
    hb = hotspot_bulanan()
    tot = hb.groupby("bulan")["n"].sum()
    rekor = tot.idxmax()
    pisah = st.sidebar.checkbox("Pisahkan menurut sensor")
    if pisah:
        f = px.bar(hb, x="bulan", y="n", color="sensor", labels={"n": "deteksi", "bulan": "", "sensor": ""})
    else:
        f = go.Figure(go.Bar(x=tot.index, y=tot.values, marker_cornerradius=4,
                             marker_color=[BRAND if x == rekor else P["muted"] for x in tot.index]))
        f.update_layout(yaxis=dict(title="deteksi"))
    f.update_layout(title=judul("Deteksi per bulan"), xaxis=dict(title="Bulan"), yaxis=dict(title="deteksi"))
    show(style(f, 320, legend=pisah, unified=pisah))
    note(f"Bulan tertinggi: {BULAN[rekor.month - 1]} {rekor.year} dengan {fmt(tot.max())} deteksi. "
         "Beberapa satelit dan produk NRT/SP dijumlahkan, jadi satu kebakaran bisa tercatat lebih dari sekali.")
    insight(f"{BULAN[rekor.month - 1]} {rekor.year} sendiri menyumbang {fmt(tot.max() / tot.sum() * 100, 1)}% "
            f"dari {fmt(tot.sum())} deteksi pada seluruh periode.")
    st.markdown("")
    sens = sorted(hb["sensor"].dropna().unique().tolist())
    opsi = sorted(tot.index)
    sb = st.sidebar
    bp = sb.selectbox("Bulan", opsi, index=opsi.index(rekor), format_func=lambda x: f"{BULAN[x.month - 1]} {x.year}")
    sp = sb.multiselect("Sensor (kosong = semua)", sens, default=([x for x in sens if "SNPP" in x][:1] or sens[:1]))
    fm = sb.slider("FRP minimum (MW)", 0, 100, 0)
    mb = sb.selectbox("Maks. titik", [5000, 10000, 25000, 50000], index=2)
    mode = sb.selectbox("Tampilan peta", ["Kepadatan", "Titik"])
    pts, total = hotspot_titik(bp.date(), (bp + pd.offsets.MonthEnd(0)).date(), tuple(sp), fm, mb)
    if pts.empty:
        st.warning("Tidak ada titik untuk kombinasi ini.")
    else:
        show(peta(pts, mode, 600))
        note(f"Menampilkan {fmt(len(pts))} dari {fmt(total)} titik" + (" (sampel acak)." if total > len(pts) else "."))

# --------------------------------------------------------------------------
# Stasiun pemantau
# --------------------------------------------------------------------------
elif page == "Stasiun pemantau":
    head("Stasiun pemantau PM2.5", "Observasi per jam dari stasiun di Kalimantan.")
    obs = load_any("pm25")
    v_pm, v_jam = pick(obs.columns, "pm25"), pick(obs.columns, "jam")
    v_tgl = pick(obs.columns, "tanggal", "date")
    sisa = [c for c in obs.columns if c not in (v_pm, v_jam, v_tgl)]
    v_stn = pick(sisa, "stasiun", "station", "nama", "lokasi", "kota", "city")
    if not (v_pm and v_stn):
        st.warning("Kolom PM2.5 atau stasiun tidak terdeteksi.")
        table(obs.head(200))
        footer()
        st.stop()
    rg = obs.groupby(v_stn)[v_pm].agg(rata="mean", maks="max").reset_index().sort_values("maks", ascending=False)
    rg["AQI maks"] = rg["maks"].apply(aqi_us)
    st.caption(f"Tanggal observasi: {obs[v_tgl].iloc[0] if v_tgl else 'satu hari'}, {len(rg)} stasiun")
    l, r = st.columns([1, 1.3], gap="large")
    with l:
        n = st.sidebar.slider("Jumlah stasiun teratas", 5, max(5, min(30, len(rg))), min(10, len(rg)))
        top = rg.head(n).iloc[::-1]
        f = go.Figure(go.Bar(y=top[v_stn], x=top["maks"], orientation="h", text=top["maks"].round(0),
                             textposition="outside", marker_cornerradius=5,
                             marker_color=[kat(v)[2] for v in top["AQI maks"]]))
        f.update_layout(xaxis=dict(title="PM2.5 maksimum (µg/m³)"), title=judul("Peringkat stasiun"))
        show(style(f, 430, legend=False, unified=False))
    with r:
        pilih = st.sidebar.multiselect("Bandingkan stasiun", rg[v_stn].tolist(), default=rg[v_stn].head(3).tolist())
        if v_jam and pilih:
            sub = obs[obs[v_stn].isin(pilih)].sort_values(v_jam)
            f = px.line(sub, x=v_jam, y=v_pm, color=v_stn, labels={v_jam: "jam", v_pm: "µg/m³", v_stn: ""})
            f.update_layout(title=judul("PM2.5 per jam"))
            show(style(f, 400))
        elif not pilih:
            st.warning("Pilih minimal satu stasiun di sidebar.")
    insight(f"Nilai tertinggi tercatat di {rg.iloc[0][v_stn]}: {fmt(rg.iloc[0]['maks'], 0)} µg/m³. "
            f"Median nilai maksimum antar {len(rg)} stasiun adalah {fmt(rg['maks'].median(), 0)} µg/m³. Periode observasi sangat pendek.")
    st.markdown("")
    table(rg.rename(columns={v_stn: "stasiun", "rata": "rata-rata", "maks": "maksimum"}).round(1), height=280)

# --------------------------------------------------------------------------
# Cuaca
# --------------------------------------------------------------------------
elif page == "Cuaca":
    head("Cuaca", "Cuaca historis di Kubu Raya dan prakiraan untuk Kalimantan.")
    t1, t2, t3 = st.tabs(["Ringkasan harian", "Cuaca historis", "Prakiraan"])
    with t1:
        cols = {"Curah hujan (mm)": K["hujan"], "Kelembapan (%)": K["rh"], "Angin": K["angin"], "Suhu": K["suhu"]}
        for nama, c in cols.items():
            if c:
                f = px.area(df, x=T, y=c, labels={c: nama, T: ""}, color_discrete_sequence=["#6b72d6"])
                f.update_layout(title=judul(nama))
                show(style(f, 240, legend=False))
                st.markdown("")
    with t2:
        st.sidebar.markdown("**Cuaca historis**")
        explorer("cuaca", "Cuaca Kubu Raya", "w")
    with t3:
        st.sidebar.markdown("**Prakiraan**")
        explorer("prakiraan", "Prakiraan cuaca", "p")

# --------------------------------------------------------------------------
# Data CAMS
# --------------------------------------------------------------------------
elif page == "Data CAMS":
    head("Data CAMS Kubu Raya", "Keluaran model komposisi atmosfer Copernicus (CAMS) di lokasi studi.")
    explorer("cams", "CAMS Kubu Raya", "c")

# --------------------------------------------------------------------------
# Semua data
# --------------------------------------------------------------------------
elif page == "Semua data":
    head("Semua data", "Pilih satu berkas untuk melihat skema, isi, dan mengunduh cuplikannya.")
    info = info_berkas()
    table(pd.DataFrame(info, columns=["Dataset", "Baris", "Kolom"]))
    st.markdown("")
    pilih = st.sidebar.selectbox("Dataset", list(FILES))
    n = st.sidebar.select_slider("Jumlah baris ditampilkan", [100, 500, 1000, 5000], value=500)
    sk, prev = skema_dan_cuplikan(FILES[pilih], n)
    l, r = st.columns([1, 2.4], gap="large")
    with l:
        st.markdown("**Skema**")
        table(sk, height=380)
    with r:
        st.markdown("**Isi**")
        table(prev, height=380)
        st.download_button(f"Unduh {n} baris (CSV)", prev.to_csv(index=False).encode("utf-8"),
                           file_name=f"{FILES[pilih]}_{n}.csv", mime="text/csv")

# --------------------------------------------------------------------------
# Tentang
# --------------------------------------------------------------------------
else:
    head("Tentang PAVANA", "Dashboard asap dan titik panas untuk Kubu Raya dan Kalimantan.")
    html('<div class="sec" style="margin-top:0">Pembuat</div>')
    # Ganti dengan nama lengkap dan NIM: (nama, NIM, nama berkas foto)
    PEMBUAT = [("Mohammad Ravlindo S", "202310370311115", "ravlindo.jpeg"),
               ("Mukhamad Sofyan", "202310370311135", "sofyan.jpg")]
    kartu = ""
    for nama, nim, berkas in PEMBUAT:
        foto = Path(__file__).parent / "asset" / berkas
        if foto.exists():
            gambar = f'<img alt="Foto {nama}" src="data:image/{"png" if foto.suffix == ".png" else "jpeg"};base64,{base64.b64encode(foto.read_bytes()).decode()}">'
        else:
            gambar = f'<div class="av">{nama[0]}</div>'
        kartu += f'<div class="card">{gambar}<div class="nama">{nama}</div><div class="nim">NIM {nim}</div></div>'
    html(f'<div class="tim">{kartu}</div>')
    html('<div class="sec">Model prediksi PM2.5</div>')
    tab_prediksi()
    html('<div class="sec">Metode dan sumber</div>')
    html("""<div class="card"><h4>Metode</h4><div class="body">
        PM2.5 berasal dari keluaran model CAMS (Copernicus) melalui Open-Meteo, bukan sensor di lokasi.<br>
        AQI dihitung dengan rumus EPA (AQI US) dari PM2.5 rata-rata 24 jam, sama seperti IQAir. Pedoman WHO 24 jam: 15 µg/m³.<br>
        Hotspot adalah deteksi anomali panas oleh MODIS dan VIIRS, bukan luas area terbakar. Produk NRT dan SP bisa memuat deteksi yang sama.<br>
        Korelasi Spearman menunjukkan asosiasi, bukan sebab-akibat.</div></div>""")
    st.markdown("")
    html("""<div class="card"><h4>Sumber data</h4><div class="body">
        NASA FIRMS, Open-Meteo (CAMS dan cuaca), observasi stasiun PM2.5. Dataset tim: Hugging Face SoftMottionn/karhutla-kalimantan, disalin dan diperiksa dari myudak/pavana.<br>
        Tugas 2 Analisis Big Data.</div></div>""")
    st.markdown("")
    with st.expander("Kolom yang terdeteksi pada data harian"):
        st.json(K)

footer() 