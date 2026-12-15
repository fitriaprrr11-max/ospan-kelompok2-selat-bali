"""Prediksi pasut Benoa (UTide) untuk residu di dashboard Panel 3.

Masukan : data_derived/D1_pasut_benoa_2019_2023.csv   (time, sea_level_m; UTC, per jam)
Keluaran: data_derived/hasil_B_prediksi_pasut.csv     (time, pred_m)

Residu = mentah − prediksi dihitung di dashboard. Konstituen dipilih otomatis oleh UTide
(kriteria Rayleigh) dari data 2019–2023, dengan koreksi nodal; lintang stasiun Benoa −8,77°.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import utide

D = Path(__file__).resolve().parents[1] / "data_derived"
LINTANG_BENOA = -8.77

d1 = pd.read_csv(D / "D1_pasut_benoa_2019_2023.csv", parse_dates=["time"])
d1 = d1.set_index("time")["sea_level_m"].sort_index()
valid = d1.dropna()

koef = utide.solve(valid.index, valid.values, lat=LINTANG_BENOA, method="ols",
                   conf_int="none", trend=False, verbose=False)
rek = utide.reconstruct(d1.index, koef, verbose=False)
pred = pd.Series(rek.h, index=d1.index)

pd.DataFrame({"time": d1.index.strftime("%Y-%m-%d %H:%M:%S"), "pred_m": pred.round(4).values}) \
    .to_csv(D / "hasil_B_prediksi_pasut.csv", index=False)

res = (d1 - pred).dropna()
print("konstituen:", len(koef.name))
for n in ["M2", "S2", "K1", "O1"]:
    i = list(koef.name).index(n)
    print(f"  {n}: A = {koef.A[i]:.3f} m, g = {koef.g[i]:.1f}°")
print(f"varians dijelaskan prediksi: {100 * (1 - res.var() / valid.var()):.1f}%")
print(f"residu: sb = {res.std():.3f} m, min {res.min():.2f}, maks {res.max():.2f}")
