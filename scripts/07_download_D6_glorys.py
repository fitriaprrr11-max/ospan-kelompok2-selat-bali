import copernicusmarine

ds = copernicusmarine.open_dataset(
    dataset_id="cmems_mod_glo_phy_my_0.083deg_P1D-m",
    variables=["thetao", "so", "uo", "vo", "zos"],
    minimum_longitude=113.5, maximum_longitude=116.0,
    minimum_latitude=-10.5, maximum_latitude=-7.5,
    start_datetime="2019-01-01T00:00:00", end_datetime="2023-12-31T23:59:59",
    minimum_depth=0.0, maximum_depth=300.0
).rename({"latitude": "lat", "longitude": "lon"})
ds.to_netcdf("data_derived/D6_glorys_3d_2019_2023.nc", engine="h5netcdf")
print("D6 GLORYS12V1 selesai.")
