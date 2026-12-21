"""Residual LST (surface-adjusted): LST minus OLS prediction from NDVI, NDBI, built fraction and elevation,
fitted on the full 90 m box. Positive residual = hotter than the land surface explains."""
import sys; sys.path.insert(0, "scripts"); import netretry
import numpy as np, rasterio
l30 = {k: rasterio.open(p).read(i).astype("float32") for k, p, i in
       [("lst", "data/lst_median.tif", 1), ("ndvi", "data/ndvi_median.tif", 1), ("nir", "data/sr_median.tif", 4),
        ("sw1", "data/sr_median.tif", 5), ("dem", "data/dem.tif", 1)]}
l30["dem"][l30["dem"] == -9999] = np.nan
io = rasterio.open("data/io_lulc2023.tif").read(1)
with np.errstate(all="ignore"): l30["ndbi"] = (l30["sw1"] - l30["nir"])/(l30["sw1"] + l30["nir"])
l30["fb"] = (io == 7).astype("float32")
H, W = (l30["lst"].shape[0]//3)*3, (l30["lst"].shape[1]//3)*3
def agg(a):
    b = a[:H, :W].reshape(H//3, 3, W//3, 3)
    with np.errstate(all="ignore"): m = np.nanmean(b, axis=(1, 3))
    m[np.isfinite(b).sum(axis=(1, 3)) < 5] = np.nan; return m
A = {k: agg(l30[k]) for k in ("lst", "ndvi", "ndbi", "fb", "dem")}
v = np.all([np.isfinite(a) for a in A.values()], axis=0)
X = np.column_stack([np.ones(v.sum())] + [A[k][v] for k in ("ndvi", "ndbi", "fb", "dem")])
beta, *_ = np.linalg.lstsq(X, A["lst"][v], rcond=None)
res = np.full(A["lst"].shape, np.nan, "float32"); res[v] = A["lst"][v] - X @ beta
print("beta", beta.round(3), "resid sd", np.nanstd(res).round(2), "R2", round(1 - np.nanvar(res)/np.nanvar(A["lst"][v]), 3))
src = rasterio.open("data/r90_lst.tif")
with rasterio.open("data/r90_lst_resid_full.tif", "w", **dict(src.profile, width=res.shape[1], height=res.shape[0])) as d: d.write(res, 1)
