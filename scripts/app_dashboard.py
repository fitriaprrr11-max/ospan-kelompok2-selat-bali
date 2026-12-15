"""
app_dashboard.py — Dashboard Kelompok 2 OSPAN
"Selat Bali: upwelling, mixing pasut, atau keduanya?"

Jalankan dari ROOT repo (folder yang berisi scripts/, data_derived/, konten/):
    streamlit run scripts/app_dashboard.py

Aturan:
- Dashboard HANYA membaca berkas kecil di data_derived/ (hasil_* dan data ringkas)
  dan teks di konten/. Tidak ada angka hasil yang diketik tangan di kode ini.
- Tidak ada path /content/drive/. Semua path relatif terhadap root repo.
- Nama berkas dan nama variabel yang dibaca diatur di bagian KONFIGURASI.
  Jika B/C/D memakai nama lain, ubah di sana saja.
"""

from pathlib import Path
import re

import numpy as np
import pandas as pd
import xarray as xr
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit.components.v1 as components

import peta_leaflet as pl

# =============================================================================
# KONFIGURASI
# =============================================================================
ROOT = Path(__file__).resolve().parent.parent
KONTEN = ROOT / "konten"

REPO_URL = "https://github.com/fitriaprrr11-max/ospan-kelompok2-selat-bali"  # ganti dengan URL repo kelompok

# Titik zona (bujur °BT, lintang °; negatif = selatan).
# PERKIRAAN AWAL: periksa dengan batimetri D8 dan samakan dengan skrip 10_spektrum.py.
# Dashboard memilih sel laut valid terdekat dari titik ini.
ZONA = {
    "utara (sempit)": (114.43, -8.15),
    "tengah": (114.52, -8.42),
    "selatan (mulut)": (114.65, -8.75),
    "laut terbuka": (114.75, -9.40),
}

FILES = {
    # --- Orang D ---
    "sst": "hasil_D_sst_bulanan.nc",              # var: sst, sst_anom (°C); dims time, lat, lon (bulanan)
    "chl": "hasil_D_chl_bulanan.nc",              # var: log10_chl, log10_chl_anom
    "zona": "hasil_D_zona_harian.csv",            # kolom: time, zona, sst_anom, log10_chl_anom
    "spektrum": "hasil_D_spektrum.csv",           # kolom: zona, variabel, periode_hari, daya, ambang95
    "varians": "hasil_D_varians.csv",             # kolom: zona, variabel, pita, persen
    "kspn": "hasil_D_komposit_spring_neap.csv",   # kolom: zona, variabel, kelompok, rata2, n
    "kiod": "hasil_D_komposit_iod.csv",           # kolom: zona, variabel, kelompok, rata2, n
    # --- Orang B ---
    "hu3": "hasil_B_mixing_hU3.nc",               # var: log10_hU3, log10_hU3_spring, log10_hU3_neap, U, h
    "harmonik": "hasil_B_harmonik.csv",           # kolom: Name, A, g (format UTide)
    "sn": "hasil_B_spring_neap.csv",              # kolom: time, indeks
    "fase": "hasil_B_fase_M2.csv",                # kolom: selisih_fase_deg (minta B menyimpan ini)
    "pred_pasut": "hasil_B_prediksi_pasut.csv",   # kolom: time, pred_m (opsional, untuk residu)
    # --- Orang C ---
    "ekman": "hasil_C_ekman.nc",                  # var: M_E (m²/s), U10 (m/s)
    "termoklin": "hasil_C_termoklin.nc",          # var: D20 (m)
    "iod": "hasil_C_komposit_iod.csv",            # kolom: year, dmi_jjason, kelompok
    # --- Orang A ---
    "d1": "D1_pasut_benoa_2019_2023.csv",         # kolom: time, sea_level_m
    "datalog": "data_log.csv",
}

VAR = {
    "sst": "sst", "sst_anom": "sst_anom",
    "chl": "log10_chl", "chl_anom": "log10_chl_anom",
    "hu3": "log10_hU3", "hu3_spring": "log10_hU3_spring", "hu3_neap": "log10_hU3_neap",
    "U": "U", "h": "h",
    "ME": "M_E", "ME_peta": "M_peta", "U10": "U10", "D20": "D20",
    "sn_indeks": "indeks", "d1": "sea_level_m", "pred": "pred_m",
    "harm_nama": "Name", "harm_amp": "A",
}

# Ambang front Simpson–Hunter, log10(h/U³) dalam m⁻² s³.
# NILAI SEMENTARA. B wajib menggantinya dengan nilai dari literatur yang dikutip di proposal.
AMBANG_FRONT_BAWAAN = 2.0

PANELS = [
    "1 · Ringkasan untuk nelayan",
    "2 · Peta interaktif",
    "3 · Stasiun & deret waktu",
    "4 · Prediksi vs hasil",
    "5 · Uji klaim",
    "6 · Kalkulator bagaimana jika",
    "7 · Skenario tambahan (H8)",
    "8 · Metode & data",
]

# Warna tetap per zona, supaya satu zona selalu berwarna sama di semua grafik.
WARNA_ZONA = dict(zip(ZONA, ["#257de0", "#f47230", "#00b894", "#f2a600"]))
WARNA_SERI = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
# Skala dua arah untuk anomali: biru (di bawah normal), abu (normal), merah (di atas normal).
DIVERGEN = [[0, "#0f4a96"], [0.25, "#6aabf1"], [0.5, "#efefef"], [0.75, "#f08a8a"], [1, "#a82425"]]
WARNA_DARAT = "#e8e2d2"

# (judul kartu, penjelasan singkat, ikon) untuk beranda
KARTU = [
    ("Ringkasan", "Jawaban singkat dalam bahasa awam.", ":material/sailing:"),
    ("Peta interaktif", "SST, klorofil, mixing, dan Ekman di peta.", ":material/map:"),
    ("Deret waktu", "Pasut Benoa, deret zona, dan spektrum.", ":material/show_chart:"),
    ("Prediksi vs hasil", "Prediksi H3 dibandingkan dengan data.", ":material/rule:"),
    ("Uji klaim", "Apakah kesuburan hanya dari upwelling?", ":material/fact_check:"),
    ("Kalkulator", "Ubah angin dan arus, lihat dampaknya.", ":material/calculate:"),
    ("Skenario H8", "Jawaban untuk skenario tambahan.", ":material/lightbulb:"),
    ("Metode & data", "Cara hitung dan catatan dataset.", ":material/database:"),
]

# Berkas hasil per penanggung jawab, untuk status kelengkapan di beranda
PEMILIK = {
    "A · Data": ["d1", "datalog"],
    "B · Pasut": ["hu3", "harmonik", "sn", "fase", "pred_pasut"],
    "C · Atmosfer": ["ekman", "termoklin", "iod"],
    "D · Satelit": ["sst", "chl", "zona", "spektrum", "varians", "kspn", "kiod"],
}

CSS = """
<style>
.block-container {max-width: 1150px; padding-top: 2.5rem;}
.hero {background: linear-gradient(120deg, #0b2545 0%, #1b64be 70%, #0f8fa0 100%);
       color: #fff; border-radius: 16px; padding: 2.4rem 2.2rem; margin-bottom: 1.4rem;}
.hero h1 {color: #fff; margin: .2rem 0 .6rem 0; padding: 0; font-size: 2.3rem; line-height: 1.2;}
.hero p {color: #dce9f8; margin: 0; max-width: 46rem;}
.hero .kecil {font-size: .8rem; letter-spacing: .08em; text-transform: uppercase; color: #a9cdf5;}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap: .35rem;}
[data-testid="stSidebar"] .stButton button {justify-content: flex-start; padding: .5rem .8rem;
    border: none; border-radius: 10px;}
[data-testid="stSidebar"] .stButton button > div {justify-content: flex-start;}
[data-testid="stSidebar"] .stButton button:hover {background: #15335a; color: #fff;}
[data-testid="stSidebar"] .stButton button[kind="primary"] {background: #1b64be; color: #fff;}
table {width: 100%;}
.kop {border-bottom: 3px solid #1b64be; margin-bottom: 1.2rem; padding-bottom: .3rem;}
.kop > div:first-child {font-size: .75rem; letter-spacing: .08em; text-transform: uppercase; color: #5b6b85;}
.kop h2 {margin: 0; padding: .2rem 0;}
.angka {border: 1px solid #dbe4f0; border-radius: 12px; padding: .8rem 1rem; margin-bottom: .8rem;
        min-height: 6.4rem; background: #fff;}
.angka b {display: block; font-size: 1.7rem; color: #0b2545;}
.angka span {font-size: .82rem; color: #5b6b85;}
.tabel {overflow-x: auto; margin-bottom: .8rem;}
.tabel table {border-collapse: collapse; font-size: .88rem;}
.tabel th, .tabel td {border: none; border-bottom: 1px solid #e3e9f2; padding: .45rem .6rem;
        text-align: left; vertical-align: top;}
.kutipan {border-left: 5px solid #f2a600; background: #f7f9fc; padding: .9rem 1.2rem;
          font-style: italic; font-size: 1.1rem; margin-bottom: 1rem;}
.putusan {background: #b07400; color: #fff; border-radius: 999px; padding: .25rem .9rem;
          font-weight: 700; font-size: .85rem;}
thead tr {background: #e6effa;}
.isi-kartu {min-height: 3.2rem; color: #4a5a73; font-size: .9rem;}
[data-testid="stMetric"] {background: #f2f6fb; border-radius: 12px; padding: .8rem 1rem;}
</style>
"""

BULAN_TIMUR = [6, 7, 8, 9]
BULAN_BARAT = [12, 1, 2]
RHO_UDARA, CD, RHO_AIR, OMEGA = 1.22, 1.3e-3, 1025.0, 7.2921e-5

# =============================================================================
# FUNGSI BANTU: memuat data
# =============================================================================
st.set_page_config(page_title="Selat Bali · Kelompok 2 OSPAN", layout="wide")

DATA_UTAMA = ROOT / "data_derived"
DATA_CONTOH = ROOT / "data_contoh"


def p(key):
    return DATA / FILES[key]


def sesuaikan_nc(nama, ds):
    """Ubah keluaran B/C yang bentuknya berbeda ke nama variabel yang dibaca dashboard."""
    if "log10_hU3_spring_a" in ds:                      # B: metode a (log10 h/U³)
        ds = ds.rename({"log10_hU3_spring_a": "log10_hU3_spring", "log10_hU3_neap_a": "log10_hU3_neap",
                        "depth_m": "h"})
        ds["U"] = (ds["h"] / 10 ** ds["log10_hU3_spring"]) ** (1 / 3)   # arus purnama dari h/U³
        ds["log10_hU3"] = ds["log10_hU3_spring"].assign_attrs(catatan="B tidak menyimpan nilai rata-rata; "
                                                               "dipakai nilai purnama")
        faktor = int(np.ceil(max(ds.sizes["lat"], ds.sizes["lon"]) / 250))
        if faktor > 1:                                     # 900×750 sel terlalu berat untuk peta
            ds = ds.coarsen(lat=faktor, lon=faktor, boundary="trim").mean()
    if "ME_harian" in ds:                                  # C: transpor Ekman per segmen pantai
        ds = xr.Dataset({
            "M_E": ds["ME_harian"].rename(time_harian="time"),
            "U10": ds["U10_harian"].rename(time_harian="time"),
            "M_peta": np.hypot(ds["Mx_klim_JJAS"], ds["My_klim_JJAS"]),
            "M_peta_DJF": np.hypot(ds["Mx_klim_DJF"], ds["My_klim_DJF"]),
        })
    if "D20_klim_JJAS" in ds:                              # C: hanya D20 yang dipetakan
        ds = ds[["D20"]]
    return ds


@st.cache_resource(show_spinner=False)
def _load_nc(path_str, mtime):
    ds = sesuaikan_nc(Path(path_str).name, xr.open_dataset(path_str, engine="h5netcdf").load())
    # rata-rata bulanan bila deret waktunya rapat (mis. ERA5 6-jaman), supaya peta ringan
    if "time" in ds.dims and ds.sizes["time"] > 120:
        # hanya variabel yang punya sumbu waktu; peta klimatologi jangan disalin ke tiap bulan
        berwaktu = [v for v in ds.data_vars if "time" in ds[v].dims]
        lain = [v for v in ds.data_vars if v not in berwaktu]
        ds = xr.merge([ds[berwaktu].resample(time="MS").mean(), ds[lain]])
    return ds


def nc(key):
    f = p(key)
    if not f.exists():
        return None
    return _load_nc(str(f), f.stat().st_mtime)


@st.cache_data(show_spinner=False)
def _load_csv(path_str, mtime):
    df = pd.read_csv(path_str)
    # penyesuai format berkas asli B
    if "indeks_sn_z" in df.columns:
        df = df.rename(columns={"date": "time", "indeks_sn_z": "indeks"})
    if "konstituen" in df.columns and "amplitudo_m" in df.columns:
        df = df.rename(columns={"konstituen": "Name", "amplitudo_m": "A", "fase_g_deg": "g"})
    if "beda_fase_utara_minus_selatan_deg" in df.columns:
        df = df.sort_values("konstituen", key=lambda k: k != "M2")
        df.insert(0, "selisih_fase_deg", df["beda_fase_utara_minus_selatan_deg"])
    for kol in ("time", "date"):
        if kol in df.columns:
            df[kol] = pd.to_datetime(df[kol], utc=True).dt.tz_localize(None)
    return df


def csv(key):
    f = p(key)
    if not f.exists():
        return None
    return _load_csv(str(f), f.stat().st_mtime)


def var(ds, kunci):
    if ds is None:
        return None
    nama = VAR[kunci]
    return ds[nama] if nama in ds.data_vars else None


def teks(nama_file, cadangan="*(belum diisi)*"):
    f = KONTEN / nama_file
    return f.read_text(encoding="utf-8") if f.exists() else cadangan


def menunggu(*keys):
    daftar = ", ".join(f"`{FILES[k]}`" for k in keys)
    st.info(f"Menunggu berkas {daftar} di `{DATA.name}/`.")


def titik_valid(da, lon, lat):
    """Ambil deret/nilai pada sel laut valid terdekat dari (lon, lat)."""
    valid = da.notnull()
    for d in da.dims:
        if d not in ("lat", "lon"):
            valid = valid.any(d)
    lon_g, lat_g = np.meshgrid(da["lon"].values, da["lat"].values)
    jarak = np.hypot((lon_g - lon) * np.cos(np.deg2rad(lat)), lat_g - lat)
    jarak = np.where(valid.transpose("lat", "lon").values, jarak, np.inf)
    if not np.isfinite(jarak).any():
        return None, None
    j, i = np.unravel_index(np.argmin(jarak), jarak.shape)
    return da.isel(lat=j, lon=i), (float(da["lon"][i]), float(da["lat"][j]))


def rata_bulan(da, bulan):
    return da.sel(time=da["time"].dt.month.isin(bulan)).mean("time", skipna=True)


def gaya_peta(fig, judul, tinggi=560):
    fig.update_layout(
        title=judul, height=tinggi, margin=dict(l=10, r=10, t=50, b=10),
        xaxis_title="Bujur (° BT)", yaxis_title="Lintang (°, negatif = LS)",
        legend=dict(orientation="h", yanchor="top", y=-0.12, xanchor="left", x=0),
    )
    fig.update_layout(plot_bgcolor=WARNA_DARAT)
    fig.update_xaxes(showgrid=False, zeroline=False, constrain="domain")
    fig.update_yaxes(scaleanchor="x", scaleratio=1, showgrid=False, zeroline=False,
                     constrain="domain")
    return fig


# =============================================================================
# SIDEBAR + NAVIGASI (panel bisa dibuka lewat ?panel=N; 0 = beranda)
# =============================================================================
st.markdown(CSS, unsafe_allow_html=True)


def pindah(no):
    st.session_state["panel"] = no


if "panel" not in st.session_state:
    qp = str(st.query_params.get("panel", "0"))
    st.session_state["panel"] = int(qp) if qp.isdigit() and int(qp) <= len(PANELS) else 0

st.sidebar.title("Selat Bali")
st.sidebar.caption("Kelompok 2 · OSPAN FITB ITB")
nomor = st.session_state["panel"]
menu = [("Beranda", ":material/home:")] + [(k[0], k[2]) for k in KARTU]
for no, (label, ikon) in enumerate(menu):
    st.sidebar.button(label, key=f"menu{no}", icon=ikon, use_container_width=True,
                      type="primary" if no == nomor else "tertiary",
                      on_click=pindah, args=(no,))
st.query_params["panel"] = str(nomor)

st.sidebar.divider()
with st.sidebar.expander("Pengaturan"):
    ambang = st.number_input(
        "Ambang front log₁₀(h/U³) [m⁻² s³]", value=float(AMBANG_FRONT_BAWAAN), step=0.1,
        help="Nilai kritis Simpson–Hunter. Ganti dengan nilai dari literatur (tanggung jawab B).",
    )
# Data contoh hanya bisa dipilih jika folder data_contoh/ ada. Hapus folder itu sebelum H14.
MODE_CONTOH = DATA_CONTOH.exists() and st.sidebar.toggle("Pakai DATA CONTOH (sintetis)", key="contoh")
DATA = DATA_CONTOH if MODE_CONTOH else DATA_UTAMA
st.sidebar.markdown(f"[Repositori kode & data]({REPO_URL})")

if MODE_CONTOH:
    st.warning("**DATA CONTOH SINTETIS:** angka di layar BUKAN hasil kajian. "
               "Matikan di sidebar dan hapus folder data_contoh/ sebelum H14.",
               icon=":material/warning:")


def tombol_ke(panel_no, label=None):
    st.button(label or f"Buka panel {panel_no} →", key=f"ke{panel_no}_{label}",
              on_click=pindah, args=(panel_no,))


# =============================================================================
# KOMPONEN GRAFIK yang dipakai di beberapa panel
# =============================================================================
def grafik_spektrum(df, variabel, zona_list=None, tinggi=420):
    d = df[df["variabel"] == variabel]
    if zona_list:
        d = d[d["zona"].isin(zona_list)]
    fig = go.Figure()
    for z, g in d.groupby("zona"):
        g = g.sort_values("periode_hari")
        fig.add_trace(go.Scatter(x=g["periode_hari"], y=g["daya"], mode="lines", name=z,
                                 line=dict(color=WARNA_ZONA.get(z), width=2)))
        if "ambang95" in g and g["ambang95"].notna().any():
            fig.add_trace(go.Scatter(x=g["periode_hari"], y=g["ambang95"], mode="lines",
                                     line=dict(dash="dot", width=1, color=WARNA_ZONA.get(z)), name=f"{z} · 95%",
                                     showlegend=False))
    for per, lab in [(14.77, "14,8 hari"), (182.6, "semi-tahunan"), (365.25, "tahunan")]:
        # anotasi di sumbu log ditulis dalam log10(x); vline dengan annotation_text merusak rentang sumbu
        fig.add_vline(x=per, line_dash="dash", line_color="gray")
        fig.add_annotation(x=np.log10(per), y=1, yref="paper", text=lab,
                           showarrow=False, yanchor="bottom")
    fig.update_xaxes(type="log", title="Periode (hari)")
    fig.update_yaxes(type="log", title="Daya spektral")
    # ruang atas lebih lega supaya label garis tidak tertimpa toolbar plotly
    fig.update_layout(height=tinggi, margin=dict(l=10, r=10, t=60, b=10),
                      legend=dict(orientation="h"))
    return fig


def grafik_komposit(df, variabel, judul, tinggi=380):
    d = df[df["variabel"] == variabel].copy()
    if "n" in d.columns:
        d["label"] = d["kelompok"].astype(str) + " (n=" + d["n"].astype(str) + ")"
    else:
        d["label"] = d["kelompok"].astype(str)
    fig = go.Figure()
    for i, (lab, g) in enumerate(d.groupby("label")):
        fig.add_trace(go.Bar(x=g["zona"], y=g["rata2"], name=lab,
                             marker_color=WARNA_SERI[i % len(WARNA_SERI)]))
    fig.update_layout(barmode="group", title=judul, height=tinggi,
                      margin=dict(l=10, r=10, t=50, b=10), legend=dict(orientation="h"))
    fig.add_hline(y=0, line_color="black", line_width=1)
    return fig


def grafik_varians(df, variabel, tinggi=380):
    d = df[df["variabel"] == variabel]
    fig = go.Figure()
    for i, (pita, g) in enumerate(d.groupby("pita")):
        fig.add_trace(go.Bar(x=g["zona"], y=g["persen"], name=str(pita),
                             marker_color=WARNA_SERI[i % len(WARNA_SERI)]))
    fig.update_layout(barmode="group", height=tinggi, yaxis_title="% varians total",
                      margin=dict(l=10, r=10, t=30, b=10), legend=dict(orientation="h"))
    return fig


def lag_korelasi(x, y, maks=15):
    """r(L) = korelasi x(t) dengan y(t+L). L positif: y tertinggal L hari dari x."""
    hasil = []
    for L in range(-maks, maks + 1):
        hasil.append((L, x.corr(y.shift(-L))))
    return pd.DataFrame(hasil, columns=["lag_hari", "r"])


def indeks_sn_harian():
    sn = csv("sn")
    if sn is None or VAR["sn_indeks"] not in sn.columns:
        return None
    s = sn.set_index("time")[VAR["sn_indeks"]].resample("D").mean()
    return (s - s.mean()) / s.std()


# =============================================================================
# BERANDA
# =============================================================================
def beranda():
    st.markdown(
        '<div class="hero"><div class="kecil">Kelompok 2 · OSPAN FITB ITB</div>'
        '<h1>Selat Bali: upwelling, mixing pasut, atau keduanya?</h1>'
        '<p>Menelusuri dari mana kesuburan perairan lemuru berasal, '
        'memakai data pasut, satelit, dan angin.</p></div>',
        unsafe_allow_html=True,
    )
    for awal in range(0, len(KARTU), 4):
        for kolom, no in zip(st.columns(4), range(awal + 1, awal + 5)):
            judul, isi, ikon = KARTU[no - 1]
            with kolom.container(border=True):
                st.markdown(f"##### {ikon} {judul}")
                st.markdown(f'<div class="isi-kartu">{isi}</div>', unsafe_allow_html=True)
                st.button("Buka", key=f"kartu{no}", on_click=pindah, args=(no,),
                          use_container_width=True)

    st.subheader("Kelengkapan berkas hasil")
    for kolom, (nama, keys) in zip(st.columns(len(PEMILIK)), PEMILIK.items()):
        ada = sum(p(k).exists() for k in keys)
        kolom.metric(nama, f"{ada} / {len(keys)}")
        kolom.progress(ada / len(keys))
    st.caption(f"Dihitung dari isi folder `{DATA.name}/`. Ini hanya memeriksa keberadaan berkas, "
               "bukan kebenaran isinya.")


# =============================================================================
# KOMPONEN TAMPILAN
# =============================================================================
def kepala(judul):
    st.markdown('<div class="kop"><div>OSPAN · Kelompok 2 · Selat Bali · 2019–2023</div>'
                f'<h2>{judul}</h2></div>', unsafe_allow_html=True)


def tabel_html(df):
    st.markdown('<div class="tabel">' + df.to_html(index=False, border=0, na_rep="…") + "</div>",
                unsafe_allow_html=True)


def angka_id(x, desimal=1, tanda=False):
    """Format angka gaya Indonesia; None bila datanya belum ada."""
    if x is None or not np.isfinite(x):
        return None
    return f"{x:{'+' if tanda else ''}.{desimal}f}".replace(".", ",")


def beda_musim(key, vkey, zona):
    """Rata-rata musim timur dikurangi musim barat pada satu titik zona."""
    da = var(nc(key), vkey)
    if da is None:
        return None
    s, _ = titik_valid(da, *ZONA[zona])
    if s is None:
        return None
    return float(rata_bulan(s, BULAN_TIMUR) - rata_bulan(s, BULAN_BARAT))


def var_sst(vr):
    return "sst" if "sst" in set(vr["variabel"]) else "sst_anom"


def porsi_varians(zona, pita):
    vr = csv("varians")
    if vr is None:
        return None
    variabel = var_sst(vr)
    d = vr[(vr["zona"] == zona) & (vr["variabel"] == variabel)
           & vr["pita"].astype(str).str.contains(pita, regex=False)]
    return float(d["persen"].iloc[0]) if len(d) else None


def angka_kunci():
    """Angka yang dipakai di Ringkasan dan Uji klaim, semuanya dihitung dari berkas hasil."""
    dchl = beda_musim("chl", "chl", "selatan (mulut)")
    return {
        "dsst": angka_id(beda_musim("sst", "sst", "selatan (mulut)"), 1, tanda=True),
        "chl_kali": angka_id(None if dchl is None else 10 ** dchl),
        "me": angka_id(nilai_data().get("P1", (None,))[0]),
        "var14_utara": angka_id(porsi_varians("utara (sempit)", "14"), 0),
        "var14_laut": angka_id(porsi_varians("laut terbuka", "14"), 0),
        "varmusim_utara": angka_id(porsi_varians("utara (sempit)", "musiman"), 0),
    }


def isi_angka(teks_md, nilai):
    for k, v in nilai.items():
        teks_md = teks_md.replace("{" + k + "}", v if v is not None else "…")
    return teks_md


def deret_zona(da, zona):
    s, _ = titik_valid(da, *ZONA[zona])
    return None if s is None else s.to_series()


# =============================================================================
# PANEL 1 — Ringkasan: narasi di kiri, angka kunci dan grafik di kanan
# =============================================================================
def panel_1():
    kepala("Kapan nelayan lemuru sebaiknya melaut?")
    n = angka_kunci()
    kiri, kanan = st.columns([1.1, 1], gap="large")
    with kiri:
        isi = teks("ringkasan.md")
        st.markdown(isi_angka(isi, n))
        jumlah = len(re.sub(r"[#*_>`\-\[\]\(\)|:]", " ", isi).split())
        if jumlah > 300:
            st.warning(f"Ringkasan {jumlah} kata. Batas tugas ≤ 300 kata.")
        else:
            st.caption(f"{jumlah} kata (batas 300).")
    with kanan:
        kartu = [
            (n["dsst"], " °C", "SST musim timur dibanding musim barat, mulut selatan"),
            (n["chl_kali"], "×", "klorofil musim timur dibanding musim barat, mulut selatan"),
            (n["me"], " m²/s", "transpor Ekman rata-rata Juni–September"),
            (n["var14_utara"], " %", "variasi SST yang mengikuti purnama–perbani, bagian sempit"),
        ]
        for awal in (0, 2):
            for kolom, (v, satuan, ket) in zip(st.columns(2), kartu[awal:awal + 2]):
                kolom.markdown(
                    f'<div class="angka"><b>{v + satuan if v is not None else "—"}</b>'
                    f"<span>{ket}</span></div>", unsafe_allow_html=True)
        da = var(nc("sst"), "sst")
        if da is None:
            menunggu("sst")
        else:
            fig = go.Figure()
            for z in ("utara (sempit)", "laut terbuka"):
                s = deret_zona(da, z)
                if s is not None:
                    fig.add_trace(go.Scatter(x=s.index, y=s, name=z,
                                             line=dict(color=WARNA_ZONA[z], width=2)))
                    if z == "laut terbuka":
                        klim = s.groupby(s.index.month).transform("mean")
                        fig.add_trace(go.Scatter(x=s.index, y=klim, name="rata-rata bulanan (laut terbuka)",
                                                 line=dict(color="#8a94a6", width=1.5, dash="dash")))
            fig.update_layout(title="SST bulanan: selat sempit vs laut terbuka (°C)", height=340,
                              margin=dict(l=10, r=10, t=40, b=10), legend=dict(orientation="h"))
            st.plotly_chart(fig, use_container_width=True)


# =============================================================================
# PANEL 2 — Peta: peta di kiri, pengatur di kanan, dua grafik di bawah
# =============================================================================
LAYER = {
    "Suhu permukaan laut, SST (°C)": ("sst", "sst", "°C", "Thermal", False),
    "Anomali SST (°C)": ("sst", "sst_anom", "°C", DIVERGEN, True),
    "Klorofil-a, log₁₀ (mg m⁻³)": ("chl", "chl", "log₁₀ mg m⁻³", "algae", False),
    "Anomali log₁₀ klorofil-a": ("chl", "chl_anom", "log₁₀ mg m⁻³", DIVERGEN, True),
    "Indeks mixing log₁₀(h/U³)": ("hu3", "hu3", "log₁₀ m⁻² s³", "Viridis_r", False),
    "Transpor Ekman |M| (rata-rata musim)": ("ekman", "ME_peta", "m² s⁻¹", "Blues", False),
    "Kedalaman termoklin D20": ("termoklin", "D20", "m", "Blues", False),
}
NAMA_BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


@st.cache_data(show_spinner="Menyiapkan peta…")
def data_lapisan(folder, cap_waktu):
    """Siapkan gambar tiap lapisan yang berkasnya sudah ada."""
    hasil = []
    for nama, (key, vkey, satuan, warna, simetris) in LAYER.items():
        da = var(nc(key), vkey)
        if da is None:
            continue
        da = da.transpose(..., "lat", "lon").sortby("lat").sortby("lon")
        v = da.values
        if not np.isfinite(v).any():
            continue
        if simetris:
            vmax = float(np.nanpercentile(np.abs(v), 98))
            vmin = -vmax
        else:
            vmin, vmax = (float(x) for x in np.nanpercentile(v, [1, 99]))
        lut = pl.tabel_warna(warna)
        item = {"nama": nama, "satuan": satuan, "bulan": [],
                "vmin": angka_id(vmin, 2), "vtengah": angka_id((vmin + vmax) / 2, 2),
                "vmax": angka_id(vmax, 2),
                "warna": ["rgb(%d,%d,%d)" % tuple(lut[i]) for i in range(0, 256, 17)]}
        if "time" in da.dims:
            item["bulan"] = [pd.Timestamp(t).strftime("%Y-%m") for t in da["time"].values]
            item["gambar"] = [pl.gambar(v[i], lut, vmin, vmax) for i in range(len(v))]
            rata = {"timur": rata_bulan(da, BULAN_TIMUR), "barat": rata_bulan(da, BULAN_BARAT),
                    "semua": da.mean("time", skipna=True)}
            item["rata"] = {k: pl.gambar(x.values, lut, vmin, vmax) for k, x in rata.items()}
        else:
            item["tetap"] = pl.gambar(v, lut, vmin, vmax)
            barat = nc(key)[da.name + "_DJF"] if da.name + "_DJF" in nc(key) else None
            if barat is not None:                       # peta musiman tanpa deret bulanan
                b = barat.transpose("lat", "lon").sortby("lat").sortby("lon").values
                vmax = float(np.nanpercentile(np.concatenate([v.ravel(), b.ravel()]), 99))
                vmin = float(np.nanpercentile(np.concatenate([v.ravel(), b.ravel()]), 1))
                item.update(vmin=angka_id(vmin, 2), vtengah=angka_id((vmin + vmax) / 2, 2),
                            vmax=angka_id(vmax, 2),
                            rata={"timur": pl.gambar(v, lut, vmin, vmax), "barat": pl.gambar(b, lut, vmin, vmax)})
        lon, lat = da["lon"].values, da["lat"].values
        dx, dy = (lon[1] - lon[0]) / 2, (lat[1] - lat[0]) / 2
        item["batas"] = [[float(lat[0] - dy), float(lon[0] - dx)], [float(lat[-1] + dy), float(lon[-1] + dx)]]
        if "time" in da.dims:
            item["kosong"] = [i for i in range(len(v)) if not np.isfinite(v[i]).any()]
        hasil.append(item)
    return hasil


def data_front():
    hu, hasil = nc("hu3"), []
    for vk, putus, nm in [("hu3", None, "front rata-rata"), ("hu3_spring", "8 6", "front purnama"),
                          ("hu3_neap", "2 6", "front perbani")]:
        h = var(hu, vk)
        if vk == "hu3" and h is not None and "catatan" in h.attrs:
            continue
        if h is not None:
            h = h.transpose("lat", "lon")
            hasil.append({"nama": nm, "putus": putus,
                          "seg": pl.garis_kontur(h.values, h["lon"].values, h["lat"].values, ambang)})
    return hasil


def panel_2():
    kepala("Peta")
    cap = tuple(p(k).stat().st_mtime if p(k).exists() else 0 for k in ("sst", "chl", "hu3", "ekman",
                                                                    "termoklin"))
    lapisan = data_lapisan(str(DATA), cap)
    if not lapisan:
        st.info(f"Peta dasar sudah tampil. Warna data muncul setelah berkas hasil ada di `{DATA.name}/` "
                "(atau nyalakan DATA CONTOH di sidebar).")
    titik = [{"nama": n, "lon": x, "lat": y, "warna": WARNA_ZONA[n], "stasiun": False}
             for n, (x, y) in ZONA.items()]
    titik.append({"nama": "Benoa (stasiun pasut)", "lon": BENOA[0], "lat": BENOA[1], "stasiun": True})
    components.html(pl.html_peta({"lapisan": lapisan, "front": data_front(),
                                  "titik": titik}), height=630, scrolling=True)

    g1, g2 = st.columns(2)
    with g1:
        st.markdown("**Siklus musiman SST tiap zona (°C)**")
        da = var(nc("sst"), "sst")
        if da is None:
            menunggu("sst")
        else:
            fig = go.Figure()
            for z in ZONA:
                x = deret_zona(da, z)
                if x is not None:
                    x = x.groupby(x.index.month).mean()
                    fig.add_trace(go.Scatter(x=[NAMA_BULAN[m - 1] for m in x.index], y=x, name=z,
                                             mode="lines+markers", line=dict(color=WARNA_ZONA[z], width=2)))
            fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h"))
            st.plotly_chart(fig, use_container_width=True)
    with g2:
        st.markdown("**Mixing pasut tiap zona: purnama vs perbani**")
        hu = nc("hu3")
        if var(hu, "hu3_spring") is None:
            menunggu("hu3")
        else:
            fig = go.Figure()
            for vk, nm, warna in [("hu3_spring", "purnama", "#257de0"), ("hu3_neap", "perbani", "#f47230")]:
                h = var(hu, vk)
                if h is not None:
                    nilai = [titik_valid(h, *ZONA[z])[0] for z in ZONA]
                    fig.add_trace(go.Bar(x=list(ZONA), name=nm, marker_color=warna,
                                         y=[None if n is None else float(n) for n in nilai]))
            fig.add_hline(y=ambang, line_color="black", annotation_text="ambang front")
            fig.update_layout(height=320, yaxis_title="log₁₀(h/U³)",
                              margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h"))
            st.plotly_chart(fig, use_container_width=True)


# =============================================================================
# PANEL 3 — Stasiun: klik titik di peta, deret waktunya muncul di samping
# =============================================================================
BENOA = (115.21, -8.745)
STASIUN = ["Benoa (pasut)"] + list(ZONA)


def filter_godin(s):
    """Filter Godin 24-24-25 jam untuk data per jam: membuang sinyal pasut harian & tengah-harian."""
    return s.rolling(24, center=True).mean().rolling(24, center=True).mean() \
            .rolling(25, center=True).mean()


def peta_titik():
    titik = {"Benoa (pasut)": BENOA, **ZONA}
    fig = go.Figure(go.Scattermap(
        lon=[v[0] for v in titik.values()], lat=[v[1] for v in titik.values()],
        mode="markers", customdata=list(titik), text=list(titik),
        hovertemplate="%{customdata}<extra></extra>", showlegend=False,
        marker=dict(size=16, color=["#f47230"] + [WARNA_ZONA[z] for z in ZONA])))
    fig.update_layout(
        height=520, margin=dict(l=0, r=0, t=0, b=0),
        map=dict(style="white-bg", center=dict(lon=114.75, lat=-8.8), zoom=7.4,
                 layers=[dict(below="traces", sourcetype="raster", source=[u],
                              sourceattribution="Basemap © Esri, GEBCO, NOAA")
                         for u in (pl.UBIN_DASAR, pl.UBIN_NAMA)]))
    return fig


def detail_benoa():
    d1 = csv("d1")
    if d1 is None:
        menunggu("d1")
    else:
        s = d1.set_index("time")[VAR["d1"]].sort_index().resample("h").mean()
        st.caption(f"Benoa · {s.index.min():%Y-%m-%d} s/d {s.index.max():%Y-%m-%d} · "
                   f"data hilang {s.isna().mean() * 100:.1f}%")
        t0, t1 = s.index.min().date(), s.index.max().date()
        rentang = st.slider("Rentang waktu", min_value=t0, max_value=t1,
                            value=(t0, min(t1, (pd.Timestamp(t0) + pd.Timedelta(days=60)).date())))
        pot = s.loc[str(rentang[0]):str(rentang[1])]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=pot.index, y=pot, name="mentah", line=dict(width=1)))
        pr = csv("pred_pasut")
        if pr is not None and VAR["pred"] in pr.columns:
            pred = pr.set_index("time")[VAR["pred"]].resample("h").mean()
            fig.add_trace(go.Scatter(x=pot.index, y=pred.reindex(pot.index),
                                     name="prediksi pasut", line=dict(width=1)))
            fig.add_trace(go.Scatter(x=pot.index, y=(s - pred).reindex(pot.index), name="residu"))
        fig.add_trace(go.Scatter(x=pot.index, y=filter_godin(s).reindex(pot.index),
                                 name="terfilter (Godin)", line=dict(width=2)))
        fig.update_layout(height=360, yaxis_title="Muka laut (m)",
                          margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h"))
        st.plotly_chart(fig, use_container_width=True)

    hm = csv("harmonik")
    if hm is None:
        menunggu("harmonik")
        return
    st.markdown("**Konstanta harmonik (UTide)**")
    st.dataframe(hm, use_container_width=True, hide_index=True)
    try:
        a = hm.set_index(VAR["harm_nama"])[VAR["harm_amp"]]
        F = (a["K1"] + a["O1"]) / (a["M2"] + a["S2"])
        jenis = ("semidiurnal" if F < 0.25 else "campuran, dominan semidiurnal"
                 if F < 1.5 else "campuran, dominan diurnal" if F < 3 else "diurnal")
        st.metric("Bilangan Formzahl F = (K1+O1)/(M2+S2)", f"{F:.2f}", jenis)
    except KeyError:
        st.caption("Kolom M2/S2/K1/O1 tidak ditemukan untuk menghitung Formzahl.")


def detail_zona(nama):
    z = csv("zona")
    if z is None:
        menunggu("zona")
        return
    kol = [c for c in z.columns if c not in ("time", "zona")]
    v = st.selectbox("Variabel", kol)
    g = z[z["zona"] == nama].set_index("time")[v].sort_index()
    halus = st.checkbox("Haluskan 5 hari", value=True)
    if halus:
        g = g.rolling(5, center=True, min_periods=2).mean()
    sn = indeks_sn_harian()
    baris = 1 if sn is None else 2
    fig = make_subplots(rows=baris, cols=1, shared_xaxes=True, vertical_spacing=0.06,
                        row_heights=[1.0] if baris == 1 else [0.72, 0.28])
    fig.add_trace(go.Scatter(x=g.index, y=g, name=nama, line=dict(color=WARNA_ZONA[nama], width=1.5),
                             connectgaps=False), row=1, col=1)
    if sn is not None:
        fig.add_trace(go.Scatter(x=sn.index, y=sn, name="purnama–perbani (std)",
                                 line=dict(color="#666666", width=1)), row=2, col=1)
    fig.update_layout(height=380, margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h"))
    st.plotly_chart(fig, use_container_width=True)

    sp = csv("spektrum")
    if sp is not None and v in set(sp["variabel"]):
        st.markdown("**Spektrum** (garis titik = ambang 95%)")
        st.plotly_chart(grafik_spektrum(sp, v, [nama], 300), use_container_width=True)
    if sn is not None:
        st.markdown("**Lag-korelasi dengan purnama–perbani** (lag positif = respons setelahnya)")
        y = z[z["zona"] == nama].set_index("time")[v].sort_index().resample("D").mean()
        lk = lag_korelasi(sn, y.reindex(sn.index), 15)
        fl = go.Figure(go.Scatter(x=lk["lag_hari"], y=lk["r"], mode="lines+markers",
                                  line=dict(color=WARNA_ZONA[nama], width=2)))
        fl.add_hline(y=0, line_color="black", line_width=1)
        fl.update_layout(height=260, xaxis_title="Lag (hari)", yaxis_title="r",
                         margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fl, use_container_width=True)


def panel_3():
    kepala("Stasiun & deret waktu")
    kiri, kanan = st.columns([2, 3], gap="large")
    with kiri:
        klik = st.plotly_chart(peta_titik(), use_container_width=True, on_select="rerun",
                               selection_mode="points", key="peta_stasiun")
        st.caption("Jingga = stasiun pasut Benoa · titik lain = zona analisis satelit, dari utara ke "
                   "selatan. Klik titik di peta.")
        try:
            dipilih = klik["selection"]["points"][0]["customdata"]
            dipilih = dipilih[0] if isinstance(dipilih, (list, tuple)) else dipilih
        except (KeyError, IndexError, TypeError):
            dipilih = None
        if dipilih in STASIUN and dipilih != st.session_state.get("klik_terakhir"):
            st.session_state["titik"] = dipilih
            st.session_state["klik_terakhir"] = dipilih
    with kanan:
        nama = st.selectbox("Titik", STASIUN, key="titik")
        if nama == STASIUN[0]:
            detail_benoa()
        else:
            detail_zona(nama)


# =============================================================================
# PANEL 4 — Prediksi vs hasil
# =============================================================================
def nilai_data():
    """Hitung nilai data untuk tiap prediksi dari berkas hasil. Kembalikan dict kode -> (nilai, catatan)."""
    out = {}

    me = var(nc("ekman"), "ME")
    if me is not None:
        v = float(rata_bulan(me, BULAN_TIMUR).mean(skipna=True))
        tempat = "dua segmen pantai selatan Jawa Timur dan Bali" if "segmen" in me.dims else "seluruh sel valid"
        out["P1"] = (abs(v), f"rata-rata Jun–Sep {tempat}; tanda asli {v:+.2f}")

    hu = nc("hu3")
    h = var(hu, "hu3")
    if h is not None:
        for kode, zona in [("P2a", "utara (sempit)"), ("P2b", "selatan (mulut)")]:
            nilai, ko = titik_valid(h, *ZONA[zona])
            if nilai is not None:
                cat = f"sel valid terdekat {ko[0]:.3f}° BT, {ko[1]:.3f}°"
                if "catatan" in h.attrs:
                    cat += "; nilai saat purnama (B tidak menyimpan nilai rata-rata)"
                out[kode] = (float(nilai), cat)
    hs, hn = var(hu, "hu3_spring"), var(hu, "hu3_neap")
    if hs is not None and hn is not None:
        out["P3"] = (float((hn - hs).mean(skipna=True)), "rata-rata (neap − spring) seluruh sel")

    fa = csv("fase")
    if fa is not None and "selisih_fase_deg" in fa.columns:
        out["P4"] = (float(fa["selisih_fase_deg"].iloc[0]), f"dari {FILES['fase']}")
        if {"amp_utara_cm", "amp_selatan_cm"} <= set(fa.columns):
            m2 = fa.iloc[0]
            out["P4b"] = (float(m2["amp_utara_cm"] / m2["amp_selatan_cm"]),
                          f"amplitudo M₂ FES2014 utara {angka_id(m2['amp_utara_cm'] / 100, 2)} m ÷ "
                          f"selatan {angka_id(m2['amp_selatan_cm'] / 100, 2)} m, dari {FILES['fase']}")

    ki = csv("kiod")
    if ki is not None:
        for kode, vv in [("P5a", "sst_anom"), ("P5b", "log10_chl_anom")]:
            d = ki[(ki["variabel"] == vv)]
            pos = d[d["kelompok"] == "positif"]["rata2"].mean()
            neg = d[d["kelompok"] == "negatif"]["rata2"].mean()
            if np.isfinite(pos) and np.isfinite(neg):
                out[kode] = (float(pos - neg), "IOD+ (2019, 2023) − IOD− (2022), rata-rata Jun–Nov "
                             "semua zona. 2022 memakai kelas acuan BoM (2022); menurut ambang DMI C, 2022 netral")
            elif np.isfinite(pos):
                net = d[d["kelompok"] == "netral"]["rata2"].mean()
                if np.isfinite(net):
                    out[kode] = (float(pos - net), "IOD+ − netral, rata-rata semua zona; tidak ada "
                                 "tahun IOD− 2019–2023 menurut hasil C (2022 netral)")
    return out


def panel_4():
    kepala("Prediksi vs hasil")
    f = KONTEN / "prediksi_H3.csv"
    if not f.exists():
        st.warning("Berkas konten/prediksi_H3.csv belum ada.")
        return
    st.markdown("Prediksi dari proposal H3 dikunci sebelum data diolah. Nilai data dihitung otomatis "
                "dari berkas hasil saat halaman dibuka.")
    nd = nilai_data()
    baris = []
    for _, r in pd.read_csv(f).iterrows():
        nilai, cat = nd.get(r["kode"], (None, "menunggu berkas hasil"))
        lo = r["min"] if pd.notna(r["min"]) else -np.inf
        hi = r["max"] if pd.notna(r["max"]) else np.inf
        if nilai is None or not np.isfinite(nilai):
            data, selisih = "…", "…"
        elif pd.isna(r["min"]) and pd.isna(r["max"]):     # tidak diprediksi di H3
            data, selisih = angka_id(nilai, 2), "–"
        else:
            data = angka_id(nilai, 2)
            selisih = "sesuai" if lo <= nilai <= hi else angka_id(
                nilai - hi if nilai > hi else nilai - lo, 2, tanda=True)
        catatan = r["penjelasan"] if pd.notna(r.get("penjelasan")) else ""
        baris.append({"Besaran": r["besaran"], "Prediksi H3": r["prediksi_teks"], "Dari data": data,
                      "Selisih": selisih, "Satuan": r["satuan"],
                      "Penjelasan": f"{catatan} Cara hitung: {cat}.".strip()})
    tabel_html(pd.DataFrame(baris))
    st.caption("Selisih dihitung terhadap rentang prediksi. Penjelasan tim ditulis di "
               "konten/prediksi_H3.csv, kolom penjelasan.")


# =============================================================================
# PANEL 5 — Uji klaim: kutipan, putusan, tiga bukti, dua grafik
# =============================================================================
def panel_5():
    kepala("Uji klaim")
    st.markdown('<div class="kutipan">“Kesuburan Selat Bali hanya berasal dari upwelling Samudra '
                'Hindia yang masuk ke selat.”</div>', unsafe_allow_html=True)
    n = angka_kunci()
    pembuka, *bagian = re.split(r"^## ", isi_angka(teks("klaim.md"), n), flags=re.M)
    putusan = "BELUM DIPUTUSKAN"
    m = re.search(r"^PUTUSAN:\s*(.+)$", pembuka, flags=re.M)
    if m:
        if not m.group(1).startswith("("):
            putusan = m.group(1).strip()
        pembuka = pembuka.replace(m.group(0), "")
    st.markdown(f'<span class="putusan">{putusan}</span>', unsafe_allow_html=True)
    st.markdown(pembuka.strip())

    tujuan = [(3, "→ lihat spektrum"), (2, "→ buka peta front"), (4, "→ lihat prediksi")]
    for kolom, b, (no, label) in zip(st.columns(3), bagian, tujuan):
        judul, _, badan = b.partition("\n")
        with kolom.container(border=True):
            st.markdown(f"**{judul.strip()}**")
            st.markdown(badan.strip())
            tombol_ke(no, label)

    g1, g2 = st.columns(2)
    with g1:
        st.markdown("**Porsi varians SST: musiman vs purnama–perbani**")
        vr = csv("varians")
        if vr is None:
            menunggu("varians")
        else:
            st.plotly_chart(grafik_varians(vr, var_sst(vr), 340), use_container_width=True)
    with g2:
        st.markdown("**Anomali SST saat purnama vs perbani (°C)**")
        ks = csv("kspn")
        if ks is None:
            menunggu("kspn")
        else:
            st.plotly_chart(grafik_komposit(ks, "sst_anom", "", 340), use_container_width=True)
    ki = csv("kiod")
    if ki is not None:
        with st.expander("Komposit tahun IOD"):
            for kolom, v in zip(st.columns(2), sorted(ki["variabel"].unique())):
                kolom.plotly_chart(grafik_komposit(ki, v, v, 320), use_container_width=True)
            st.caption("Jumlah tahun per kelompok kecil (2019–2023), hasilnya bersifat indikatif.")


# =============================================================================
# PANEL 6 — Bagaimana jika
# =============================================================================
def bawaan_dari_data():
    """Nilai bawaan kalkulator diambil dari data lokasi. Jika belum ada, pakai nilai tengah proposal."""
    b, sumber = {}, {}
    u10 = var(nc("ekman"), "U10")
    if u10 is not None:
        b["U10"] = float(rata_bulan(u10, BULAN_TIMUR).mean(skipna=True))
        sumber["U10"] = "rata-rata U10 Jun–Sep (hasil C)"
    hu = nc("hu3")
    for k in ("h", "U"):
        da = var(hu, k)
        if da is not None:
            v, _ = titik_valid(da, *ZONA["utara (sempit)"])
            if v is not None:
                b[k] = float(v)
                sumber[k] = f"{k} di zona utara (hasil B)"
    hm = csv("harmonik")
    if hm is not None:
        try:
            a = hm.set_index(VAR["harm_nama"])[VAR["harm_amp"]]
            b["r"] = float(a["S2"] / a["M2"])
            sumber["r"] = "S2/M2 stasiun Benoa (hasil B)"
        except KeyError:
            pass
    cadangan = {"U10": (6.0, "nilai tengah proposal P1"), "h": (40.0, "nilai tengah proposal P2"),
                "U": (1.25, "nilai tengah proposal P2"), "r": (0.45, "nilai contoh, belum dari data")}
    for k, (v, s) in cadangan.items():
        if k not in b or not np.isfinite(b[k]):
            b[k], sumber[k] = v, s + " (data belum tersedia)"
    batas = {"U10": (0.0, 15.0), "h": (5.0, 300.0), "U": (0.05, 3.0), "r": (0.0, 0.9)}
    for k, (lo, hi) in batas.items():
        b[k] = float(np.clip(b[k], lo, hi))
    return b, sumber


def hitung(u10, lat, h, u_sp, r):
    f = 2 * OMEGA * np.sin(np.deg2rad(lat))
    tau = RHO_UDARA * CD * u10 ** 2
    u_np = u_sp * (1 - r) / (1 + r)
    return {"f": f, "tau": tau, "me": tau / (RHO_AIR * f), "u_np": u_np,
            "log_sp": np.log10(h / u_sp ** 3),
            "log_np": np.log10(h / u_np ** 3) if u_np > 0 else np.inf}


def status_air(x):
    return "teraduk" if x < ambang else "berlapis"


def panel_6():
    kepala("Bagaimana jika")
    b, sumber = bawaan_dari_data()
    kiri, kanan = st.columns(2)
    with kiri.container(border=True):
        st.markdown("**A. Angin musim timur di pantai selatan**")
        u10 = st.slider("Kecepatan angin sejajar pantai U₁₀ (m/s)", 0.0, 15.0, float(round(b["U10"], 1)), 0.1)
        lat = st.slider("Lintang (° LS)", 2.0, 15.0, 8.5, 0.1)
        x = hitung(u10, lat, b["h"], b["U"], b["r"])
        tabel_html(pd.DataFrame({
            "Hasil": ["Parameter Coriolis |f|", "Tegangan angin τ", "Transpor Ekman M_E",
                      "Per 100 km garis pantai"],
            "Nilai": [f"{x['f']:.2e} s⁻¹", f"{x['tau']:.3f} N/m²", f"{x['me']:.2f} m²/s",
                      f"{x['me'] * 1e5 / 1e6:.2f} Sv menjauhi pantai"]}))
        uu = np.linspace(0, 15, 100)
        fig = go.Figure(go.Scatter(x=uu, y=RHO_UDARA * CD * uu ** 2 / (RHO_AIR * x["f"]), showlegend=False))
        fig.add_vline(x=u10, line_color="gray", line_dash="dot")
        fig.update_layout(height=280, xaxis_title="U₁₀ (m/s)", yaxis_title="M_E (m²/s)",
                          margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig, use_container_width=True)
    with kanan.container(border=True):
        st.markdown("**B. Arus pasut di selat sempit**")
        h = st.slider("Kedalaman h (m)", 5.0, 300.0, float(round(b["h"], 0)), 1.0)
        u_sp = st.slider("Arus saat purnama (m/s)", 0.05, 3.0, float(round(b["U"], 2)), 0.01)
        r = st.slider("Rasio amplitudo S2/M2", 0.0, 0.9, float(round(b["r"], 2)), 0.01)
        x2 = hitung(u10, lat, h, u_sp, r)
        tabel_html(pd.DataFrame({
            "Hasil": ["Arus saat perbani", "log₁₀(h/U³) purnama", "log₁₀(h/U³) perbani",
                      "Kedalaman front (purnama / perbani)"],
            "Nilai": [f"{x2['u_np']:.2f} m/s", f"{x2['log_sp']:.2f} ({status_air(x2['log_sp'])})",
                      f"{x2['log_np']:.2f} ({status_air(x2['log_np'])})",
                      f"{10 ** ambang * u_sp ** 3:.0f} m / {10 ** ambang * x2['u_np'] ** 3:.0f} m"]}))
        hh = np.linspace(5, 300, 200)
        fig = go.Figure(go.Scatter(x=hh, y=np.log10(hh / u_sp ** 3), name="purnama"))
        if x2["u_np"] > 0:
            fig.add_trace(go.Scatter(x=hh, y=np.log10(hh / x2["u_np"] ** 3), name="perbani",
                                     line=dict(dash="dash")))
        fig.add_hline(y=ambang, line_color="black", annotation_text="ambang front")
        fig.add_vline(x=h, line_color="gray", line_dash="dot")
        fig.update_layout(height=280, xaxis_title="h (m)", yaxis_title="log₁₀(h/U³)",
                          margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h"))
        st.plotly_chart(fig, use_container_width=True)
    st.caption("Nilai bawaan: " + "; ".join(f"{k} = {sumber[k]}" for k in ("U10", "h", "U", "r")) + ".")
    st.latex(r"\tau=\rho_a C_D U_{10}^2,\quad M_E=\frac{\tau}{\rho_w|f|},\quad "
             r"U_{neap}=U_{spring}\frac{1-r}{1+r}")


# =============================================================================
# PANEL 7 — Skenario H8: kondisi sekarang vs skenario, berdampingan
# =============================================================================
def panel_7():
    kepala("Skenario H8")
    # Dosen tidak membagikan skenario H8 untuk Kelompok 2: panel sengaja dikosongkan.
    # Bila nanti ada skenario, isi konten/skenario_H8.md dan aktifkan _panel_7_pembanding().
    isi = teks("skenario_H8.md").strip()
    if isi:
        st.markdown(isi)


def _panel_7_pembanding():
    b, _ = bawaan_dari_data()
    st.markdown("#### Bandingkan kondisi sekarang dengan skenario")
    c1, c2 = st.columns(2)
    angin = c1.slider("Perubahan angin pada skenario (%)", -50, 50, 0, 5)
    arus = c2.slider("Perubahan arus pasut pada skenario (%)", -50, 50, 0, 5)
    dasar = hitung(b["U10"], 8.5, b["h"], b["U"], b["r"])
    baru = hitung(b["U10"] * (1 + angin / 100), 8.5, b["h"], b["U"] * (1 + arus / 100), b["r"])
    baris = [("Angin U₁₀ (m/s)", b["U10"], b["U10"] * (1 + angin / 100)),
             ("Arus pasut purnama (m/s)", b["U"], b["U"] * (1 + arus / 100)),
             ("Transpor Ekman (m²/s)", dasar["me"], baru["me"]),
             ("log₁₀(h/U³) purnama", dasar["log_sp"], baru["log_sp"]),
             ("log₁₀(h/U³) perbani", dasar["log_np"], baru["log_np"])]
    kiri, kanan = st.columns([1.2, 1])
    with kiri:
        tabel_html(pd.DataFrame([{"Besaran": n, "Sekarang": angka_id(a, 2), "Skenario": angka_id(s, 2)}
                                 for n, a, s in baris]))
    with kanan:
        fig = go.Figure()
        for nama, x, warna in [("sekarang", dasar, "#257de0"), ("skenario", baru, "#f47230")]:
            fig.add_trace(go.Bar(x=["purnama", "perbani"], y=[x["log_sp"], x["log_np"]],
                                 name=nama, marker_color=warna))
        fig.add_hline(y=ambang, line_color="black", annotation_text="ambang front")
        fig.update_layout(height=280, barmode="group", yaxis_title="log₁₀(h/U³)",
                          margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h"))
        st.plotly_chart(fig, use_container_width=True)
    tombol_ke(6, "Atur nilai lain di Bagaimana jika")


# =============================================================================
# PANEL 8 — Metode & data
# =============================================================================
def panel_8():
    kepala("Metode & data")
    st.markdown("#### Dataset")
    dl = csv("datalog")
    if dl is None:
        menunggu("datalog")
    else:
        tabel_html(dl)
    st.markdown(teks("metode.md"))
    with st.expander(f"Berkas yang dibaca dashboard ({DATA.name}/)"):
        if DATA.exists():
            inv = [{"berkas": f.name, "ukuran (MB)": round(f.stat().st_size / 1e6, 2),
                    "diubah": pd.Timestamp(f.stat().st_mtime, unit="s").strftime("%Y-%m-%d %H:%M")}
                   for f in sorted(DATA.iterdir()) if f.is_file()]
            st.dataframe(pd.DataFrame(inv), use_container_width=True, hide_index=True)
            besar = [r["berkas"] for r in inv if r["ukuran (MB)"] > 50]
            if besar:
                st.warning("Berkas > 50 MB (sebaiknya diperkecil): " + ", ".join(besar))
    st.markdown(f"Repositori: [{REPO_URL}]({REPO_URL})")


# =============================================================================
# JALANKAN PANEL TERPILIH
# =============================================================================
[beranda, panel_1, panel_2, panel_3, panel_4, panel_5, panel_6, panel_7, panel_8][nomor]()
if nomor:
    st.divider()
    st.caption(f"Data turunan dibaca dari `{DATA.name}/`; angka hasil tidak diketik tangan di kode.")
