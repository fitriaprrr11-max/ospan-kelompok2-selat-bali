import os, sys, re, glob, warnings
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
    try: return xr.open_dataset(path, engine="h5netcdf")
    except Exception: return xr.open_dataset(path)

AMBANG = 0.4
ACUAN = {2019: "positif", 2022: "negatif", 2023: "positif"}

def load_dmi(path):
    if path.lower().endswith(".csv"):
        df = pd.read_csv(path)
        if not {"year", "month"} <= set(df.columns):
            d = pd.to_datetime(df["date"]); df["year"], df["month"] = d.dt.year, d.dt.month
        df["dmi"] = pd.to_numeric(df["dmi"], errors="coerce")
        return df[["year", "month", "dmi"]].dropna()
    rows = []
    with open(path, "r", encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            parts = line.strip().split()
            if len(parts) >= 13 and re.match(r"^(19|20)\d{2}$", parts[0]):
                yr = int(parts[0])
                if 2019 <= yr <= 2023:
                    for m_idx in range(1, 13):
                        val = float(parts[m_idx])
                        if val > -90:
                            rows.append(dict(year=yr, month=m_idx, dmi=val))
    if rows:
        return pd.DataFrame(rows)
    df = pd.read_csv(path, sep=None, engine="python")
    df.columns = [c.strip().lower() for c in df.columns]
    if "date" in df.columns:
        d = pd.to_datetime(df["date"]); df["year"], df["month"] = d.dt.year, d.dt.month
    val_col = "dmi" if "dmi" in df.columns else df.columns[-1]
    df["dmi"] = pd.to_numeric(df[val_col], errors="coerce")
    return df[df["year"].between(2019, 2023)][["year", "month", "dmi"]].dropna()

dmi_path = find_file(["D10_dmi_2019_2023*.csv", "D10_dmi*.csv", "D10_dmi_raw.txt", "*D10*dmi*"])
dmi = load_dmi(dmi_path)
print("Kolom:", list(dmi.columns)); print(dmi.head(6).to_string(index=False))

sub = dmi[dmi.month.between(6, 11)]
cnt = sub.groupby("year").dmi.count()
kl = sub.groupby("year").dmi.mean().to_frame("DMI_JunNov")
kl["n_bulan"] = cnt
kl["kelas"] = np.where(kl.DMI_JunNov >= AMBANG, "positif", np.where(kl.DMI_JunNov <= -AMBANG, "negatif", "netral"))
kl["acuan"] = [ACUAN.get(y, "-") for y in kl.index]
kl["sesuai_acuan"] = [("-" if a == "-" else str(a == k)) for a, k in zip(kl.acuan, kl.kelas)]
print(f"\n=== Klasifikasi IOD (rata-rata DMI Jun-Nov, ambang +-{AMBANG}) ===")
print(kl.round(3).to_string())
bad = kl[(kl.acuan != "-") & (kl.sesuai_acuan == "False")]
print("\nKetidaksesuaian dengan acuan:", "TIDAK ADA" if bad.empty else bad[["DMI_JunNov", "kelas", "acuan"]].to_string())
if (kl.n_bulan < 6).any(): print("PERINGATAN: ada tahun dengan < 6 bulan DMI:", kl[kl.n_bulan < 6].index.tolist())
print("Jumlah tahun per kelompok:", kl.kelas.value_counts().to_dict(), "-> sampel kecil, komposit hanya INDIKATIF")

ek = open_nc(os.path.join(DER, "hasil_C_ekman.nc"))
tm = open_nc(os.path.join(DER, "hasil_C_termoklin.nc"))
tab = kl.copy()
for s in ek.segmen.values:
    tab[f"ME_JJAS_{s}_m2s"] = ek.ME_musiman.sel(segmen=s, musim="JJAS").to_series().reindex(tab.index)
    tab[f"ME_DJF_{s}_m2s"] = ek.ME_musiman.sel(segmen=s, musim="DJF").to_series().reindex(tab.index)
tab["D20_JJAS_m"] = tm.D20_box_JJAS.to_series().reindex(tab.index)
tab["Dgrad_JJAS_m"] = tm.Dgrad_box_JJAS.to_series().reindex(tab.index)
tab.index.name = "tahun"; tab = tab.reset_index(); tab.insert(0, "tipe", "tahun")

vars_ = [c for c in tab.columns if c.startswith(("ME_", "D20", "Dgrad"))] + ["DMI_JunNov"]
comp = []
for k, g in tab.groupby("kelas"):
    r = {"tipe": "komposit_rata2", "tahun": ",".join(map(str, g.tahun)), "kelas": k, "n_tahun": len(g)}
    r.update(g[vars_].mean().to_dict()); comp.append(r)
    r2 = {"tipe": "komposit_std", "tahun": ",".join(map(str, g.tahun)), "kelas": k, "n_tahun": len(g)}
    r2.update(g[vars_].std().to_dict()); comp.append(r2)
comp = pd.DataFrame(comp)
if {"positif", "negatif"} <= set(tab.kelas):
    gp = tab[tab.kelas == "positif"][vars_].mean(); gn = tab[tab.kelas == "negatif"][vars_].mean()
    sel = {"tipe": "selisih_positif_minus_negatif", "tahun": "-", "kelas": "-", "n_tahun": np.nan}; sel.update((gp - gn).to_dict())
    comp = pd.concat([comp, pd.DataFrame([sel])], ignore_index=True)
res = pd.concat([tab, comp], ignore_index=True)
res.to_csv(os.path.join(DER, "hasil_C_komposit_iod.csv"), index=False)
print("\n=== Komposit (rata-rata per kelas) ===")
print(comp[comp.tipe != "komposit_std"].round(3).T.to_string())
print("\nTersimpan:", os.path.join(DER, "hasil_C_komposit_iod.csv"))

cols = [c for c in tab.columns if c.startswith("ME_JJAS_")]
fig, ax = plt.subplots(1, 3, figsize=(16, 4)); wc = {"positif": "tab:red", "negatif": "tab:blue", "netral": "gray"}
ax[0].bar(kl.index, kl.DMI_JunNov, color=[wc[k] for k in kl.kelas]); ax[0].axhline(AMBANG, ls="--", c="k"); ax[0].axhline(-AMBANG, ls="--", c="k"); ax[0].set(title="DMI rata-rata Jun-Nov", xlabel="tahun")
for c in cols: ax[1].plot(tab.tahun, tab[c], "o-", label=c.replace("ME_JJAS_", "").replace("_m2s", ""))
ax[1].set(title="M_E JJAS (m2/s)"); ax[1].legend(fontsize=7)
ax[2].plot(tab.tahun, tab.D20_JJAS_m, "o-", label="D20"); ax[2].plot(tab.tahun, tab.Dgrad_JJAS_m, "s--", label="gradien maks"); ax[2].invert_yaxis(); ax[2].set(title="termoklin JJAS (m)", xlabel="tahun"); ax[2].legend()
for a_ in ax[1:]:
    for y, k in zip(kl.index, kl.kelas): a_.axvspan(y - .4, y + .4, color=wc[k], alpha=.12)
plt.tight_layout(); plt.savefig(os.path.join(FIG, "C_komposit_iod.png"), dpi=150); plt.show()
