import os, re, zipfile, shutil, requests, xarray as xr

os.makedirs("data_raw/D2_eot20", exist_ok=True)
meta = requests.get("https://api.datacite.org/dois/10.17882/79489", timeout=30).json()
html = requests.get(meta["data"]["attributes"]["url"], timeout=60).text
zip_url = re.findall(r'https://www\.seanoe\.org/data/\d+/\d+/data/[^\s"\'<>]+', html)[0]

zip_path = "data_raw/D2_eot20/EOT20.zip"
with requests.get(zip_url, stream=True, timeout=300) as r:
    r.raise_for_status()
    with open(zip_path, "wb") as f:
        for chunk in r.iter_content(1024 * 1024):
            f.write(chunk)

with zipfile.ZipFile(zip_path, "r") as zf:
    zf.extractall("data_raw/D2_eot20")
with zipfile.ZipFile("data_raw/D2_eot20/ocean_tides.zip", "r") as zf:
    zf.extractall("data_raw/D2_eot20/ocean_tides")

subs = []
for k in ["M2", "S2", "K1", "O1"]:
    ds = xr.open_dataset(f"data_raw/D2_eot20/ocean_tides/ocean_tides/{k}_ocean_eot20.nc")
    ds = ds.assign_coords(lon=(((ds["lon"] + 180) % 360) - 180)).sortby(["lat", "lon"])
    ds_sub = ds.sel(lat=slice(-10.5, -7.5), lon=slice(113.5, 116.0))
    subs.append(ds_sub.rename({v: f"{v}_{k}" for v in ds_sub.data_vars}).load())
    ds.close()

xr.merge(subs).to_netcdf("data_derived/D2_eot20_selat_bali.nc", engine="h5netcdf")
shutil.rmtree("data_raw/D2_eot20")
print("D2 EOT20 selesai.")
