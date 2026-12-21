"""Urban extent, rural reference and SUHI intensity with sensitivity analysis.

Main definition (addresses Reviewer 1 concern 1, Reviewer 2 'rural ring is not rural'):
  * Built-up source: Impact Observatory 10 m LULC 2023 (class 7, built area), independent of Landsat LST/NDVI.
  * Urban extent: 1 km cells with built-up fraction >= 50 %, largest 8-connected cluster, holes filled.
  * Rural reference: ring around the urban extent with area equal to the urban area (Peng et al. 2012),
    keeping only non-built (IO and WorldCover), non-water pixels with elevation within +/-50 m of the urban median.
  * SUHI = mean LST(urban) - mean LST(rural); 95 % CI from a 1 km block bootstrap (1000 reps).
Sensitivity: built threshold 30/50/70 %, ring area 0.5-2x, fixed buffers 2/5/10/15 km, WorldCover built-up source,
the old 5-LGA core, urban = built pixels only, no elevation filter.
"""
import sys; sys.path.insert(0, "scripts"); import netretry
import json, numpy as np, pandas as pd, rasterio, geopandas as gpd
from rasterio.features import shapes, rasterize
from scipy import ndimage as ndi
from shapely.geometry import shape
from shapely.ops import unary_union
rng = np.random.default_rng(42)

def rd(p):
    with rasterio.open(p) as s: return s.read(1), s.profile
lst, prof = rd("data/lst_median.tif"); T = prof["transform"]; H, W = lst.shape
io, _ = rd("data/io_lulc2023.tif"); wc, _ = rd("data/worldcover2021.tif"); dem, _ = rd("data/dem.tif")
dem = np.where(dem == -9999, np.nan, dem)
valid = np.isfinite(lst)
water = (io == 1) | (wc == 80)
built_io, built_wc = io == 7, wc == 50
built_any = built_io | built_wc
B = 33                                         # 33 x 30 m = 990 m blocks (~1 km cells)

def block_frac(mask):
    h, w = (H//B)*B, (W//B)*B
    return mask[:h, :w].reshape(H//B, B, W//B, B).mean(axis=(1, 3))

def urban_extent(built, thr):
    f = block_frac(built) >= thr
    lab, n = ndi.label(f, structure=np.ones((3, 3)))
    if n == 0: return None
    big = lab == (np.bincount(lab.ravel())[1:].argmax() + 1)
    big = ndi.binary_fill_holes(big)
    full = np.zeros((H, W), bool)
    full[:big.shape[0]*B, :big.shape[1]*B] = np.kron(big, np.ones((B, B), bool)).astype(bool)
    return full

def to_poly(mask):
    return unary_union([shape(g) for g, v in shapes(mask.astype("uint8"), mask=mask, transform=T) if v == 1])

def ring_mask(urban_poly, width=None, area_factor=1.0):
    ua = urban_poly.area
    if width is None:                      # solve buffer width so ring area = area_factor * urban area
        lo, hi = 0.0, 30000.0
        for _ in range(40):
            mid = (lo+hi)/2
            if urban_poly.buffer(mid).area - ua < area_factor*ua: lo = mid
            else: hi = mid
        width = mid
    ring = urban_poly.buffer(width).difference(urban_poly)
    return rasterize([(ring, 1)], out_shape=(H, W), transform=T, fill=0).astype(bool), width

def block_bootstrap(u, r, n=1000):
    rows, cols = np.indices((H, W)); blk = (rows//B)*(W//B+1) + cols//B
    def blocks(m):
        b = blk[m]; v = lst[m]; ub, inv = np.unique(b, return_inverse=True)
        return np.bincount(inv, weights=v), np.bincount(inv)
    su, cu = blocks(u); sr, cr = blocks(r)
    out = np.empty(n)
    for i in range(n):
        a = rng.integers(0, len(su), len(su)); b = rng.integers(0, len(sr), len(sr))
        out[i] = su[a].sum()/cu[a].sum() - sr[b].sum()/cr[b].sum()
    return np.percentile(out, [2.5, 97.5])

def suhi(name, urban, ring, built_excl=built_any, elev_tol=50, urban_built_only=False, ci=True):
    u = urban & valid & ~water
    if urban_built_only: u &= built_io
    r = ring & valid & ~water & ~built_excl
    if elev_tol is not None:
        med = np.nanmedian(dem[urban & valid])
        r &= np.abs(dem - med) <= elev_tol
    lo, hi = block_bootstrap(u, r) if ci else (np.nan, np.nan)
    res = dict(definition=name, urban_km2=round(urban.sum()*0.0009, 1), rural_used_km2=round(r.sum()*0.0009, 1),
               lst_urban=round(float(lst[u].mean()), 2), sd_urban=round(float(lst[u].std()), 2),
               lst_rural=round(float(lst[r].mean()), 2), sd_rural=round(float(lst[r].std()), 2))
    res["suhi"] = round(res["lst_urban"] - res["lst_rural"], 2); res["ci95"] = f"{lo:.2f} to {hi:.2f}"
    print(res, flush=True); return res

rows = []
# ---- main definition
urb = urban_extent(built_io, 0.5); upoly = to_poly(urb)
ring, wdt = ring_mask(upoly)
main = suhi("MAIN: IO built>=50% / equal-area ring / +-50 m", urb, ring); main["ring_width_m"] = round(wdt); rows.append(main)
gpd.GeoDataFrame(dict(name=["urban_extent"]), geometry=[upoly], crs=32631).to_file("data/vector/ibadan.gpkg", layer="urban_extent", driver="GPKG")
gpd.GeoDataFrame(dict(name=["rural_ring"]), geometry=[upoly.buffer(wdt).difference(upoly)], crs=32631).to_file("data/vector/ibadan.gpkg", layer="rural_ring", driver="GPKG")
with rasterio.open("data/rural_ref_mask.tif", "w", **dict(prof, dtype="uint8", nodata=0)) as d:
    med = np.nanmedian(dem[urb & valid])
    d.write((ring & valid & ~water & ~built_any & (np.abs(dem-med) <= 50)).astype("uint8"), 1)
# ---- sensitivity
for thr in (0.3, 0.7):
    u = urban_extent(built_io, thr); p = to_poly(u); r, w_ = ring_mask(p)
    rows.append(suhi(f"IO built>={int(thr*100)}% / equal-area ring", u, r) | dict(ring_width_m=round(w_)))
for af in (0.5, 1.5, 2.0):
    r, w_ = ring_mask(upoly, area_factor=af)
    rows.append(suhi(f"ring area = {af}x urban", urb, r) | dict(ring_width_m=round(w_)))
for km in (2, 5, 10, 15):
    r, _ = ring_mask(upoly, width=km*1000)
    rows.append(suhi(f"fixed {km} km buffer", urb, r) | dict(ring_width_m=km*1000))
u = urban_extent(built_wc, 0.5); p = to_poly(u); r, w_ = ring_mask(p)
rows.append(suhi("WorldCover 2021 built>=50% / equal-area ring", u, r) | dict(ring_width_m=round(w_)))
rows.append(suhi("urban = IO built pixels only", urb, ring, urban_built_only=True) | dict(ring_width_m=round(wdt)))
rows.append(suhi("no elevation filter", urb, ring, elev_tol=None) | dict(ring_width_m=round(wdt)))
# old manuscript-style definition: 5 inner LGAs vs rest of the original rectangle, no exclusions
core = gpd.read_file("data/vector/ibadan.gpkg", layer="core_5lga_old").geometry.iloc[0]
cm = rasterize([(core, 1)], out_shape=(H, W), transform=T, fill=0).astype(bool)
from pyproj import Transformer
tr = Transformer.from_crs(4326, 32631, always_xy=True)
from shapely.geometry import box
x0, y0 = tr.transform(3.66, 7.19); x1, y1 = tr.transform(4.10, 7.59)
rect = rasterize([(box(x0, y0, x1, y1), 1)], out_shape=(H, W), transform=T, fill=0).astype(bool)
old = suhi("OLD (as submitted): 5 inner LGAs vs rest of rectangle, no exclusions", cm, rect & ~cm,
           built_excl=np.zeros_like(cm), elev_tol=None)
old["urban_km2"] = round(cm.sum()*0.0009, 1); rows.append(old)
df = pd.DataFrame(rows); df.to_csv("out/table_suhi_sensitivity.csv", index=False)
print(df.to_string(index=False))
