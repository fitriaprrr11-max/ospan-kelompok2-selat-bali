"""
buat_data_contoh.py — membuat DATA SINTETIS di data_contoh/ untuk mencoba tampilan dashboard
sebelum hasil asli tersedia.

PERINGATAN: angka di sini palsu (dibangkitkan acak). Jangan dipakai di laporan.
Hapus folder data_contoh/ sebelum H14 agar tidak ikut dinilai.

Jalankan dari root repo:  python scripts/buat_data_contoh.py
"""
from pathlib import Path
import numpy as np
import pandas as pd
import xarray as xr

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data_contoh"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(0)

lon = np.round(np.arange(113.5, 116.0001, 0.04), 3)
lat = np.round(np.arange(-10.5, -7.4999, 0.04), 3)
LON, LAT = np.meshgrid(lon, lat)
# "daratan" kasar: Jawa di barat-utara, Bali di timur-utara, selat di antaranya
darat = ((LAT > -8.75) & (LON < 114.38 + (LAT + 8.1) * -0.35)) | \
        ((LAT > -8.85) & (LON > 114.47 + (-8.1 - LAT) * 0.25) & (LON < 115.7))
bulan = pd.date_range("2019-01-01", "2023-12-01", freq="MS")
musim = np.cos(2 * np.pi * (bulan.month.values - 8) / 12)  # minimum SST ~Agustus

# --- SST & klorofil bulanan ---
jarak_selatan = np.clip((-8.3 - LAT) / 2.0, 0, 1)
sst = 28.5 + 1.8 * musim[:, None, None] * (0.5 + jarak_selatan) - 0.0 \
      + 0.3 * rng.standard_normal((len(bulan),) + LON.shape)
sst = np.where(darat, np.nan, sst)
clim = pd.DataFrame(sst.reshape(len(bulan), -1)).groupby(bulan.month).transform("mean").values
sst_anom = sst - clim.reshape(sst.shape)
logchl = -0.5 - 0.6 * musim[:, None, None] + 0.2 * rng.standard_normal(sst.shape)
logchl = np.where(darat, np.nan, logchl)
climc = pd.DataFrame(logchl.reshape(len(bulan), -1)).groupby(bulan.month).transform("mean").values
dims = ("time", "lat", "lon")
xr.Dataset({"sst": (dims, sst.astype("float32")), "sst_anom": (dims, sst_anom.astype("float32"))},
           coords=dict(time=bulan, lat=lat, lon=lon)).to_netcdf(OUT / "hasil_D_sst_bulanan.nc",
                                                                 engine="h5netcdf")
xr.Dataset({"log10_chl": (dims, logchl.astype("float32")),
            "log10_chl_anom": (dims, (logchl - climc.reshape(sst.shape)).astype("float32"))},
           coords=dict(time=bulan, lat=lat, lon=lon)).to_netcdf(OUT / "hasil_D_chl_bulanan.nc",
                                                                engine="h5netcdf")

# --- h/U³ (B) ---
h = np.where(darat, np.nan, 20 + 400 * np.clip((-8.1 - LAT) / 1.5, 0, 1) ** 1.5)
U = np.where(darat, np.nan, 0.15 + 1.3 * np.exp(-((LAT + 8.2) / 0.25) ** 2))
r = 0.45
Usp, Unp = U, U * (1 - r) / (1 + r)
xr.Dataset({
    "log10_hU3": (("lat", "lon"), np.log10(h / U ** 3)),
    "log10_hU3_spring": (("lat", "lon"), np.log10(h / Usp ** 3)),
    "log10_hU3_neap": (("lat", "lon"), np.log10(h / Unp ** 3)),
    "U": (("lat", "lon"), U), "h": (("lat", "lon"), h),
}, coords=dict(lat=lat, lon=lon)).to_netcdf(OUT / "hasil_B_mixing_hU3.nc", engine="h5netcdf")

pd.DataFrame({"Name": ["M2", "S2", "K1", "O1"], "A": [0.62, 0.28, 0.25, 0.13],
              "g": [280.0, 330.0, 230.0, 210.0]}).to_csv(OUT / "hasil_B_harmonik.csv", index=False)
pd.DataFrame({"selisih_fase_deg": [18.0]}).to_csv(OUT / "hasil_B_fase_M2.csv", index=False)

# --- Muka laut Benoa per jam + prediksi pasut ---
t = pd.date_range("2019-01-01", "2023-12-31 23:00", freq="h")
jam = (t - t[0]).total_seconds().values / 3600
pred = (0.62 * np.cos(2 * np.pi * jam / 12.4206) + 0.28 * np.cos(2 * np.pi * jam / 12.0)
        + 0.25 * np.cos(2 * np.pi * jam / 23.9345) + 0.13 * np.cos(2 * np.pi * jam / 25.8193))
obs = pred + 0.08 * np.sin(2 * np.pi * jam / (24 * 365.25)) + 0.03 * rng.standard_normal(len(t))
obs[5000:5300] = np.nan
pd.DataFrame({"time": t, "sea_level_m": obs}).to_csv(OUT / "D1_pasut_benoa_2019_2023.csv", index=False)
pd.DataFrame({"time": t, "pred_m": pred}).to_csv(OUT / "hasil_B_prediksi_pasut.csv", index=False)
hari = pd.date_range("2019-01-01", "2023-12-31", freq="D")
d = (hari - hari[0]).days.values
indeks_sn = 0.62 + 0.28 * np.cos(2 * np.pi * d / 14.765)
pd.DataFrame({"time": hari, "indeks": indeks_sn}).to_csv(OUT / "hasil_B_spring_neap.csv", index=False)

# --- Ekman (C) bulanan ---
f = 2 * 7.2921e-5 * np.sin(np.deg2rad(np.abs(LAT)))
U10 = 4 + 2.5 * np.clip(musim, 0, None)[:, None, None] + 0.5 * rng.standard_normal((len(bulan),) + LON.shape)
ME = 1.22 * 1.3e-3 * U10 ** 2 / (1025 * f)
ME = np.where(darat | (LAT > -8.6), np.nan, ME)
xr.Dataset({"M_E": (dims, ME.astype("float32")), "U10": (dims, U10.astype("float32"))},
           coords=dict(time=bulan, lat=lat, lon=lon)).to_netcdf(OUT / "hasil_C_ekman.nc", engine="h5netcdf")
pd.DataFrame({"year": [2019, 2020, 2021, 2022, 2023], "dmi_jjason": [1.2, 0.1, -0.3, -0.9, 1.0],
              "kelompok": ["positif", "netral", "netral", "negatif", "positif"]}) \
    .to_csv(OUT / "hasil_C_komposit_iod.csv", index=False)

# --- Deret harian per zona, spektrum, varians, komposit (D) ---
zona = ["utara (sempit)", "tengah", "selatan (mulut)", "laut terbuka"]
kuat_pasut = [0.5, 0.3, 0.15, 0.02]
baris = []
for z, k in zip(zona, kuat_pasut):
    s_an = -k * (indeks_sn - indeks_sn.mean()) / indeks_sn.std() + 0.3 * rng.standard_normal(len(hari))
    c_an = k * 0.3 * (indeks_sn - indeks_sn.mean()) / indeks_sn.std() + 0.15 * rng.standard_normal(len(hari))
    c_an[rng.random(len(hari)) < 0.6] = np.nan  # celah awan
    baris.append(pd.DataFrame({"time": hari, "zona": z, "sst_anom": s_an, "log10_chl_anom": c_an}))
pd.concat(baris).to_csv(OUT / "hasil_D_zona_harian.csv", index=False)

per = np.logspace(np.log10(4), np.log10(800), 300)
sp = []
for z, k in zip(zona, kuat_pasut):
    for v in ["sst_anom", "log10_chl_anom"]:
        merah = 0.02 * per ** 0.8
        puncak = 3 * k * np.exp(-((per - 14.77) / 0.6) ** 2) + 1.5 * np.exp(-((per - 365) / 40) ** 2)
        sp.append(pd.DataFrame({"zona": z, "variabel": v, "periode_hari": per,
                                "daya": merah + puncak, "ambang95": merah * 2.5}))
pd.concat(sp).to_csv(OUT / "hasil_D_spektrum.csv", index=False)

vr = []
for z, k in zip(zona, kuat_pasut):
    for v in ["sst_anom", "log10_chl_anom"]:
        for pita, nilai in [("~14,8 hari", 40 * k), ("musiman", 45), ("antartahun", 10)]:
            vr.append({"zona": z, "variabel": v, "pita": pita, "persen": nilai})
pd.DataFrame(vr).to_csv(OUT / "hasil_D_varians.csv", index=False)

ks, ki = [], []
for z, k in zip(zona, kuat_pasut):
    ks += [{"zona": z, "variabel": "sst_anom", "kelompok": "spring", "rata2": -k, "n": 61},
           {"zona": z, "variabel": "sst_anom", "kelompok": "neap", "rata2": k, "n": 61}]
    for v, a in [("sst_anom", -0.6), ("log10_chl_anom", 0.15)]:
        ki += [{"zona": z, "variabel": v, "kelompok": "positif", "rata2": a, "n": 2},
               {"zona": z, "variabel": v, "kelompok": "negatif", "rata2": -a * 0.7, "n": 1}]
pd.DataFrame(ks).to_csv(OUT / "hasil_D_komposit_spring_neap.csv", index=False)
pd.DataFrame(ki).to_csv(OUT / "hasil_D_komposit_iod.csv", index=False)

pd.DataFrame({"kode": ["D4"], "produk": ["CONTOH"], "versi": ["-"], "domain": ["-"],
              "periode": ["-"], "tanggal_unduh": ["-"]}).to_csv(OUT / "data_log.csv", index=False)
print("Data contoh dibuat di", OUT)
