import os, glob, sys, warnings
import numpy as np, pandas as pd, xarray as xr
warnings.filterwarnings("ignore")

def _resolve_base():
    env_b = os.environ.get("BASE")
    if env_b and os.path.isdir(env_b):
        return env_b.rstrip("/") + "/"
    cands = glob.glob("/content/drive/MyDrive/**/Proyek_Kelompok2", recursive=True)
    if cands:
        return cands[0].rstrip("/") + "/"
    return "/content/drive/MyDrive/Proyek_Kelompok2/"

BASE = _resolve_base()
RAW, DER, FIG = (os.path.join(BASE, d) for d in ("data_raw", "data_derived", "figures"))
os.makedirs(DER, exist_ok=True); os.makedirs(FIG, exist_ok=True)

# konstanta fisis (sesuai panduan)
RHO_A, RHO_W, CD, OMEGA = 1.22, 1025.0, 1.3e-3, 7.2921e-5

def find_file(patterns):
    if isinstance(patterns, str):
        patterns = [patterns]
    found = []
    for pr, d in enumerate((DER, RAW, BASE)):
        if not os.path.isdir(d):
            continue
        for pat in patterns:
            for p in glob.glob(os.path.join(d, pat)):
                bn = os.path.basename(p).lower()
                if "musiman" in bn or "hasil_" in bn:
                    continue
                found.append((pr, len(bn), p))
    if not found:
        raise FileNotFoundError(f"Tidak ada berkas cocok {patterns} di {DER} maupun {RAW}")
    found.sort()
    print("Berkas dipakai:", found[0][2])
    return found[0][2]

def open_nc(path):
    try:
        ds = xr.open_dataset(path, engine="h5netcdf")
    except Exception as e:
        print("PERINGATAN: h5netcdf gagal (", e, "); memakai engine netcdf4/default")
        ds = xr.open_dataset(path)
    ren = {a: b for a, b in {"valid_time": "time", "latitude": "lat", "longitude": "lon", "nav_lat": "lat", "nav_lon": "lon"}.items()
           if a in ds.dims or a in ds.coords}
    if ren:
        print("Ganti nama koordinat:", ren); ds = ds.rename(ren)
    if "expver" in ds.dims:
        ds = ds.sel(expver=1).combine_first(ds.sel(expver=5))
    ds = ds.drop_vars([v for v in ("number", "expver") if v in ds.coords], errors="ignore")
    for c in ("time", "lat", "lon", "depth"):
        if c in ds.dims:
            ds = ds.sortby(c)
    return ds

def inspect(ds, nama):
    print(f"\n=== {nama} ===")
    print("dims:", dict(ds.sizes), "| koordinat:", list(ds.coords))
    for c in ds.coords:
        if ds[c].size > 1 and np.issubdtype(ds[c].dtype, np.number):
            print(f"  {c}: {float(ds[c].min()):.5g} .. {float(ds[c].max()):.5g}")
    if "time" in ds.coords:
        print("  waktu:", str(ds.time.values[0])[:19], "..", str(ds.time.values[-1])[:19], "| n =", ds.sizes["time"])
    for v in ds.data_vars:
        a = ds[v]
        print(f"  {v}{a.dims} units={a.attrs.get('units')} min={float(a.min()):.4g} max={float(a.max()):.4g} NaN={int(a.isnull().sum())}")

def save_nc(ds, path):
    try:
        ds.to_netcdf(path, engine="h5netcdf")
    except Exception as e:
        print("PERINGATAN: simpan dengan h5netcdf gagal (", e, "); pakai engine default")
        ds.to_netcdf(path)

def sel_box(da, lon, lat):
    b = da.sel(lon=slice(min(lon), max(lon)), lat=slice(min(lat), max(lat)))
    if b.sizes["lat"] < 1 or b.sizes["lon"] < 1:
        print("PERINGATAN: kotak", lon, lat, "kosong; dipakai sel terdekat")
        b = da.sel(lon=[float(np.mean(lon))], lat=[float(np.mean(lat))], method="nearest")
    return b
