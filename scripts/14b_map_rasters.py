"""Hillshade (numpy, az 315, alt 45, z=2) and integer versions of categorical rasters for ArcGIS symbology."""
import sys; sys.path.insert(0, "scripts"); import netretry
import numpy as np, rasterio, geopandas as gpd
s = rasterio.open("data/dem.tif"); z = s.read(1).astype("float64"); z[z == -9999] = np.nan
dy, dx = np.gradient(z*2.0, 30)
slope = np.arctan(np.hypot(dx, dy)); aspect = np.arctan2(-dx, dy)
az, alt = np.radians(360 - 315 + 90), np.radians(45)
hs = np.sin(alt)*np.cos(slope) + np.cos(alt)*np.sin(slope)*np.cos(az - aspect)
hs = np.clip(255*hs, 0, 255); hs[np.isnan(hs)] = 0
with rasterio.open("data/maps/hillshade.tif", "w", **dict(s.profile, dtype="uint8", nodata=None, compress="deflate")) as d: d.write(hs.astype("uint8"), 1)
for n in ["lulc_io", "gi_bin_lst", "gi_bin_resid", "n_clear"]:
    r = rasterio.open(f"data/maps/{n}.tif"); a = r.read(1)
    out = np.where(a == -9999, -128, np.rint(a)).astype("int16")
    with rasterio.open(f"data/maps/{n}_int.tif", "w", **dict(r.profile, dtype="int16", nodata=-128)) as d: d.write(out, 1)
# ward layer for the hot-spot map, with a short label (first settlement name, else LGA + ward)
w = gpd.read_file("data/vector/ibadan.gpkg", layer="wards_stats")
w["label_name"] = [ (s.split(",")[0].strip() if isinstance(s, str) and s.strip() else f"{l.title()} {n}") for s, l, n in zip(w.settlements, w.LGA, w.Ward_Name)]
w["gi_bin_resid_mean"] = w.gi_bin_resid_mean.astype(int); w["gi_bin_lst_mean"] = w.gi_bin_lst_mean.astype(int)
w.to_file("data/vector/ibadan.gpkg", layer="wards_gi", driver="GPKG")
print("done; hot99 resid wards:", list(w.loc[w.gi_bin_resid_mean == 3, "label_name"]))
