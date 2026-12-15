import glob, gc, xarray as xr, rioxarray as rxr

tif_files = sorted(glob.glob("data_raw/D8_batnas_raw/*.tif"))
ds_list = []
for fp in tif_files:
    da = rxr.open_rasterio(fp, masked=True).squeeze(drop=True)
    if "spatial_ref" in da.coords:
        da = da.drop_vars("spatial_ref")
    da = da.rename({"y": "lat", "x": "lon"}).sortby(["lat", "lon"])
    da = da.assign_coords(lat=da.lat.round(6), lon=da.lon.round(6))
    sub = da.sel(lat=slice(-10.5, -7.5), lon=slice(113.5, 116.0))
    if sub.size > 0:
        ds_list.append(sub.to_dataset(name="elev").load())
    da.close()

da_sub = xr.merge(ds_list, compat="override", join="outer")["elev"].sortby(["lat", "lon"])
depth = -da_sub.where(da_sub < 0)
ds_out = depth.to_dataset(name="depth")
ds_out["depth"].attrs = {"units": "m", "long_name": "Water depth from BIG BATNAS v1.6 MSL (positive downward)"}
ds_out.to_netcdf("data_derived/D8_batimetri_selat_bali.nc", engine="h5netcdf")
print("D8 BATNAS v1.6 selesai.")
