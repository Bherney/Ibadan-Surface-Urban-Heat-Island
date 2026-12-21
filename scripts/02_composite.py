"""Build cloud-masked dry-season (1 Dec 2024 - 28 Feb 2025) composites from Landsat 8/9 C2 L2, WRS-2 path 191.
Outputs (EPSG:32631, 30 m grid):
  lst_median.tif   median LST (deg C) of clear observations
  ndvi_median.tif  median of per-date NDVI
  sr_median.tif    median surface reflectance, bands blue, green, red, nir08, swir16, swir22
  n_clear.tif      number of clear observations per pixel
  stqa_mean.tif    mean ST uncertainty (K) of the observations used
  emis_median.tif  median surface emissivity (L2 EMIS band) - to document the NDVI-emissivity coupling
  per_date_lst/    single-date LST (for sensitivity checks)
Masking: QA_PIXEL bits 0 fill, 1 dilated cloud, 2 cirrus, 3 cloud, 4 cloud shadow, 5 snow; QA_RADSAT != 0;
         ST_QA uncertainty > ST_UNC_MAX K.
"""
import sys; sys.path.insert(0, "scripts"); from netretry import retry
import os, json, numpy as np, pandas as pd, pystac, planetary_computer, rasterio
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from pyproj import Transformer

ST_UNC_MAX = 3.0        # K; set after inspecting ST_QA distribution (logged below)
DST_CRS = "EPSG:32631"; RES = 30
tr = Transformer.from_crs("EPSG:4326", DST_CRS, always_xy=True)
xs, ys = zip(*[tr.transform(x, y) for x in (3.50, 4.25) for y in (7.05, 7.75)])
xmin, xmax = np.floor(min(xs)/RES)*RES, np.ceil(max(xs)/RES)*RES
ymin, ymax = np.floor(min(ys)/RES)*RES, np.ceil(max(ys)/RES)*RES
W_, H_ = int((xmax-xmin)/RES), int((ymax-ymin)/RES)
TRANSFORM = from_origin(xmin, ymax, RES, RES)
PROFILE = dict(driver="GTiff", crs=DST_CRS, transform=TRANSFORM, width=W_, height=H_,
               compress="deflate", tiled=True, blockxsize=512, blockysize=512, BIGTIFF="IF_SAFER")
print("grid", W_, H_, xmin, ymin, xmax, ymax)

ic = pystac.ItemCollection.from_file("data/items.json")
items = [it for it in ic if it.properties.get("landsat:wrs_path") == "191"]
dates = sorted({it.datetime.date().isoformat() for it in items})

@retry
def read(item, key, resampling=Resampling.nearest):
    href = planetary_computer.sign(item.assets[key].href)
    with rasterio.open(href) as src, WarpedVRT(src, crs=DST_CRS, transform=TRANSFORM, width=W_, height=H_,
                                               resampling=resampling, nodata=0) as vrt:
        return vrt.read(1)

def read_date(date, key, resampling=Resampling.nearest):
    """Mosaic rows 054/055 of one date (row 055 first; fill gaps from 054)."""
    out = None
    for it in sorted([i for i in items if i.datetime.date().isoformat() == date], key=lambda i: i.id, reverse=True):
        a = read(it, key, resampling)
        if out is None: out = a; continue
        empty = (out <= 0) | ((out == 1) & (key in ("qa_pixel", "qa_radsat")))   # QA fill value is 1
        out = np.where(empty, a, out)
    return out

os.makedirs("data/per_date_lst", exist_ok=True)
masks, log = {}, []
for d in dates:
    qa = read_date(d, "qa_pixel"); rs = read_date(d, "qa_radsat"); stqa = read_date(d, "qa")
    clear = (qa > 1) & ((qa & 0b111111) == 0) & ((rs & 0xFFFE) == 0)   # ignore radsat bit 0 (fill)
    unc = stqa * 0.01
    ok_unc = clear & (stqa > 0) & (unc <= ST_UNC_MAX)
    masks[d] = ok_unc
    valid = qa > 1
    log.append(dict(date=d, valid_px=int(valid.sum()), clear_pct=round(100*clear.sum()/max(valid.sum(),1),1),
                    used_pct=round(100*ok_unc.sum()/max(valid.sum(),1),1),
                    stqa_median_clear=round(float(np.median(unc[clear])),2) if clear.any() else None,
                    stqa_p90_clear=round(float(np.percentile(unc[clear],90)),2) if clear.any() else None))
    print(log[-1], flush=True)
pd.DataFrame(log).to_csv("data/scene_log.csv", index=False)
n_clear = np.sum([masks[d] for d in dates], axis=0).astype("uint8")

def median_of(key, scale, offset, resampling=Resampling.nearest, per_date_save=None):
    stack = np.full((len(dates), H_, W_), np.nan, dtype="float32")
    for i, d in enumerate(dates):
        a = read_date(d, key, resampling).astype("float32")
        v = masks[d] & (a > 0)
        stack[i][v] = a[v]*scale + offset
        if per_date_save: per_date_save(d, stack[i])
    return stack

def save(path, arr, dtype="float32", nodata=np.nan, count=1, desc=None):
    p = dict(PROFILE, dtype=dtype, count=count, nodata=nodata)
    with rasterio.open(path, "w", **p) as dst:
        if count == 1: dst.write(arr.astype(dtype), 1)
        else: dst.write(arr.astype(dtype))
        if desc:
            for i, s in enumerate(desc, 1): dst.set_band_description(i, s)

save("data/n_clear.tif", n_clear, "uint8", 0)
# LST (deg C): USGS C2 L2 ST scale 0.00341802, offset 149.0 K
lst_stack = median_of("lwir11", 0.00341802, 149.0 - 273.15,
                      per_date_save=lambda d, a: save(f"data/per_date_lst/lst_{d}.tif", a))
with np.errstate(all="ignore"):
    save("data/lst_median.tif", np.nanmedian(lst_stack, axis=0))
del lst_stack
unc = median_of("qa", 0.01, 0.0)
with np.errstate(all="ignore"): save("data/stqa_mean.tif", np.nanmean(unc, axis=0))
del unc
em = median_of("emis", 0.0001, 0.0)
with np.errstate(all="ignore"): save("data/emis_median.tif", np.nanmedian(em, axis=0))
del em
# Surface reflectance: scale 0.0000275, offset -0.2
bands = ["blue", "green", "red", "nir08", "swir16", "swir22"]
sr = {}
for b in bands:
    s = median_of(b, 0.0000275, -0.2)
    sr[b] = s
    print("read", b, flush=True)
with np.errstate(all="ignore"):
    ndvi = (sr["nir08"] - sr["red"]) / (sr["nir08"] + sr["red"])
    save("data/ndvi_median.tif", np.nanmedian(ndvi, axis=0))
    del ndvi
    save("data/sr_median.tif", np.stack([np.nanmedian(sr[b], axis=0) for b in bands]), count=len(bands), desc=bands)
json.dump(dict(dates=dates, items=[i.id for i in items], st_unc_max=ST_UNC_MAX, grid=[W_, H_, xmin, ymin, xmax, ymax]),
          open("data/composite_meta.json", "w"), indent=1)
print("done")
