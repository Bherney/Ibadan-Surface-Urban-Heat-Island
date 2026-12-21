"""Data-quality diagnostics for the methods section and response letter."""
import sys; sys.path.insert(0, "scripts"); import netretry
import glob, json, numpy as np, pandas as pd, rasterio
from rasterio.features import rasterize
from shapely.geometry import box
from pyproj import Transformer
def rd(p):
    with rasterio.open(p) as s: return s.read(1).astype("float32"), s.transform
lst, T = rd("data/lst_median.tif"); ndvi, _ = rd("data/ndvi_median.tif"); n, _ = rd("data/n_clear.tif")
unc, _ = rd("data/stqa_mean.tif"); emis, _ = rd("data/emis_median.tif")
io, _ = rd("data/io_lulc2023.tif"); wc, _ = rd("data/worldcover2021.tif")
H, W = lst.shape
tr = Transformer.from_crs(4326, 32631, always_xy=True)
x0, y0 = tr.transform(3.66, 7.19); x1, y1 = tr.transform(4.10, 7.59)
rect = rasterize([(box(x0, y0, x1, y1), 1)], out_shape=(H, W), transform=T, fill=0).astype(bool)
out = {}
print(pd.read_csv("data/scene_log.csv").to_string(index=False))
v = rect & np.isfinite(lst)
out["rect_pixels_valid_pct"] = round(100*v.sum()/rect.sum(), 2)
out["n_clear_in_rect"] = {k: float(np.percentile(n[rect], q)) for k, q in [("min", 0), ("p5", 5), ("median", 50), ("max", 100)]}
out["n_clear_hist"] = {int(k): round(100*c/rect.sum(), 2) for k, c in zip(*np.unique(n[rect], return_counts=True))}
out["st_unc_K"] = {k: round(float(np.nanpercentile(unc[v], q)), 2) for k, q in [("p5", 5), ("median", 50), ("p95", 95)]}
L = lst[v]
out["lst_rect"] = dict(mean=round(float(L.mean()), 2), median=round(float(np.median(L)), 2), sd=round(float(L.std()), 2),
                       min=round(float(L.min()), 2), p5=round(float(np.percentile(L, 5)), 2),
                       p95=round(float(np.percentile(L, 95)), 2), max=round(float(L.max()), 2), n=int(v.sum()))
N = ndvi[v & np.isfinite(ndvi)]
out["ndvi_rect"] = dict(p1=round(float(np.percentile(N, 1)), 3), p5=round(float(np.percentile(N, 5)), 3),
                        median=round(float(np.median(N)), 3), p99=round(float(np.percentile(N, 99)), 3),
                        pct_below_0_1=round(100*float((N < 0.1).mean()), 2), pct_below_0=round(100*float((N < 0).mean()), 2))
wat = v & ((io == 1) | (wc == 80))
out["ndvi_water_median"] = round(float(np.nanmedian(ndvi[wat])), 3) if wat.any() else None
bu = v & (io == 7)
out["ndvi_built_io_pct"] = {f"p{q}": round(float(np.nanpercentile(ndvi[bu], q)), 3) for q in (5, 50, 95)}
m = v & np.isfinite(ndvi) & np.isfinite(emis)
out["r_emis_ndvi"] = round(float(np.corrcoef(emis[m], ndvi[m])[0, 1]), 3)
# single-date vs composite LST
rs = {}
for f in sorted(glob.glob("data/per_date_lst/*.tif")):
    a, _ = rd(f); mm = v & np.isfinite(a)
    if mm.sum() > 0.5*v.sum(): rs[f[-14:-4]] = dict(cover_pct=round(100*mm.sum()/v.sum(), 1), r_with_composite=round(float(np.corrcoef(a[mm], lst[mm])[0, 1]), 3),
                                                  mean=round(float(a[mm].mean()), 2))
out["single_dates_vs_composite"] = rs
json.dump(out, open("out/quality.json", "w"), indent=1)
print(json.dumps(out, indent=1))
