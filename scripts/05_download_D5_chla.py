import requests, xarray as xr

base_url = "https://coastwatch.pfeg.noaa.gov/erddap"
ds_id = "erdMH1chla8day_R202SQ"
times = [t.strip() for t in requests.get(f"{base_url}/griddap/{ds_id}.csv?time").text.splitlines()[2:] if t.strip()]

ds_list = []
for yr in ["2019", "2020", "2021", "2022", "2023"]:
    yr_t = [t for t in times if t.startswith(yr)]
    url = f"{base_url}/griddap/{ds_id}.nc?chlor_a[({yr_t[0]}):1:({yr_t[-1]})][(-7.5):1:(-10.5)][(113.5):1:(116.0)]"
    r = requests.get(url, timeout=180)
    r.raise_for_status()
    tmp = f"data_raw/D5_{yr}.nc"
    with open(tmp, "wb") as f:
        f.write(r.content)
    ds_list.append(xr.open_dataset(tmp, engine="scipy"))

ds_chl = xr.concat(ds_list, dim="time").sortby("latitude").rename({"latitude": "lat", "longitude": "lon", "chlor_a": "chl"})
ds_chl["chl"].attrs["units"] = "mg m-3"
ds_chl.to_netcdf("data_derived/D5_chla_2019_2023.nc", engine="h5netcdf")
print("D5 Klorofil-a selesai.")
