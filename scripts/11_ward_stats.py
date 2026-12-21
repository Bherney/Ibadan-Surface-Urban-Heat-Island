"""Ward-level zonal statistics (123 wards, Ibadan region) and pixel hot-spot shares per ward."""
import sys; sys.path.insert(0, "scripts"); import netretry
import numpy as np, pandas as pd, rasterio, geopandas as gpd
from rasterio.features import rasterize
wards = gpd.read_file("data/vector/ibadan.gpkg", layer="wards").reset_index(drop=True)
wards["wid"] = np.arange(1, len(wards)+1)
src = rasterio.open("data/r90_lst.tif"); T = src.transform
_l = rasterio.open("data/lst_median.tif").read(1); h, w = (_l.shape[0]//3)*3, (_l.shape[1]//3)*3
with np.errstate(all="ignore"): lst = np.nanmean(_l[:h, :w].reshape(h//3, 3, w//3, 3), axis=(1, 3))
res = rasterio.open("data/r90_lst_resid_full.tif").read(1)
gi = rasterio.open("data/gi_bin_lst.tif").read(1); gr = rasterio.open("data/gi_bin_resid.tif").read(1)
def full(name):  # 90 m layers clipped to study area are fine for NDVI/built; recompute from 30 m for full coverage
    a = rasterio.open(name).read(1).astype("float32"); hh, ww = (a.shape[0]//3)*3, (a.shape[1]//3)*3
    with np.errstate(all="ignore"): return np.nanmean(a[:hh, :ww].reshape(hh//3, 3, ww//3, 3), axis=(1, 3))
ndvi = full("data/ndvi_median.tif"); io = rasterio.open("data/io_lulc2023.tif").read(1)
fb = (io[:h, :w] == 7).reshape(h//3, 3, w//3, 3).mean(axis=(1, 3))
Z = rasterize(zip(wards.geometry, wards.wid), out_shape=lst.shape, transform=T, fill=0)
rows = []
for wid in wards.wid:
    m = Z == wid; mv = m & np.isfinite(lst); gm = m & (gi != -9); rm = m & (gr != -9)
    rows.append(dict(wid=wid, n90=int(m.sum()), lst_mean=float(np.nanmean(lst[m])) if mv.any() else np.nan,
                     lst_p90=float(np.nanpercentile(lst[mv], 90)) if mv.any() else np.nan,
                     resid_mean=float(np.nanmean(res[m])) if mv.any() else np.nan, ndvi_mean=float(np.nanmean(ndvi[m])),
                     built_pct=100*float(fb[m].mean()),
                     in_study_pct=100*gm.sum()/max(m.sum(), 1),
                     hot99_pct=100*float((gi[gm] == 3).mean()) if gm.any() else np.nan,
                     cold99_pct=100*float((gi[gm] == -3).mean()) if gm.any() else np.nan,
                     resid_hot99_pct=100*float((gr[rm] == 3).mean()) if rm.any() else np.nan))
df = wards.merge(pd.DataFrame(rows), on="wid")
df["area_km2"] = df.area/1e6
df.to_file("data/vector/ibadan.gpkg", layer="wards_stats", driver="GPKG")
cols = ["LGA", "Ward_Name", "area_km2", "lst_mean", "resid_mean", "ndvi_mean", "built_pct", "hot99_pct", "resid_hot99_pct", "in_study_pct"]
t = df[cols].round(2).sort_values("lst_mean", ascending=False)
t.to_csv("out/table_wards.csv", index=False)
print(t.head(15).to_string(index=False)); print("..."); print(t.tail(5).to_string(index=False))
print("wards", len(df), "with LST", int(df.lst_mean.notna().sum()))
