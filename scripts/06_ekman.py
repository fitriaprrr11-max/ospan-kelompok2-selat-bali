import os, sys, calendar
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import matplotlib.pyplot as plt

P1 = (1.8, 3.5)                       # prediksi proposal P1 untuk M_E musim timur (m2/s)
SEGMEN = {
    "JawaTimur_selatan": dict(lon=(113.8, 114.45), lat=(-9.0, -8.0)),
    "Bali_selatan":      dict(lon=(114.6, 115.35), lat=(-9.0, -8.0)),
}
OFF_NEAR, OFF_FAR = 0.25, 1.25        # kotak angin: 0,25-1,25 derajat di sebelah laut dari pantai

# ---------------- 1. baca dan inspeksi (otomatis mendeteksi D7_era5_wind_2019_2023_raw.nc & D8_etopo2022*.nc) ----------------
wind = open_nc(find_file(["D7_era5_wind_2019_2023*.nc", "*D7*wind*2019*2023*.nc"])); inspect(wind, "D7 angin ERA5")
bat = open_nc(find_file(["D8_batimetri_selat_bali*.nc", "D8_etopo2022*.nc", "*D8*.nc"])); inspect(bat, "D8 batimetri")

for v in ("u10", "v10"): assert v in wind, f"variabel {v} tidak ada: {list(wind.data_vars)}"
assert "time" in wind.dims, "D7 tidak punya dimensi waktu (jangan pakai versi musiman)"

# Tangani nama variabel batimetri (depth / elevation / z) dan pastikan positif ke bawah
bvar = "depth" if "depth" in bat.data_vars else ("elevation" if "elevation" in bat.data_vars else list(bat.data_vars)[0])
depth = bat[bvar].astype("float64")
if float(depth.median(skipna=True)) < 0:
    print(f"Konversi tanda variabel '{bvar}' (negatif di laut) menjadi positif ke bawah")
    depth = -depth

sp = np.hypot(wind.u10, wind.v10)
print(f"\nKecepatan angin: min {float(sp.min()):.2f}, rata-rata {float(sp.mean()):.2f}, maks {float(sp.max()):.2f} m/s")
assert float(sp.max()) < 40, "Kecepatan > 40 m/s: periksa satuan/data"
dts = pd.Series(wind.time.values).diff().dropna()
print("Selang waktu D7:", dict(dts.value_counts().head(3)))

# ---------------- 2. tegangan angin ----------------
u, v = wind.u10, wind.v10
U = np.hypot(u, v)
tx = RHO_A * CD * U * u                # N/m2, + ke timur
ty = RHO_A * CD * U * v                # N/m2, + ke utara
tmag = RHO_A * CD * U**2               # |tau|
f = 2 * OMEGA * np.sin(np.deg2rad(wind.lat))          # s-1, per sel; lat negatif -> f negatif (BBS)
assert float(np.abs(f).min()) > 1e-6, "f hampir nol di domain"
Mx = ty / (RHO_W * f)                  # transpor Ekman vektor, m2/s: M = (tau x k)/(rho f)
My = -tx / (RHO_W * f)

# ---------------- 3. orientasi pantai terbuka dari D8 ----------------
def orientasi(win):
    d = depth.sel(lon=slice(*win["lon"]), lat=slice(*win["lat"]))
    land = ~(d > 0)
    pts = []
    for j in range(d.sizes["lon"]):
        col = land.isel(lon=j).values
        if col.any(): pts.append((float(d.lon[j]), float(d.lat.values[col].min())))
    pts = np.array(pts)
    assert len(pts) >= 5, "pantai tidak terdeteksi di jendela ini"
    b = np.floor(pts[:, 0] / 0.05)
    pm = np.array([[pts[b == k, 0].mean(), np.median(pts[b == k, 1])] for k in np.unique(b)])
    slope, icpt = np.polyfit(pm[:, 0], pm[:, 1], 1)
    lon0 = float(pm[:, 0].mean()); lat0 = icpt + slope * lon0
    az_coast = np.degrees(np.arctan2(np.cos(np.deg2rad(lat0)) * 1.0, slope)) % 360
    ok = []
    for az in ((az_coast + 90) % 360, (az_coast - 90) % 360):
        lo = lon0 + 0.3 * np.sin(np.deg2rad(az)) / np.cos(np.deg2rad(lat0)); la = lat0 + 0.3 * np.cos(np.deg2rad(az))
        dep = float(depth.sel(lon=lo, lat=la, method="nearest"))
        if np.isfinite(dep) and dep > 0: ok.append(az)
    if not ok:
        print("PERINGATAN: sisi laut tidak terdeteksi, dipakai 180 derajat"); az_off = 180.0
    else:
        az_off = min(ok, key=lambda a_: np.cos(np.deg2rad(a_)))
    lat_ends = [icpt + slope * w for w in win["lon"]]
    return dict(az_off=az_off, az_coast=az_coast, lat_pantai_min=min(lat_ends), pts=pm, icpt=icpt, slope=slope, lon0=lon0, lat0=lat0)

print("\n=== Orientasi pantai terbuka (dari D8) ===")
ORI = {}
for k, win in SEGMEN.items():
    o = orientasi(win); ORI[k] = o
    print(f"{k}: azimut arah laut lepas = {o['az_off']:.1f} deg (dari utara, searah jarum jam); azimut garis pantai = {o['az_coast']:.1f} deg; kemiringan = {o['slope']:.3f} derajat lintang/derajat bujur")
print("Konvensi: n = (sin a, cos a) menunjuk ke laut lepas. Arah sejajar pantai t = (cos a, -sin a): "
      "angin searah t membuat transpor Ekman (di BBS = ke kiri angin) menuju n. tau_sejajar = tau . t; positif = upwelling.")

# ---------------- 4. transpor Ekman per segmen ----------------
def musim_tahun(idx):
    m = idx.month; y = idx.year
    s = np.where(np.isin(m, [6, 7, 8, 9]), "JJAS", np.where(np.isin(m, [12, 1, 2]), "DJF", ""))
    return s, np.where(m == 12, y + 1, y)

daily, rows, BOX = {}, [], {}
for k, o in ORI.items():
    a = np.deg2rad(o["az_off"]); win = SEGMEN[k]
    box = dict(lon=win["lon"], lat=(o["lat_pantai_min"] - OFF_FAR, o["lat_pantai_min"] - OFF_NEAR)); BOX[k] = box
    tau_al = tx * np.cos(a) - ty * np.sin(a)
    ME = tau_al / (RHO_W * np.abs(f))
    Mn = Mx * np.sin(a) + My * np.cos(a)
    print(f"{k}: uji konsistensi |M_E - M.n| maks = {float(np.abs(ME - Mn).max()):.2e} m2/s (harus ~0)")
    bm = lambda x: sel_box(x, box["lon"], box["lat"]).mean(["lat", "lon"]).resample(time="1D").mean()
    daily[k] = dict(ME=bm(ME), U=bm(U), tmag=bm(tmag), tau_al=bm(tau_al))
    print(f"   kotak angin: lon {box['lon']}, lat ({box['lat'][0]:.2f}, {box['lat'][1]:.2f}); sel ERA5 = {sel_box(U, box['lon'], box['lat']).isel(time=0).size}")

    df = pd.DataFrame({n: daily[k][n].to_series() for n in ("ME", "U", "tmag", "tau_al")})
    s, yy = musim_tahun(df.index); df["musim"], df["tahun"] = s, yy
    for (ms, yr), g in df[df.musim != ""].groupby(["musim", "tahun"]):
        exp = 122 if ms == "JJAS" else 90 + calendar.isleap(int(yr))
        rows.append(dict(segmen=k, musim=ms, tahun=int(yr), n_hari=len(g), lengkap=len(g) >= 0.95 * exp,
                         U10_ms=g.U.mean(), tau_Nm2=g.tmag.mean(), tau_sejajar_Nm2=g.tau_al.mean(), ME_m2s=g.ME.mean()))
TAB = pd.DataFrame(rows)
TAB.loc[~TAB.lengkap, ["U10_ms", "tau_Nm2", "tau_sejajar_Nm2", "ME_m2s"]] = np.nan
print("\n=== Tabel musiman (baris tidak lengkap dikosongkan: DJF 2019 butuh Des 2018, DJF 2024 butuh Jan-Feb 2024) ===")
print(TAB.round(4).to_string(index=False))

# ---------------- 5. uji fisis: angin tenggara -> transpor Ekman ke selatan ----------------
print("\n=== Uji fisis musim timur (JJAS) ===")
for k, o in ORI.items():
    box = BOX[k]; m = wind.time.dt.month.isin([6, 7, 8, 9])
    um = float(sel_box(u.sel(time=m), box["lon"], box["lat"]).mean()); vm = float(sel_box(v.sel(time=m), box["lon"], box["lat"]).mean())
    mxm = float(sel_box(Mx.sel(time=m), box["lon"], box["lat"]).mean()); mym = float(sel_box(My.sel(time=m), box["lon"], box["lat"]).mean())
    dir_from = np.degrees(np.arctan2(-um, -vm)) % 360
    dir_M = np.degrees(np.arctan2(mxm, mym)) % 360
    mn = mxm * np.sin(np.deg2rad(o["az_off"])) + mym * np.cos(np.deg2rad(o["az_off"]))
    print(f"{k}: angin rata-rata u={um:.2f}, v={vm:.2f} m/s, berasal dari {dir_from:.0f} deg; transpor Ekman menuju {dir_M:.0f} deg, komponen ke laut lepas = {mn:.2f} m2/s")
    print("   ->", "LULUS: angin dari tenggara dan transpor menjauhi pantai (selatan)" if (90 <= dir_from <= 180 and mn > 0 and mym < 0) else "TIDAK SESUAI harapan tenggara/selatan: periksa orientasi pantai, tanda f, dan kotak")

# ---------------- 6. bandingkan prediksi P1 ----------------
print(f"\n=== M_E musim timur (JJAS) vs prediksi P1 {P1} m2/s ===")
tj = TAB[(TAB.musim == "JJAS")]
for k, g in tj.groupby("segmen"):
    print(f"{k}: per tahun {dict(zip(g.tahun, g.ME_m2s.round(2)))} | rata-rata {g.ME_m2s.mean():.2f} +- {g.ME_m2s.std():.2f} m2/s ->",
          "dalam rentang P1" if P1[0] <= g.ME_m2s.mean() <= P1[1] else "DI LUAR rentang P1 (jelaskan penyebab, jangan menyetel hasil)")
tb = TAB[(TAB.musim == "DJF")].groupby("segmen").ME_m2s.mean()
print("Rata-rata M_E musim barat (DJF, tahun lengkap):", tb.round(2).to_dict(), "(negatif = transpor menuju pantai)")

# ---------------- 7. hitung manual satu angka (untuk tanya jawab) ----------------
k0 = list(ORI)[0]; o = ORI[k0]; box = BOX[k0]; m = wind.time.dt.month.isin([6, 7, 8, 9])
um = float(sel_box(u.sel(time=m), box["lon"], box["lat"]).mean()); vm = float(sel_box(v.sel(time=m), box["lon"], box["lat"]).mean())
lat_c = float(np.mean(box["lat"])); a = np.deg2rad(o["az_off"])
U0 = np.hypot(um, vm); tau0 = RHO_A * CD * U0**2; tx0, ty0 = tau0 * um / U0, tau0 * vm / U0
tal0 = tx0 * np.cos(a) - ty0 * np.sin(a); f0 = 2 * OMEGA * np.sin(np.deg2rad(lat_c)); ME0 = tal0 / (RHO_W * abs(f0))
print(f"\n=== HITUNGAN MANUAL ({k0}, rata-rata vektor JJAS) ===")
print(f"U10 = sqrt({um:.2f}^2 + {vm:.2f}^2) = {U0:.2f} m/s")
print(f"tau = rho_a*Cd*U^2 = 1,22 * 1,3e-3 * {U0:.2f}^2 = {tau0:.4f} N/m2 ; tau_x = {tx0:.4f}, tau_y = {ty0:.4f}")
print(f"azimut laut lepas a = {o['az_off']:.1f} deg -> tau_sejajar = tau_x*cos(a) - tau_y*sin(a) = {tal0:.4f} N/m2")
print(f"f = 2*Omega*sin({lat_c:.2f} deg) = 2*7,2921e-5*sin = {f0:.3e} s-1")
print(f"M_E = tau_sejajar/(rho_w*|f|) = {tal0:.4f} / (1025 * {abs(f0):.3e}) = {ME0:.2f} m2/s  (= {ME0*100:.0f} m3/s per 100 m pantai)")

# ---------------- 8. simpan ----------------
mus = ["JJAS", "DJF"]; yrs = sorted(TAB.tahun.unique()); segs = list(ORI)
def arr(col): return np.array([[[TAB[(TAB.segmen == s_) & (TAB.musim == m_) & (TAB.tahun == y_)][col].mean() for y_ in yrs] for m_ in mus] for s_ in segs])
out = xr.Dataset(coords=dict(segmen=segs, musim=mus, tahun=yrs))
for col, nm in [("ME_m2s", "ME_musiman"), ("U10_ms", "U10_musiman"), ("tau_Nm2", "tau_musiman"), ("tau_sejajar_Nm2", "tau_sejajar_musiman")]:
    out[nm] = (("segmen", "musim", "tahun"), arr(col))
out["n_hari_musiman"] = (("segmen", "musim", "tahun"), np.array([[[TAB[(TAB.segmen == s_) & (TAB.musim == m_) & (TAB.tahun == y_)].n_hari.sum() for y_ in yrs] for m_ in mus] for s_ in segs]))
out["az_laut_lepas_deg"] = (("segmen",), [ORI[s_]["az_off"] for s_ in segs])
tt = daily[segs[0]]["ME"].time
out = out.assign_coords(time_harian=tt.values)
out["ME_harian"] = (("segmen", "time_harian"), np.stack([daily[s_]["ME"].values for s_ in segs]))
out["U10_harian"] = (("segmen", "time_harian"), np.stack([daily[s_]["U"].values for s_ in segs]))
for nm, months in {"JJAS": [6, 7, 8, 9], "DJF": [12, 1, 2]}.items():
    mm = wind.time.dt.month.isin(months)
    for var, da in (("u10", u), ("v10", v), ("tau", tmag), ("Mx", Mx), ("My", My)):
        out[f"{var}_klim_{nm}"] = da.sel(time=mm).mean("time")
out.attrs.update(judul="Hasil Orang C: tegangan angin dan transpor Ekman, Selat Bali", rumus="tau=rho_a*Cd*|U|*U (Cd=1.3e-3, rho_a=1.22); M_E=tau_sejajar/(rho_w*|f|), rho_w=1025; f=2*Omega*sin(lat)",
                 konvensi="UTC; lat<0 = BBS; ME>0 = transpor menjauhi pantai (upwelling); DJF berlabel tahun Jan-Feb", sumber="D7 ERA5 u10,v10; D8 batimetri")
save_nc(out, os.path.join(DER, "hasil_C_ekman.nc"))
TAB.to_csv(os.path.join(DER, "hasil_C_ekman_tabel.csv"), index=False)
print("\nTersimpan:", os.path.join(DER, "hasil_C_ekman.nc"))

# ---------------- 9. gambar ----------------
fig, ax = plt.subplots(1, 2, figsize=(13, 5))
for a_, ms in zip(ax, mus):
    q = out[f"tau_klim_{ms}"]; im = a_.pcolormesh(q.lon, q.lat, q, shading="auto", cmap="viridis")
    st = max(1, q.sizes["lat"] // 8)
    a_.quiver(q.lon[::st], q.lat[::st], out[f"u10_klim_{ms}"][::st, ::st], out[f"v10_klim_{ms}"][::st, ::st], color="w", scale=60)
    d_ = depth.sel(lon=slice(q.lon.min(), q.lon.max()), lat=slice(q.lat.min(), q.lat.max()))
    a_.contour(d_.lon, d_.lat, (~(d_ > 0)).astype(float), levels=[0.5], colors="k", linewidths=.8)
    for k, bx in BOX.items():
        a_.plot([bx["lon"][0], bx["lon"][1], bx["lon"][1], bx["lon"][0], bx["lon"][0]], [bx["lat"][0], bx["lat"][0], bx["lat"][1], bx["lat"][1], bx["lat"][0]], "r--", lw=1)
        o = ORI[k]; a_.plot(o["pts"][:, 0], o["icpt"] + o["slope"] * o["pts"][:, 0], "m-", lw=2)
    a_.set(title=f"tegangan angin rata-rata {ms} (N/m2) + garis pantai terfit (magenta) + kotak (merah)", xlabel="BT", ylabel="LS"); plt.colorbar(im, ax=a_)
plt.tight_layout(); plt.savefig(os.path.join(FIG, "C_ekman_peta.png"), dpi=150); plt.show()

fig, ax = plt.subplots(figsize=(8, 4)); w = 0.35
for i, (k, g) in enumerate(tj.groupby("segmen")):
    ax.bar(g.tahun + (i - 0.5) * w, g.ME_m2s, w, label=k)
ax.axhspan(*P1, color="gray", alpha=.2, label="prediksi P1"); ax.set(title="M_E musim timur (JJAS)", ylabel="m2/s", xlabel="tahun"); ax.legend()
plt.tight_layout(); plt.savefig(os.path.join(FIG, "C_ekman_JJAS.png"), dpi=150); plt.show()
