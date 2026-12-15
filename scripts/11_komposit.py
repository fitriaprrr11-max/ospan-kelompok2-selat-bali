"""
11_komposit.py (D) — komposit anomali SST dan log10 klorofil per zona:
  1. purnama (spring) vs perbani (neap), memakai fase dari hasil B
  2. tahun IOD positif / netral / negatif, memakai klasifikasi dari hasil C

Masukan (data_derived/):
  hasil_D_zona_harian.csv   time, zona, sst_anom, log10_chl_anom
  hasil_B_spring_neap.csv   date, fase_sn (spring / neap / peralihan)
  hasil_C_komposit_iod.csv  tipe, tahun, kelas
Keluaran (data_derived/):
  hasil_D_komposit_spring_neap.csv  zona, variabel, kelompok, rata2, sb, n, selisih, p_nilai
  hasil_D_komposit_iod.csv          zona, variabel, kelompok, rata2, sb, n, tahun

Jalankan dari root repo:  python scripts/11_komposit.py
"""
import math
from pathlib import Path

import numpy as np
import pandas as pd

D = Path(__file__).resolve().parent.parent / "data_derived"
VARIABEL = ["sst_anom", "log10_chl_anom"]
BULAN_IOD = [6, 7, 8, 9, 10, 11]  # Jun–Nov, sama dengan jendela DMI_JunNov di hasil C



def p_welch(a, b):
    """Nilai p dua sisi uji t Welch, pendekatan normal (cukup untuk n ratusan hari)."""
    if len(a) < 3 or len(b) < 3:
        return np.nan
    t = (a.mean() - b.mean()) / math.sqrt(a.var() / len(a) + b.var() / len(b))
    return math.erfc(abs(t) / math.sqrt(2))


zona = pd.read_csv(D / "hasil_D_zona_harian.csv", parse_dates=["time"])
zona["time"] = zona["time"].dt.normalize()

# --- 1. purnama vs perbani --------------------------------------------------
sn = pd.read_csv(D / "hasil_B_spring_neap.csv", parse_dates=["date"])
sn = sn.rename(columns={"date": "time"})[["time", "fase_sn"]]
gab = zona.merge(sn, on="time", how="inner")
baris = []
for z, g in gab.groupby("zona"):
    for v in VARIABEL:
        sp = g.loc[g["fase_sn"] == "spring", v].dropna()
        np_ = g.loc[g["fase_sn"] == "neap", v].dropna()
        # uji t Welch; hari berurutan saling berkorelasi, jadi p_nilai cenderung terlalu kecil
        p = p_welch(sp, np_)
        for kel, x in (("spring", sp), ("neap", np_)):
            baris.append({"zona": z, "variabel": v, "kelompok": kel, "rata2": round(x.mean(), 4),
                          "sb": round(x.std(), 4), "n": len(x),
                          "selisih": round(sp.mean() - np_.mean(), 4), "p_nilai": round(p, 4)})
pd.DataFrame(baris).to_csv(D / "hasil_D_komposit_spring_neap.csv", index=False)

# --- 2. IOD ------------------------------------------------------------------
iod = pd.read_csv(D / "hasil_C_komposit_iod.csv")
iod = iod[iod["tipe"] == "tahun"].assign(tahun=lambda d: d["tahun"].astype(int))
# Kelas utama = kolom 'acuan' dari C (peristiwa IOD yang dinyatakan BoM) bila terisi,
# selain itu kelas ambang DMI dari C. 2022: DMI Jun–Nov −0,34 (> −0,4) -> ambang "netral",
# tetapi acuan "negatif". Versi ambang disimpan juga sebagai pembanding (dasar = "ambang").
acuan = iod["acuan"].where(iod["acuan"].isin(["positif", "negatif"]), iod["kelas"])
pilihan = {"acuan": dict(zip(iod["tahun"], acuan)), "ambang": dict(zip(iod["tahun"], iod["kelas"]))}
jn = zona[zona["time"].dt.month.isin(BULAN_IOD)].copy()
jn["tahun"] = jn["time"].dt.year
per_tahun = jn.groupby(["zona", "tahun"])[VARIABEL].mean().reset_index()
baris = []
for dasar, kelas in pilihan.items():
    pt = per_tahun.assign(kelompok=per_tahun["tahun"].map(kelas)).dropna(subset=["kelompok"])
    for (z, kel), g in pt.groupby(["zona", "kelompok"]):
        for v in VARIABEL:
            x = g[v].dropna()
            baris.append({"dasar": dasar, "zona": z, "variabel": v, "kelompok": kel,
                          "rata2": round(x.mean(), 4), "sb": round(x.std(), 4) if len(x) > 1 else np.nan,
                          "n": len(x), "tahun": ",".join(str(t) for t in g.loc[x.index, "tahun"])})
kel = pd.DataFrame(baris)
kel[kel["dasar"] == "acuan"].drop(columns="dasar").to_csv(D / "hasil_D_komposit_iod.csv", index=False)
kel[kel["dasar"] == "ambang"].drop(columns="dasar").to_csv(D / "hasil_D_komposit_iod_ambang.csv", index=False)
kelas = pilihan["acuan"]

print("Selesai:", D / "hasil_D_komposit_spring_neap.csv", D / "hasil_D_komposit_iod.csv")
print("Kelas IOD dari hasil C:", kelas)
