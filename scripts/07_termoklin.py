import os, sys, glob, warnings
import numpy as np, pandas as pd, xarray as xr
import matplotlib.pyplot as plt
warnings.filterwarnings("ignore")

cands = glob.glob("/content/drive/MyDrive/**/Proyek_Kelompok2", recursive=True)
BASE = os.environ.get("BASE") or ((cands[0].rstrip("/") + "/") if cands else "/content/drive/MyDrive/Proyek_Kelompok2/")
RAW, DER, FIG = (os.path.join(BASE, d) for d in ("data_raw", "data_derived", "figures"))
os.makedirs(DER, exist_ok=True); os.makedirs(FIG, exist_ok=True)

def find_file(patterns):
    if isinstance(patterns, str): patterns = [patterns]
    found = []
    for pr, d in enumerate((DER, RAW, BASE)):
        if not os.path.isdir(d): continue
        for pat in patterns:
            for p in glob.glob(os.path.join(d, pat)):
                bn = os.path.basename(p).lower()
                if "musiman" in bn or "hasil_" in bn: continue
                found.append((pr, len(bn), p))
    if not found: raise FileNotFoundError(f"Tidak ada berkas cocok {patterns}")
    found.sort(); print("Berkas dipakai:", found[0][2]); return found[0][2]

def open_nc(path):
    try: ds = xr.open_dataset(path, engine="h5netcdf")
    except Exception: ds = xr.open_dataset(path)
    ren = {a: b for a, b in {"valid_time": "time", "latitude": "lat", "longitude": "lon", "nav_lat": "lat", "nav_lon": "lon"}.items() if a in ds.dims or a in ds.coords}
    if ren: ds = ds.rename(ren)
    for c in ("time", "lat", "lon", "depth"):
        if c in ds.dims: ds = ds.sortby(c)
    return ds

def inspect(ds, nama):
    print(f"\n=== {nama} ===")
    print("dims:", dict(ds.sizes), "| koordinat:", list(ds.coords))
    for v in ds.data_vars:
        a = ds[v]
        print(f"  {v}{a.dims} units={a.attrs.get('units')} min={float(a.min()):.4g} max={float(a.max()):.4g} NaN={int(a.isnull().sum())}")

def save_nc(ds, path):
    try: ds.to_netcdf(path, engine="h5netcdf")
    except Exception: ds.to_netcdf(path)

def sel_box(da, lon, lat):
    b = da.sel(lon=slice(min(lon), max(lon)), lat=slice(min(lat), max(lat)))
    if b.sizes["lat"] < 1 or b.sizes["lon"] < 1:
        b = da.sel(lon=[float(np.mean(lon))], lat=[float(np.mean(lat))], method="nearest")
    return b

THR = 20.0
ZMIN_GRAD = 10.0
BOX_LAUT = dict(lon=(114.0, 115.5), lat=(-10.2, -9.2))
KAT = {0: "D20 valid (interpolasi linear antar-level)", 1: "permukaan sudah < 20 C", 2: "seluruh kolom >= 20 C (isoterm lebih dalam dari data)",
       3: "data kosong (daratan/di luar mask)", 4: "profil tidak lengkap/NaN di tengah kolom"}

g = open_nc(find_file(["D6_glorys_3d_2019_2023*.nc", "*D6*glorys*.nc"])); inspect(g, "D6 GLORYS")
assert "thetao" in g, f"thetao tidak ada: {list(g.data_vars)}"
T = g["thetao"].transpose("time", "depth", "lat", "lon")
z = T.depth.values.astype(float)
assert z.min() >= 0 and np.all(np.diff(z) > 0), "depth harus positif ke bawah dan naik"
print(f"Kedalaman level: {z.min():.1f}..{z.max():.1f} m ({len(z)} level)")

def d20_chunk(Tv):
    fin = np.isfinite(Tv); allnan = ~fin.any(axis=1)
    below = fin & (Tv < THR); above = fin & (Tv >= THR)
    cross = below[:, 1:] & above[:, :-1]
    has = cross.any(axis=1); k = cross.argmax(axis=1) + 1
    T0 = np.take_along_axis(Tv, (k - 1)[:, None], 1)[:, 0]; T1 = np.take_along_axis(Tv, k[:, None], 1)[:, 0]
    z0, z1 = z[k - 1], z[k]
    D = z0 + (T0 - THR) * (z1 - z0) / (T0 - T1)
    surf_cold = below[:, 0]
    allwarm = fin.all(axis=1) & (Tv >= THR).all(axis=1)
    kat = np.full(D.shape, 4, dtype=np.int8)
    kat[allwarm] = 2; kat[has & ~surf_cold] = 0; kat[surf_cold] = 1; kat[allnan] = 3
    D = np.where(kat == 0, D, np.nan)
    dTdz = np.gradient(np.where(fin, Tv, np.nan), z, axis=1)
    dTdz = np.where((z >= ZMIN_GRAD)[None, :, None, None], dTdz, np.nan)
    fill = np.where(np.isfinite(dTdz), dTdz, np.inf)
    kg = fill.argmin(axis=1); okg = np.isfinite(np.take_along_axis(fill, kg[:, None], 1)[:, 0]) & (np.take_along_axis(fill, kg[:, None], 1)[:, 0] < 0)
    Dg = np.where(okg, z[kg], np.nan)
    Gmax = np.where(okg, np.take_along_axis(fill, kg[:, None], 1)[:, 0], np.nan)
    return D.astype("f4"), Dg.astype("f4"), Gmax.astype("f4"), kat

nt = T.sizes["time"]; D20, DG, GM, KT = [], [], [], []
for i in range(0, nt, 120):
    r = d20_chunk(T.isel(time=slice(i, i + 120)).values.astype("f4"))
    for lst, x in zip((D20, DG, GM, KT), r): lst.append(x)
coords = dict(time=T.time, lat=T.lat, lon=T.lon)
D20 = xr.DataArray(np.concatenate(D20), dims=("time", "lat", "lon"), coords=coords, name="D20", attrs=dict(units="m", long_name="kedalaman isoterm 20 C"))
DG = xr.DataArray(np.concatenate(DG), dims=("time", "lat", "lon"), coords=coords, name="Dgrad", attrs=dict(units="m", long_name="kedalaman gradien suhu vertikal maksimum"))
GM = xr.DataArray(np.concatenate(GM), dims=("time", "lat", "lon"), coords=coords, name="Gmax", attrs=dict(units="C/m"))
KT = xr.DataArray(np.concatenate(KT), dims=("time", "lat", "lon"), coords=coords, name="kategori_D20", attrs=dict(keterangan=str(KAT)))

print("\n=== Cakupan D20 (jumlah titik sel x waktu) ===")
tot = KT.size
for kk, nm in KAT.items():
    n = int((KT == kk).sum()); print(f"  [{kk}] {nm}: {n} ({100*n/tot:.1f}%)")
print("Metode interpolasi: D20 = z0 + (T0-20)(z1-z0)/(T0-T1). Titik kategori 1-4 dibiarkan NaN.")

bx = lambda x: sel_box(x, BOX_LAUT["lon"], BOX_LAUT["lat"]).mean(["lat", "lon"], skipna=True)
d20_box = bx(D20); dg_box = bx(DG)
n_valid = sel_box((KT == 0).astype(float), BOX_LAUT["lon"], BOX_LAUT["lat"]).mean(["lat", "lon"])
print(f"Kotak laut terbuka {BOX_LAUT}: D20 rata-rata {float(d20_box.mean()):.1f} m, fraksi D20 valid {float(n_valid.mean()):.2f}")
bln = d20_box.groupby("time.month").mean()
print("Klimatologi bulanan D20 (m):", dict(zip(bln.month.values.tolist(), bln.values.round(1).tolist())))
jj = d20_box.sel(time=d20_box.time.dt.month.isin([6, 7, 8, 9])).groupby("time.year").mean()
jjg = dg_box.sel(time=dg_box.time.dt.month.isin([6, 7, 8, 9])).groupby("time.year").mean()
print("D20 rata-rata JJAS per tahun (m):", dict(zip(jj.year.values.tolist(), jj.values.round(1).tolist())))
print("Dgrad rata-rata JJAS per tahun (m):", dict(zip(jjg.year.values.tolist(), jjg.values.round(1).tolist())))

out = xr.Dataset(dict(D20=D20, Dgrad=DG, Gmax=GM, kategori_D20=KT))
out["D20_box"] = d20_box; out["Dgrad_box"] = dg_box
out["D20_box_JJAS"] = jj.rename(year="tahun"); out["Dgrad_box_JJAS"] = jjg.rename(year="tahun")
out["D20_klim_JJAS"] = D20.sel(time=D20.time.dt.month.isin([6, 7, 8, 9])).mean("time")
out["D20_klim_DJF"] = D20.sel(time=D20.time.dt.month.isin([12, 1, 2])).mean("time")
out.attrs.update(judul="Hasil Orang C: termoklin GLORYS", sumber="D6 GLORYS thetao")
save_nc(out, os.path.join(DER, "hasil_C_termoklin.nc"))
print("Tersimpan:", os.path.join(DER, "hasil_C_termoklin.nc"))

fig, ax = plt.subplots(1, 3, figsize=(17, 4.2))
ax[0].plot(d20_box.time, d20_box, lw=.8, label="D20"); ax[0].plot(dg_box.time, dg_box, lw=.8, label="gradien maks"); ax[0].invert_yaxis()
ax[0].set(title="kedalaman termoklin, kotak laut terbuka", ylabel="m"); ax[0].legend()
ax[1].bar(bln.month, bln.values); ax[1].invert_yaxis(); ax[1].set(title="klimatologi bulanan D20 (m)", xlabel="bulan")
im = ax[2].pcolormesh(out.D20_klim_JJAS.lon, out.D20_klim_JJAS.lat, out.D20_klim_JJAS, shading="auto", cmap="viridis_r"); plt.colorbar(im, ax=ax[2])
ax[2].set(title="D20 rata-rata JJAS (m)"); plt.tight_layout(); plt.savefig(os.path.join(FIG, "C_termoklin.png"), dpi=150); plt.show()
