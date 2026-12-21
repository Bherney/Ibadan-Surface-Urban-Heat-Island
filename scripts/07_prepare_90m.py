"""Study area (urban extent + 10 km buffer) and 90 m analysis layers (3x3 aggregation of the 30 m grid,
close to the native 100 m TIRS resolution). Pixels with <5 of 9 valid 30 m cells are set to NaN."""
import sys; sys.path.insert(0, "scripts"); import netretry
import numpy as np, rasterio, geopandas as gpd
from rasterio.features import rasterize
from shapely.geometry import box
def rd(p, i=1):
    with rasterio.open(p) as s: return s.read(i).astype("float32"), s.profile
lst, prof = rd("data/lst_median.tif"); T = prof["transform"]; H, W = lst.shape
ndvi, _ = rd("data/ndvi_median.tif"); nir, _ = rd("data/sr_median.tif", 4); sw1, _ = rd("data/sr_median.tif", 5)
dem, _ = rd("data/dem.tif"); dem[dem == -9999] = np.nan
io, _ = rd("data/io_lulc2023.tif")
urban = gpd.read_file("data/vector/ibadan.gpkg", layer="urban_extent").geometry.iloc[0]
bx = box(T.c, T.f - H*30, T.c + W*30, T.f)
study = urban.buffer(10000).intersection(bx)
gpd.GeoDataFrame(dict(name=["study_area"], area_km2=[study.area/1e6]), geometry=[study], crs=32631).to_file(
    "data/vector/ibadan.gpkg", layer="study_area", driver="GPKG")
print("study area km2: %.1f (urban %.1f)" % (study.area/1e6, urban.area/1e6))
with np.errstate(all="ignore"): ndbi = (sw1 - nir) / (sw1 + nir)
h, w = (H//3)*3, (W//3)*3
def agg(a, how="mean"):
    b = a[:h, :w].reshape(h//3, 3, w//3, 3)
    n = np.isfinite(b).sum(axis=(1, 3))
    with np.errstate(all="ignore"): m = np.nanmean(b, axis=(1, 3))
    m[n < 5] = np.nan; return m.astype("float32")
def frac(mask): return mask[:h, :w].reshape(h//3, 3, w//3, 3).mean(axis=(1, 3)).astype("float32")
T90 = rasterio.Affine(90, 0, T.c, 0, -90, T.f)
sa = rasterize([(study, 1)], out_shape=(h//3, w//3), transform=T90, fill=0).astype(bool)
ua = rasterize([(urban, 1)], out_shape=(h//3, w//3), transform=T90, fill=0).astype(bool)
layers = dict(lst=agg(lst), ndvi=agg(ndvi), ndbi=agg(ndbi), dem=agg(dem),
              f_built=frac(io == 7), f_tree=frac(io == 2), f_water=frac(io == 1), f_crop=frac(io == 5),
              f_range=frac(io == 11), f_bare=frac(io == 8))
# majority IO class at 90 m
cls = np.array([1, 2, 4, 5, 7, 8, 11]); stack = np.stack([frac(io == c) for c in cls])
layers["io_major"] = cls[stack.argmax(0)].astype("float32")
p90 = dict(driver="GTiff", crs="EPSG:32631", transform=T90, width=w//3, height=h//3, count=1, dtype="float32",
           nodata=np.nan, compress="deflate")
for k, a in layers.items():
    a = np.where(sa, a, np.nan)
    with rasterio.open(f"data/r90_{k}.tif", "w", **p90) as d: d.write(a, 1)
for k, a in dict(study_mask=sa, urban_mask=ua).items():
    with rasterio.open(f"data/r90_{k}.tif", "w", **dict(p90, dtype="uint8", nodata=None)) as d: d.write(a.astype("uint8"), 1)
v = sa & np.isfinite(layers["lst"])
print("90 m cells in study area:", int(sa.sum()), "valid LST:", int(v.sum()))
