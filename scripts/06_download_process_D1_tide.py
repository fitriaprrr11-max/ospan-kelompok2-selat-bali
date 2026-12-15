import os, io, urllib.request
import numpy as np
import pandas as pd

BASE = "/content/drive/MyDrive/Proyek_Kelompok2/"
RAW_DIR = os.path.join(BASE, "data_raw")
DERIVED_DIR = os.path.join(BASE, "data_derived")

url_csv = "https://uhslc.soest.hawaii.edu/data/csv/fast/hourly/h108.csv"
req = urllib.request.Request(url_csv, headers={"User-Agent": "Mozilla/5.0"})
with urllib.request.urlopen(req, timeout=60) as resp:
    raw_txt = resp.read().decode("utf-8", errors="replace")

with open(os.path.join(RAW_DIR, "D1_uhslc_benoa_fd108_raw.csv"), "w") as f:
    f.write(raw_txt)

df = pd.read_csv(io.StringIO(raw_txt), header=None, names=["year", "month", "day", "hour", "sl_mm"])
df["time"] = pd.to_datetime(df[["year", "month", "day", "hour"]], utc=True)
df["sl_mm"] = pd.to_numeric(df["sl_mm"], errors="coerce")
df.loc[(df["sl_mm"] <= -30000) | (df["sl_mm"] >= 30000), "sl_mm"] = np.nan
df["sea_level_m"] = df["sl_mm"] / 1000.0

full_idx = pd.date_range("2019-01-01 00:00:00", "2023-12-31 23:00:00", freq="1h", tz="UTC")
df_out = (
    df[["time", "sea_level_m"]].drop_duplicates(subset=["time"])
    .set_index("time").reindex(full_idx).reset_index().rename(columns={"index": "time"})
)
df_out["time"] = df_out["time"].dt.strftime("%Y-%m-%d %H:%M:%S")
df_out.to_csv(os.path.join(DERIVED_DIR, "D1_pasut_benoa_2019_2023.csv"), index=False)
print("D1_pasut_benoa_2019_2023.csv selesai:", len(df_out), "baris")
