import os, requests, pandas as pd
from datetime import datetime, timezone

os.makedirs("data_raw", exist_ok=True)
os.makedirs("data_derived", exist_ok=True)

url_dmi = "https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data"
resp = requests.get(url_dmi, timeout=30)
resp.raise_for_status()
with open("data_raw/D10_dmi_raw.txt", "w") as f:
    f.write(resp.text)

rows = []
for line in resp.text.splitlines():
    parts = line.split()
    if len(parts) == 13 and parts[0].isdigit() and 2019 <= int(parts[0]) <= 2023:
        yr = int(parts[0])
        for m, val in enumerate(parts[1:], start=1):
            v = float(val)
            rows.append({"date": f"{yr}-{m:02d}-01", "year": yr, "month": m, "dmi": None if v <= -90 else v})

pd.DataFrame(rows).to_csv("data_derived/D10_dmi_2019_2023.csv", index=False)
print("D10 DMI selesai.")
