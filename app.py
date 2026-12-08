from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import polars as pl
import streamlit as st

st.set_page_config(page_title="PAVANA | Kualitas Udara Kubu Raya", layout="wide",
                   initial_sidebar_state="expanded")

_HERE = Path(__file__).resolve().parent
DATA = next((p for p in (_HERE / "data", _HERE.parent / "data", Path("data")) if p.exists()), Path("data"))
FILES = {
    "Harian Kubu Raya": DATA / "harian_kubu_raya.parquet",
    "CAMS Kubu Raya": DATA / "cams_kubu_raya.parquet",
    "Cuaca Kubu Raya": DATA / "weather_kubu_raya.parquet",
    "Hotspot Kalimantan": DATA / "hotspot_kalimantan.parquet",
    "Observasi PM2.5 stasiun": DATA / "pm25_observasi_kalimantan.parquet",
    "Prakiraan cuaca Kalimantan": DATA / "prakiraan_cuaca_kalimantan.parquet",
}
F_HARIAN, F_HOTSPOT, F_PM25 = FILES["Harian Kubu Raya"], FILES["Hotspot Kalimantan"], FILES["Observasi PM2.5 stasiun"]

# Palet: biru-ungu keabuan seperti referensi dashboard gelap, warna AQI tetap standar
INK, SOFT, LINE, BRAND = "#eef0f7", "#959bb5", "#2b2e44", "#7c83e6"
GRID = "#262940"
# (batas atas AQI, nama, warna latar, warna teks, anjuran)
KAT = [
    (50, "Baik", "#a8e05f", "#16191f", "Udara bersih. Aman untuk semua aktivitas di luar ruangan."),
    (100, "Sedang", "#fdd64b", "#16191f", "Kelompok yang sangat sensitif sebaiknya mengurangi aktivitas berat di luar."),
    (150, "Tidak sehat bagi kelompok sensitif", "#ff9b57", "#16191f", "Anak, lansia, dan penderita gangguan napas perlu membatasi waktu di luar ruangan."),
    (200, "Tidak sehat", "#fe6a69", "#ffffff", "Gunakan masker N95 di luar ruangan, tutup jendela, dan kurangi olahraga di luar."),
    (300, "Sangat tidak sehat", "#a97abc", "#ffffff", "Tetap di dalam ruangan, gunakan pembersih udara, dan hindari aktivitas di luar."),
    (999, "Berbahaya", "#a06a7b", "#ffffff", "Darurat kesehatan. Semua orang sebaiknya tidak keluar rumah dan memakai N95 bila terpaksa."),
]
BP = [(0, 9.0, 0, 50), (9.1, 35.4, 51, 100), (35.5, 55.4, 101, 150), (55.5, 125.4, 151, 200),
      (125.5, 225.4, 201, 300), (225.5, 500.4, 301, 500)]
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

MENU = ["Kualitas udara", "Tren dan analisis", "Peta hotspot", "Stasiun pemantau", "Cuaca",
        "Data CAMS", "Semua data", "Tentang"]

# Ikon garis untuk menu samping (dipakai sebagai mask CSS)
IKON = [
    "M3 8h11a3 3 0 1 0-3-3M3 12h16a3 3 0 1 1-3 3M3 16h8",
    "M3 17l6-6 4 4 8-8M15 7h6v6",
    "M12 21s7-6.2 7-11a7 7 0 1 0-14 0c0 4.8 7 11 7 11zM12 10m-2.5 0a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0",
    "M3 12h4l3-8 4 16 3-8h4",
    "M7 18a4 4 0 0 1 0-8 5 5 0 0 1 9.6-1A4.5 4.5 0 0 1 17 18z",
    "M12 3l9 5-9 5-9-5 9-5zM3 13l9 5 9-5",
    "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
    "M12 12m-9 0a9 9 0 1 0 18 0a9 9 0 1 0-18 0M12 11v5M12 8h.01",
]


def _ikon_css():
    out = []
    for i, d in enumerate(IKON, 1):
        svg = ("%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' "
               "stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='" + d + "'/%3E%3C/svg%3E")
        out.append(f'section[data-testid="stSidebar"] div[role="radiogroup"] label:nth-of-type({i}) {{--ic:url("data:image/svg+xml,{svg}");}}')
    return "\n".join(out)


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stMarkdown, label, button, input {font-family:'Plus Jakarta Sans', sans-serif !important;}
#MainMenu, footer {visibility:hidden;}
header[data-testid="stHeader"] {background:transparent;}
.stApp {background:radial-gradient(1100px 600px at 80% -10%, #23264a 0%, rgba(20,21,29,0) 60%), #14151d; color:#eef0f7;}
.block-container {padding-top:2rem; padding-bottom:3rem; max-width:1500px;}

/* ---------- Sidebar ---------- */
section[data-testid="stSidebar"] {background:#191b27; border-right:1px solid #262940;}
section[data-testid="stSidebar"] > div {padding-top:.6rem;}
.logo {display:flex; align-items:center; gap:.65rem; margin:.4rem 0 2rem .3rem;}
.logo .mk {width:34px; height:34px; border-radius:11px; background:linear-gradient(135deg,#8b92f0,#4f56c4);
  display:grid; place-items:center; box-shadow:0 6px 18px rgba(98,106,220,.35);}
.logo .mk svg {width:19px; height:19px; stroke:#fff; fill:none; stroke-width:2.2; stroke-linecap:round;}
.logo .t {font-weight:800; font-size:1.2rem; letter-spacing:.01em; line-height:1;}
.logo .s {font-size:.7rem; color:#959bb5; margin-top:.2rem; line-height:1.25;}
section[data-testid="stSidebar"] div[role="radiogroup"] {gap:.35rem;}
section[data-testid="stSidebar"] div[role="radiogroup"] label {
  display:flex; align-items:center; gap:.8rem; width:100%; padding:.72rem 1rem; border-radius:14px;
  color:#959bb5; cursor:pointer; transition:background .15s, color .15s;}
section[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child {display:none;}
section[data-testid="stSidebar"] div[role="radiogroup"] label::before {
  content:""; width:19px; height:19px; flex:none; background:currentColor;
  -webkit-mask:var(--ic) center/contain no-repeat; mask:var(--ic) center/contain no-repeat;}
section[data-testid="stSidebar"] div[role="radiogroup"] label p {font-size:.92rem; font-weight:500; margin:0;}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {background:#222539; color:#eef0f7;}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
  background:linear-gradient(135deg,#7279de,#5a61c6); color:#fff;
  box-shadow:0 8px 22px rgba(90,97,198,.35);}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p {font-weight:700;}
.sidecard {margin-top:2rem; background:#20233a; border:1px solid #2b2e44; border-radius:18px; padding:1rem;}
.sidecard .a {font-size:.74rem; color:#959bb5;}
.sidecard .b {font-size:1.02rem; font-weight:700; margin:.15rem 0 .6rem 0;}
.sidecard .c {font-size:.74rem; color:#959bb5; line-height:1.5;}
.dot {display:inline-block; width:8px; height:8px; border-radius:50%; background:#a8e05f; margin-right:.4rem;
  box-shadow:0 0 0 4px rgba(168,224,95,.15);}

/* ---------- Konten ---------- */
.top {display:flex; justify-content:space-between; align-items:flex-end; gap:1rem; margin-bottom:1.3rem; flex-wrap:wrap;}
.ttl {font-size:2rem; font-weight:800; line-height:1.15; margin:0; color:#eef0f7; letter-spacing:-.01em;}
.sub {font-size:.92rem; color:#959bb5; margin-top:.35rem; max-width:760px; line-height:1.55;}
.chip {background:#1e2030; border:1px solid #2b2e44; color:#c9cde0; border-radius:12px; padding:.5rem .9rem;
  font-size:.8rem; white-space:nowrap;}
.card {background:#1e2030; border:1px solid #2b2e44; border-radius:20px; padding:1.2rem 1.3rem;}
.card h4 {margin:0 0 .7rem 0; font-size:1rem; font-weight:700;}

.hero {border-radius:22px; padding:1.5rem 1.6rem; position:relative; overflow:hidden;
  box-shadow:0 14px 40px rgba(0,0,0,.35);}
.hero .row {display:flex; align-items:center; gap:1.3rem;}
.hero .aqi {background:rgba(255,255,255,.3); border-radius:16px; padding:.8rem 1.1rem; text-align:center; min-width:104px;}
.hero .aqi .n {font-size:3rem; font-weight:800; line-height:1;}
.hero .aqi .u {font-size:.72rem; opacity:.85; margin-top:.2rem;}
.hero .nm {font-size:1.7rem; font-weight:800; line-height:1.15;}
.hero .adv {margin-top:.4rem; font-size:.92rem; line-height:1.5; opacity:.92; max-width:520px;}
.hero svg.mask {position:absolute; right:1.4rem; top:50%; transform:translateY(-50%); width:92px; height:92px;
  fill:none; stroke:currentColor; stroke-width:2; stroke-linecap:round; stroke-linejoin:round; opacity:.5;}
.hero .pl {display:flex; gap:2rem; border-top:1px solid rgba(255,255,255,.35); margin-top:1.2rem; padding-top:.85rem; font-size:.92rem;}

.tile {background:#1e2030; border:1px solid #2b2e44; border-radius:16px; padding:.85rem 1rem;}
.tile .l {font-size:.76rem; color:#959bb5;}
.tile .v {font-size:1.4rem; font-weight:700; color:#eef0f7; margin-top:.1rem;}
.tile .v small {font-size:.76rem; color:#959bb5; font-weight:500; margin-left:.25rem;}

.legend {display:flex; flex-wrap:wrap; gap:.4rem 1rem; margin:.7rem 0 0 .2rem; font-size:.76rem; color:#959bb5;}
.legend i {display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:.4rem;}
.note {font-size:.8rem; color:#959bb5; line-height:1.55; max-width:900px; margin:.5rem 0 0 .2rem;}
.sec {font-weight:700; font-size:1.02rem; margin:1.6rem 0 .7rem 0;}

.row2 {display:flex; justify-content:space-between; align-items:center; padding:.55rem 0; font-size:.88rem;
  border-bottom:1px solid #262940;}
.row2:last-child {border-bottom:0;}
.row2 span {color:#c9cde0;}
.row2 span i {display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:.6rem;}
.row2 b {font-weight:700;}
.guide {background:#1e2030; border:1px solid #2b2e44; border-radius:14px; padding:.65rem .9rem; margin-bottom:.55rem;
  border-left-width:6px;}
.guide b {font-size:.86rem;}
.guide span {display:block; font-size:.76rem; color:#959bb5; line-height:1.45; margin-top:.15rem;}

div[data-testid="stPlotlyChart"] {background:#1e2030; border:1px solid #2b2e44; border-radius:20px; padding:.6rem;}
div[data-testid="stDataFrame"] {border:1px solid #2b2e44; border-radius:14px; overflow:hidden;}
button[data-baseweb="tab"] {font-weight:600;}
div[data-testid="stExpander"] {border:1px solid #2b2e44; border-radius:14px; background:#1a1c2a;}
</style>
"""
st.markdown(CSS + "<style>" + _ikon_css() + "</style>", unsafe_allow_html=True)
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,650&family=Manrope:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, label, button, input {font-family:'Manrope',sans-serif !important;}
.stApp {background:linear-gradient(180deg,#24393a 0,#0e1b1e 420px); color:#eef3ee;}
.block-container {padding:2.6rem 2.4rem 4rem; max-width:1440px;}
section[data-testid="stSidebar"] {background:#0a1517; border-right:1px solid #27403f;}
.logo .mk {background:#f2a65a; border-radius:50% 50% 50% 8px; box-shadow:none;}
.logo .mk svg {stroke:#0a1517;}
.logo .t, .ttl, .sec, .hero .nm, .hero .aqi .n, .tile .v, .card h4 {font-family:'Fraunces',Georgia,serif !important;}
.logo .s, .sidecard .a, .sidecard .c, .sub, .tile .l, .tile .v small, .note, .legend, .guide span {color:#93aaa6;}
section[data-testid="stSidebar"] div[role="radiogroup"] label {border-radius:10px; color:#93aaa6;}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {background:#15272a; color:#eef3ee;}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {background:#15272a; color:#f2a65a; box-shadow:inset 3px 0 0 #f2a65a;}
.sidecard {background:transparent; border:0; border-top:1px solid #27403f; border-radius:0;}
.ttl {font-size:clamp(2rem,4vw,3.1rem); font-weight:500;}
.chip {background:transparent; border-color:#27403f; border-radius:99px;}
.sec {font-size:1.35rem; font-weight:500; margin:2.4rem 0 .9rem;}
.hero {border-radius:28px 28px 28px 6px; padding:2.2rem; box-shadow:0 24px 60px -24px rgba(0,0,0,.7);}
.hero .aqi {background:transparent; border-radius:0; border-right:1px solid currentColor; padding:0 1.8rem 0 0;}
.hero .aqi .n {font-size:5.6rem; font-weight:500;}
.hero .nm {font-size:2.1rem;}
.hero .pl {flex-wrap:wrap;}
.tile {background:transparent; border:0; border-top:2px solid #27403f; border-radius:0; padding:.8rem .1rem;}
.tile .v {font-size:1.75rem; font-weight:500;}
.card, .guide, div[data-testid="stPlotlyChart"] {background:#15272a; border-color:#27403f;}
.row2 {border-bottom-color:#27403f;}
div[data-testid="stDataFrame"], div[data-testid="stExpander"] {border-color:#27403f;}
@media (max-width:700px) {.block-container {padding:3rem 1rem;} .hero .row {flex-wrap:wrap;} .hero svg.mask {display:none;}}
</style>""", unsafe_allow_html=True)
# ---------- Akhir tampilan ----------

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
    try:
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    except TypeError:
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def table(df, **kw):
    try:
        st.dataframe(df, width="stretch", hide_index=True, **kw)
    except TypeError:
        st.dataframe(df, use_container_width=True, hide_index=True, **kw)


def style(fig, h=380, legend=True, unified=True):
    fig.update_layout(
        template="plotly_dark", height=h, margin=dict(l=14, r=14, t=40, b=10),
        font=dict(family="Plus Jakarta Sans", size=12, color=SOFT),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=legend,
        hovermode="x unified" if unified else "closest",
        hoverlabel=dict(bgcolor="#2a2d45", font_color="#eef0f7", bordercolor="#3a3e5c"),
        legend=dict(orientation="h", y=1.14, x=0, bgcolor="rgba(0,0,0,0)"))
    fig.update_xaxes(showgrid=False, linecolor=LINE, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


def judul(t):
    return dict(text=t, font=dict(size=15, color=INK), x=0.02, xanchor="left")


def legend():
    items = "".join(f'<span><i style="background:{k[2]}"></i>{k[1]}</span>' for k in KAT)
    html(f'<div class="legend">{items}</div>')


def tile(label, value, unit=""):
    u = f"<small>{unit}</small>" if unit else ""
    return f'<div class="tile"><div class="l">{label}</div><div class="v">{value}{u}</div></div>'


# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------
@st.cache_data(show_spinner="Memuat data harian")
def load_harian():
    df = pl.read_parquet(F_HARIAN).to_pandas()
    c = df.columns
    k = {"tgl": pick(c, "tanggal", "date", "tgl"), "pm": pick(c, "pm25", "pm2_5"),
         "hot": pick(c, "n_hotspot", "hotspot"), "frp": pick(c, "frp"),
         "hujan": pick(c, "hujan", "precip", "rain"), "rh": pick(c, "rh", "lembab", "humid"),
         "angin": pick(c, "angin", "wind"), "suhu": pick(c, "suhu", "temp")}
    df[k["tgl"]] = to_dt(df[k["tgl"]])
    df = df.dropna(subset=[k["tgl"]]).sort_values(k["tgl"]).reset_index(drop=True)
    df["aqi"] = df[k["pm"]].apply(aqi_us)
    return df, k


@st.cache_data
def load_any(path):
    return pl.read_parquet(path).to_pandas()


@st.cache_data
def hotspot_meta():
    desc = duckdb.sql(f"DESCRIBE SELECT * FROM read_parquet('{F_HOTSPOT.as_posix()}')").df()
    cols, tipe = desc["column_name"].tolist(), dict(zip(desc["column_name"], desc["column_type"]))
    m = {"tgl": pick(cols, "acq_date", "tanggal", "date", "bulan"), "lat": pick(cols, "latitude", "lat"),
         "lon": pick(cols, "longitude", "lon"), "frp": pick(cols, "frp"),
         "sensor": pick(cols, "source_sensor", "sensor", "satellite")}
    t = m["tgl"]
    m["expr"] = (f"COALESCE(TRY_CAST({t} AS DATE), CAST(TRY_STRPTIME({t}, '%d-%m-%Y') AS DATE))"
                 if "VARCHAR" in tipe[t].upper() else f"CAST({t} AS DATE)")
    return m


@st.cache_data(show_spinner="Menghitung hotspot per bulan")
def hotspot_bulanan():
    m = hotspot_meta()
    sel = f"{m['sensor']} AS sensor" if m["sensor"] else "'semua' AS sensor"
    out = duckdb.sql(f"""SELECT date_trunc('month', {m['expr']}) AS bulan, {sel}, COUNT(*) AS n
        FROM read_parquet('{F_HOTSPOT.as_posix()}') GROUP BY 1, 2 ORDER BY 1""").df()
    out["bulan"] = pd.to_datetime(out["bulan"])
    return out


@st.cache_data(show_spinner="Mengambil titik hotspot")
def hotspot_titik(awal, akhir, sensors, frp_min, batas):
    m = hotspot_meta()
    where = [f"{m['expr']} BETWEEN DATE '{awal}' AND DATE '{akhir}'"]
    if m["sensor"] and sensors:
        where.append(f"{m['sensor']} IN (" + ", ".join("'" + s.replace("'", "''") + "'" for s in sensors) + ")")
    if m["frp"] and frp_min > 0:
        where.append(f"COALESCE({m['frp']}, 0) >= {float(frp_min)}")
    q = f"""SELECT {m['lat']} AS lat, {m['lon']} AS lon, {m['frp'] or 'NULL'} AS frp
            FROM read_parquet('{F_HOTSPOT.as_posix()}') WHERE {' AND '.join(where)}"""
    total = duckdb.connect().execute(f"SELECT COUNT(*) FROM ({q})").fetchall()[0][0]
    df = duckdb.sql(f"{q} USING SAMPLE {int(batas)} ROWS").df() if total > batas else duckdb.sql(q).df()
    return df, total


def peta(pts, mode="Kepadatan", h=520):
    baru = hasattr(px, "density_map")
    pusat = dict(lat=-0.5, lon=112.5)
    if mode == "Kepadatan":
        kw = dict(lat="lat", lon="lon", radius=8, zoom=4.6, center=pusat,
                  color_continuous_scale=[[0, "rgba(255,200,0,0)"], [0.25, "#ffb454"], [0.6, "#ff5a2c"],
                                          [0.85, "#e5174a"], [1, "#ffffff"]])
        if pts["frp"].notna().any():
            kw["z"] = "frp"
        mp = (px.density_map(pts, map_style="carto-darkmatter", **kw) if baru
              else px.density_mapbox(pts, mapbox_style="carto-darkmatter", **kw))
        mp.update_layout(coloraxis_showscale=False)
    else:
        kw = dict(lat="lat", lon="lon", zoom=4.6, center=pusat, opacity=0.75, color_discrete_sequence=["#ff6b57"])
        mp = (px.scatter_map(pts, map_style="carto-darkmatter", **kw) if baru
              else px.scatter_mapbox(pts, mapbox_style="carto-darkmatter", **kw))
    mk = dict(lat=[-0.2], lon=[109.4], mode="markers+text", text=["Kubu Raya"], textposition="top right",
              textfont=dict(color="#eef0f7", size=12),
              marker=dict(size=12, color="#8b92f0"), showlegend=False, hoverinfo="skip")
    mp.add_trace(go.Scattermap(**mk) if baru else go.Scattermapbox(**mk))
    mp.update_layout(height=h, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)")
    return mp
# ---------- Tampilan ----------
INK, SOFT, LINE, BRAND, GRID = "#eef3ee", "#93aaa6", "#27403f", "#f2a65a", "#223a3b"


if not F_HARIAN.exists():
    st.error(f"File {F_HARIAN.name} tidak ditemukan di {DATA}. Jalankan data/download_data.py lalu src/analisis.py.")
    st.stop()

df, K = load_harian()
T, PM = K["tgl"], K["pm"]
last = df.iloc[-1]

# --------------------------------------------------------------------------
# Menu samping
# --------------------------------------------------------------------------
with st.sidebar:
    html('''<div class="logo"><div class="mk"><svg viewBox="0 0 24 24"><path d="M3 8h11a3 3 0 1 0-3-3M3 12h16a3 3 0 1 1-3 3M3 16h8"/></svg></div>
        <div><div class="t">PAVANA</div><div class="s">Asap dan titik panas Kalimantan</div></div></div>''')
    page = st.radio("Menu", MENU, label_visibility="collapsed")
    html(f'''<div class="sidecard"><div class="a">Status data</div>
        <div class="b"><span class="dot"></span>Terbarui</div>
        <div class="c">Data harian hingga {last[T].strftime('%d-%m-%Y')}.<br>PM2.5 dari model CAMS, hotspot dari NASA FIRMS.</div></div>''')


def explorer(path, judul_, key):
    """Penjelajah generik untuk berkas yang skemanya tidak tetap."""
    if not Path(path).exists():
        st.info(f"Berkas {Path(path).name} belum ada di folder data.")
        return
    d = load_any(path).copy()
    tc = next((c for c in d.columns if any(k in c.lower() for k in ("tanggal", "date", "time", "waktu", "tgl"))), None)
    if tc is None:
        tc = next((c for c in d.columns if pd.api.types.is_datetime64_any_dtype(d[c])), None)
    if tc is not None:
        d[tc] = to_dt(d[tc])
        if d[tc].isna().mean() > 0.5:
            tc = None
    num = [c for c in d.columns if pd.api.types.is_numeric_dtype(d[c]) and c != tc]
    cats = [c for c in d.columns if c not in num and c != tc and d[c].nunique() <= 60]
    c1, c2, c3 = st.columns(3)
    c1.markdown(tile("Baris", fmt(len(d))), unsafe_allow_html=True)
    c2.markdown(tile("Kolom", len(d.columns)), unsafe_allow_html=True)
    if tc:
        c3.markdown(tile("Rentang", f"{d[tc].min():%d-%m-%Y}", f"s/d {d[tc].max():%d-%m-%Y}"), unsafe_allow_html=True)
    if tc and num:
        st.markdown("")
        pilih = st.multiselect("Variabel", num, default=num[:3], key=f"v{key}")
        o1, o2 = st.columns(2)
        harian = o1.checkbox("Rata-rata harian", value=len(d) > 5000, key=f"h{key}")
        filt = None
        if cats:
            kc = o2.selectbox("Filter berdasarkan", ["(tidak ada)"] + cats, key=f"fc{key}")
            if kc != "(tidak ada)":
                filt = (kc, st.multiselect(kc, sorted(d[kc].dropna().unique().tolist()),
                                           default=sorted(d[kc].dropna().unique().tolist())[:3], key=f"fv{key}"))
        s = d if not filt else d[d[filt[0]].isin(filt[1])]
        if pilih and not s.empty:
            if harian:
                s = s.set_index(tc)[pilih].resample("D").mean().reset_index()
            fig = px.line(s.sort_values(tc), x=tc, y=pilih, labels={"value": "", "variable": ""},
                          color=filt[0] if (filt and not harian and len(pilih) == 1) else None)
            fig.update_traces(line=dict(width=1.8))
            fig.update_layout(xaxis=dict(rangeslider=dict(visible=True, thickness=0.05)))
            show(style(fig, 400))
    elif num:
        st.markdown("")
        sx = st.selectbox("Variabel", num, key=f"s{key}")
        show(style(px.histogram(d, x=sx, nbins=40, color_discrete_sequence=[BRAND]), 320, legend=False, unified=False))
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
        html(f"""<div class="hero" style="background:{bg}; color:{fg};
            background-image:radial-gradient(circle at 90% 0%, rgba(255,255,255,.38), rgba(255,255,255,0) 55%)">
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
                cc.markdown(tile(lab, fmt(last[col], 0 if lab == "Hotspot sekitar" else 1), u), unsafe_allow_html=True)

        html('<div class="sec">Indeks harian</div>')
        n30 = st.radio("Rentang", [30, 60, 90], horizontal=True, format_func=lambda x: f"{x} hari terakhir",
                       label_visibility="collapsed")
        x = df.tail(n30)
        fig = go.Figure(go.Bar(x=x[T], y=x["aqi"], marker_color=[kat(v)[2] for v in x["aqi"]],
                               marker_cornerradius=4,
                               hovertemplate="%{x|%d-%m-%Y}: AQI %{y}<extra></extra>"))
        fig.update_layout(yaxis=dict(title="AQI US"), bargap=0.25)
        show(style(fig, 300, legend=False, unified=False))
        legend()

        html('<div class="sec">Hotspot 7 hari terakhir di Kalimantan</div>')
        if F_HOTSPOT.exists():
            ak = last[T].date()
            pts, tot = hotspot_titik(str(ak - pd.Timedelta(days=6)), str(ak), (), 0, 8000)
            if pts.empty:
                st.info("Tidak ada hotspot pada 7 hari terakhir.")
            else:
                show(peta(pts, "Titik", 400))
                note(f"{fmt(tot)} deteksi satelit pada 7 hari hingga {ak:%d-%m-%Y}. Titik ungu adalah Kubu Raya.")
        else:
            st.info("Berkas hotspot belum diunduh.")

    with side:
        # Laporan PM2.5 (garis halus + titik terakhir)
        x60 = df.tail(60)
        ma = x60[PM].rolling(7, min_periods=1).mean()
        f = go.Figure()
        f.add_trace(go.Scatter(x=x60[T], y=ma, mode="lines", line=dict(color="#e8eaf6", width=2.6, shape="spline"),
                               fill="tozeroy", fillcolor="rgba(124,131,230,.12)",
                               hovertemplate="%{x|%d-%m-%Y}<br>%{y:.1f} µg/m³<extra></extra>"))
        f.add_trace(go.Scatter(x=[x60[T].iloc[-1]], y=[ma.iloc[-1]], mode="markers",
                               marker=dict(size=11, color="#ff9b57", line=dict(color="#fff", width=2)),
                               hoverinfo="skip"))
        f.add_annotation(x=x60[T].iloc[-1], y=ma.iloc[-1], text=f"{fmt(ma.iloc[-1], 1)} µg/m³", showarrow=False,
                         yshift=26, xshift=-30, bgcolor="#2a2d45", bordercolor="#3a3e5c", borderpad=6,
                         font=dict(color="#eef0f7", size=11))
        f.update_layout(title=judul("PM2.5, rata-rata 7 hari"), yaxis=dict(title=""))
        show(style(f, 280, legend=False, unified=False))

        # Donut sebaran kategori 90 hari
        x90 = df.tail(90).copy()
        x90["kat"] = x90["aqi"].apply(lambda v: kat(v)[1])
        cnt = x90["kat"].value_counts()
        urut = [k for k in KAT if k[1] in cnt.index]
        top = max(urut, key=lambda k: cnt[k[1]])
        dn = go.Figure(go.Pie(labels=[k[1] for k in urut], values=[int(cnt[k[1]]) for k in urut], hole=0.74,
                              marker=dict(colors=[k[2] for k in urut], line=dict(color="#1e2030", width=3)),
                              sort=False, textinfo="none",
                              hovertemplate="%{label}: %{value} hari<extra></extra>"))
        dn.add_annotation(text=f"<b style='font-size:26px;color:#eef0f7'>{cnt[top[1]] / cnt.sum() * 100:.0f}%</b>"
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
    f1, f2, f3 = st.columns([1.4, 1, 1])
    rg = f1.date_input("Rentang tanggal", value=(tmin, tmax), min_value=tmin, max_value=tmax)
    s, e = rg if isinstance(rg, tuple) and len(rg) == 2 else (tmin, tmax)
    ambang = f2.selectbox("Ambang hari tercemar (µg/m³)", [15, 55, 150], index=1)
    jend = f3.slider("Rata-rata bergerak (hari)", 1, 30, 7)
    d = df[(df[T].dt.date >= s) & (df[T].dt.date <= e)].copy()
    if d.empty:
        st.warning("Tidak ada data pada rentang ini.")
        st.stop()
    d["ma"] = d[PM].rolling(jend, min_periods=1).mean()
    d["tahun"], d["bln"] = d[T].dt.year, d[T].dt.month
    pk = d.loc[d[PM].idxmax()]
    k = st.columns(4)
    k[0].markdown(tile("PM2.5 rata-rata", fmt(d[PM].mean(), 1), "µg/m³"), unsafe_allow_html=True)
    k[1].markdown(tile("Puncak", fmt(pk[PM], 0), f"µg/m³ pada {pk[T]:%d-%m-%Y}"), unsafe_allow_html=True)
    k[2].markdown(tile(f"Hari ≥ {ambang}", int((d[PM] >= ambang).sum()), f"dari {len(d)}"), unsafe_allow_html=True)
    if K["hot"]:
        k[3].markdown(tile("Total hotspot sekitar", fmt(d[K["hot"]].sum())), unsafe_allow_html=True)
    st.markdown("")

    t1, t2, t3 = st.tabs(["Tren harian", "Pola musiman", "Pendorong"])
    with t1:
        fig = go.Figure()
        ymax = float(d[PM].max()) * 1.08
        for lo, hi, c in [(0, 9, KAT[0][2]), (9, 35.4, KAT[1][2]), (35.4, 55.4, KAT[2][2]), (55.4, 125.4, KAT[3][2]),
                          (125.4, 225.4, KAT[4][2]), (225.4, 1e4, KAT[5][2])]:
            if lo < ymax:
                fig.add_hrect(y0=lo, y1=min(hi, ymax), fillcolor=c, opacity=0.09, line_width=0, layer="below")
        if K["hot"]:
            fig.add_trace(go.Scatter(x=d[T], y=d[K["hot"]], name="Hotspot (kanan)", yaxis="y2", fill="tozeroy",
                                     line=dict(color="rgba(255,107,87,.6)", width=1), fillcolor="rgba(255,107,87,.15)"))
        fig.add_trace(go.Scatter(x=d[T], y=d[PM], name="PM2.5 harian", line=dict(color="#6b7194", width=1)))
        fig.add_trace(go.Scatter(x=d[T], y=d["ma"], name=f"Rata-rata {jend} hari", line=dict(color="#aab0ff", width=2.6)))
        fig.update_layout(yaxis=dict(title="µg/m³", range=[0, ymax]),
                          yaxis2=dict(overlaying="y", side="right", showgrid=False),
                          xaxis=dict(rangeslider=dict(visible=True, thickness=0.05)))
        show(style(fig, 450))
        note("Pita warna latar mengikuti kategori AQI US untuk PM2.5. Nilai PM2.5 berasal dari model CAMS, bukan sensor lokal.")
    with t2:
        pv = d.pivot_table(index="tahun", columns="bln", values=PM, aggfunc="mean").reindex(columns=range(1, 13))
        h = go.Figure(go.Heatmap(z=pv.values, x=BULAN, y=[str(i) for i in pv.index], xgap=4, ygap=4,
                                 colorscale=[[0, "#a8e05f"], [0.25, "#fdd64b"], [0.5, "#ff9b57"], [0.75, "#fe6a69"], [1, "#a97abc"]],
                                 texttemplate="%{z:.0f}", textfont=dict(color="#16191f"),
                                 colorbar=dict(title="µg/m³", thickness=8)))
        h.update_layout(yaxis=dict(autorange="reversed"), title=judul("PM2.5 rata-rata per bulan"))
        show(style(h, 300, legend=False, unified=False))
        st.markdown("")
        d["kat"] = d["aqi"].apply(lambda v: kat(v)[1])
        ct = d.groupby(["tahun", "kat"]).size().reset_index(name="hari")
        b = px.bar(ct, x="hari", y=ct["tahun"].astype(str), color="kat", orientation="h",
                   color_discrete_map={k[1]: k[2] for k in KAT}, category_orders={"kat": [k[1] for k in KAT]},
                   labels={"y": "", "hari": "jumlah hari", "kat": ""})
        b.update_layout(barmode="stack", yaxis=dict(autorange="reversed"), title=judul("Hari per kategori"))
        show(style(b, 300, unified=False))
    with t3:
        var = {"Hotspot": K["hot"], "FRP": K["frp"], "Curah hujan": K["hujan"], "Kelembapan": K["rh"],
               "Angin": K["angin"], "Suhu": K["suhu"]}
        var = {n: c for n, c in var.items() if c}
        l, r = st.columns(2, gap="large")
        with l:
            if K["hot"]:
                mx = st.slider("Jeda maksimum (hari)", 3, 14, 7)
                lag = pd.DataFrame([(i, df[K["hot"]].shift(i).corr(df[PM], method="spearman")) for i in range(mx + 1)],
                                   columns=["jeda", "rho"])
                bt = lag.loc[lag["rho"].idxmax()]
                f = go.Figure(go.Bar(x=lag["jeda"], y=lag["rho"], text=lag["rho"].round(2), textposition="outside",
                                     marker_color=[BRAND if j == bt["jeda"] else "#3a3e5c" for j in lag["jeda"]],
                                     marker_cornerradius=5))
                f.update_layout(title=judul("Hotspot terhadap PM2.5 menurut jeda"),
                                xaxis=dict(title="jeda (hari)", dtick=1), yaxis=dict(title="rho Spearman"))
                show(style(f, 340, legend=False, unified=False))
                note(f"Korelasi tertinggi pada jeda {int(bt['jeda'])} hari (ρ = {fmt(bt['rho'], 2)}).")
        with r:
            st.markdown('<div style="height:3.4rem"></div>', unsafe_allow_html=True)
            rows = pd.DataFrame([(n, df[c].corr(df[PM], method="spearman")) for n, c in var.items()],
                                columns=["variabel", "rho"]).sort_values("rho")
            f = go.Figure(go.Bar(y=rows["variabel"], x=rows["rho"], orientation="h", text=rows["rho"].round(2),
                                 textposition="outside", marker_cornerradius=5,
                                 marker_color=["#2e90fa" if v < 0 else "#f0605d" for v in rows["rho"]]))
            f.update_layout(title=judul("Korelasi variabel lain dengan PM2.5"),
                            xaxis=dict(range=[-0.8, 0.8], title="rho Spearman"))
            show(style(f, 340, legend=False, unified=False))
            note("Biru negatif, merah positif. Ini asosiasi, bukan sebab-akibat.")
        if var:
            st.markdown("")
            sx = st.selectbox("Sebaran harian: variabel sumbu X", list(var))
            sc = px.scatter(d, x=var[sx], y=PM, color=d["tahun"].astype(str), opacity=0.7,
                            labels={var[sx]: sx, PM: "PM2.5 (µg/m³)", "color": ""})
            show(style(sc, 380, unified=False))

# --------------------------------------------------------------------------
# Peta hotspot
# --------------------------------------------------------------------------
elif page == "Peta hotspot":
    head("Peta hotspot Kalimantan", "Deteksi titik panas satelit (MODIS dan VIIRS) per bulan, dari berkas parquet via DuckDB.")
    if not F_HOTSPOT.exists():
        st.info("Berkas hotspot_kalimantan.parquet belum diunduh.")
        st.stop()
    meta, hb = hotspot_meta(), hotspot_bulanan()
    tot = hb.groupby("bulan")["n"].sum()
    rekor = tot.idxmax()
    pisah = st.checkbox("Pisahkan menurut sensor")
    if pisah:
        f = px.bar(hb, x="bulan", y="n", color="sensor", labels={"n": "deteksi", "bulan": "", "sensor": ""})
    else:
        f = go.Figure(go.Bar(x=tot.index, y=tot.values, marker_cornerradius=4,
                             marker_color=[BRAND if x == rekor else "#3a3e5c" for x in tot.index]))
        f.update_layout(yaxis=dict(title="deteksi"))
    f.update_layout(title=judul("Deteksi per bulan"))
    show(style(f, 320, legend=pisah, unified=pisah))
    note(f"Bulan tertinggi: {BULAN[rekor.month - 1]} {rekor.year} dengan {fmt(tot.max())} deteksi. "
         "Beberapa satelit dan produk NRT/SP dijumlahkan, jadi satu kebakaran bisa tercatat lebih dari sekali.")
    st.markdown("")
    sens = sorted(hb["sensor"].unique().tolist())
    opsi = sorted(tot.index)
    g = st.columns([1.1, 1.8, 1.2, 1, 1])
    bp = g[0].selectbox("Bulan", opsi, index=opsi.index(rekor), format_func=lambda x: f"{BULAN[x.month - 1]} {x.year}")
    sp = g[1].multiselect("Sensor", sens, default=([s for s in sens if "SNPP" in s][:1] or sens[:1]))
    fm = g[2].slider("FRP minimum (MW)", 0, 100, 0) if meta["frp"] else 0
    mb = g[3].selectbox("Maks. titik", [5000, 10000, 25000, 50000], index=2)
    mode = g[4].radio("Tampilan", ["Kepadatan", "Titik"])
    pts, total = hotspot_titik(str(bp.date()), str((bp + pd.offsets.MonthEnd(0)).date()), tuple(sp), fm, mb)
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
    if not F_PM25.exists():
        st.info("Berkas pm25_observasi_kalimantan.parquet belum diunduh.")
        st.stop()
    obs = load_any(F_PM25)
    v_pm, v_jam = pick(obs.columns, "pm25"), pick(obs.columns, "jam")
    v_tgl = pick(obs.columns, "tanggal", "date")
    sisa = [c for c in obs.columns if c not in (v_pm, v_jam, v_tgl)]
    v_stn = pick(sisa, "stasiun", "station", "nama", "lokasi", "kota", "city")
    if not (v_pm and v_stn):
        st.warning("Kolom PM2.5 atau stasiun tidak terdeteksi.")
        table(obs.head(200))
        st.stop()
    rg = obs.groupby(v_stn)[v_pm].agg(rata="mean", maks="max").reset_index().sort_values("maks", ascending=False)
    rg["AQI maks"] = rg["maks"].apply(aqi_us)
    st.caption(f"Tanggal observasi: {obs[v_tgl].iloc[0] if v_tgl else 'satu hari'}, {len(rg)} stasiun")
    l, r = st.columns([1, 1.3], gap="large")
    with l:
        n = st.slider("Jumlah stasiun teratas", 5, max(5, min(30, len(rg))), min(10, len(rg)))
        top = rg.head(n).iloc[::-1]
        f = go.Figure(go.Bar(y=top[v_stn], x=top["maks"], orientation="h", text=top["maks"].round(0),
                             textposition="outside", marker_cornerradius=5,
                             marker_color=[kat(v)[2] for v in top["AQI maks"]]))
        f.update_layout(xaxis=dict(title="PM2.5 maksimum (µg/m³)"), title=judul("Peringkat stasiun"))
        show(style(f, 430, legend=False, unified=False))
    with r:
        pilih = st.multiselect("Bandingkan stasiun", rg[v_stn].tolist(), default=rg[v_stn].head(3).tolist())
        if v_jam and pilih:
            sub = obs[obs[v_stn].isin(pilih)].sort_values(v_jam)
            f = px.line(sub, x=v_jam, y=v_pm, color=v_stn, labels={v_jam: "jam", v_pm: "µg/m³", v_stn: ""})
            show(style(f, 400))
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
                f = px.area(df, x=T, y=c, labels={c: nama, T: ""}, color_discrete_sequence=["#8b92f0"])
                f.update_layout(title=judul(nama))
                show(style(f, 240, legend=False))
                st.markdown("")
    with t2:
        explorer(FILES["Cuaca Kubu Raya"], "Cuaca Kubu Raya", "w")
    with t3:
        explorer(FILES["Prakiraan cuaca Kalimantan"], "Prakiraan cuaca", "p")

# --------------------------------------------------------------------------
# Data CAMS
# --------------------------------------------------------------------------
elif page == "Data CAMS":
    head("Data CAMS Kubu Raya", "Keluaran model komposisi atmosfer Copernicus (CAMS) di lokasi studi.")
    explorer(FILES["CAMS Kubu Raya"], "CAMS Kubu Raya", "c")

# --------------------------------------------------------------------------
# Semua data
# --------------------------------------------------------------------------
elif page == "Semua data":
    head("Semua data", "Pilih satu berkas untuk melihat skema, isi, dan mengunduh cuplikannya.")
    info = []
    for n, p in FILES.items():
        if p.exists():
            rows = duckdb.sql(f"SELECT COUNT(*) FROM read_parquet('{p.as_posix()}')").fetchall()[0][0]
            ncol = len(duckdb.sql(f"DESCRIBE SELECT * FROM read_parquet('{p.as_posix()}')").df())
            info.append((n, p.name, rows, ncol, round(p.stat().st_size / 1e6, 2)))
        else:
            info.append((n, p.name, None, None, None))
    table(pd.DataFrame(info, columns=["Dataset", "Berkas", "Baris", "Kolom", "Ukuran (MB)"]))
    st.markdown("")
    pilih = st.selectbox("Dataset", [i[0] for i in info if i[2] is not None])
    p = FILES[pilih]
    q = f"read_parquet('{p.as_posix()}')"
    sk = duckdb.sql(f"DESCRIBE SELECT * FROM {q}").df()[["column_name", "column_type"]]
    sk.columns = ["kolom", "tipe"]
    l, r = st.columns([1, 2.4], gap="large")
    with l:
        st.markdown("**Skema**")
        table(sk, height=380)
    with r:
        n = st.select_slider("Jumlah baris ditampilkan", [100, 500, 1000, 5000], value=500)
        prev = duckdb.sql(f"SELECT * FROM {q} LIMIT {n}").df()
        st.markdown("**Isi**")
        table(prev, height=380)
        st.download_button(f"Unduh {n} baris (CSV)", prev.to_csv(index=False).encode("utf-8"),
                           file_name=f"{p.stem}_{n}.csv", mime="text/csv")

# --------------------------------------------------------------------------
# Tentang
# --------------------------------------------------------------------------
else:
    head("Tentang PAVANA", "Metode, sumber data, dan batasan.")
    html("""<div class="card"><h4>Metode</h4><div style="line-height:1.75;color:#c9cde0;font-size:.93rem">
        PM2.5 berasal dari keluaran model CAMS (Copernicus) melalui Open-Meteo, bukan sensor di lokasi.<br>
        AQI dihitung dengan rumus EPA (AQI US) dari PM2.5 rata-rata 24 jam, sama seperti IQAir. Pedoman WHO 24 jam: 15 µg/m³.<br>
        Hotspot adalah deteksi anomali panas oleh MODIS dan VIIRS, bukan luas area terbakar. Produk NRT dan SP bisa memuat deteksi yang sama.<br>
        Korelasi Spearman menunjukkan asosiasi, bukan sebab-akibat.</div></div>""")
    st.markdown("")
    html("""<div class="card"><h4>Sumber data</h4><div style="line-height:1.75;color:#c9cde0;font-size:.93rem">
        NASA FIRMS, Open-Meteo (CAMS dan cuaca), observasi stasiun PM2.5. Dataset: Hugging Face myudak/pavana.<br>
        Tugas 2 Analisis Big Data.</div></div>""")
    st.markdown("")
    with st.expander("Kolom yang terdeteksi pada data harian"):
        st.json(K)