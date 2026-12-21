"""Reference layers on the same 30 m grid: Copernicus DEM GLO-30, ESA WorldCover 2021 (v200),
Impact Observatory annual LULC 2023 (io-lulc-annual-v02; latest year available). Nearest-neighbour for categorical, bilinear for DEM."""
import sys; sys.path.insert(0, "scripts"); from netretry import retry
import numpy as np, rasterio, pystac_client, planetary_computer
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from rasterio.merge import merge
from rasterio.transform import from_origin
from pyproj import Transformer
RES=30; CRS="EPSG:32631"
tr = Transformer.from_crs("EPSG:4326", CRS, always_xy=True)
xs, ys = zip(*[tr.transform(x, y) for x in (3.50, 4.25) for y in (7.05, 7.75)])
xmin, xmax = np.floor(min(xs)/RES)*RES, np.ceil(max(xs)/RES)*RES
ymin, ymax = np.floor(min(ys)/RES)*RES, np.ceil(max(ys)/RES)*RES
W_, H_ = int((xmax-xmin)/RES), int((ymax-ymin)/RES); T = from_origin(xmin, ymax, RES, RES)
BBOX=[3.48,7.03,4.27,7.77]
cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1", modifier=planetary_computer.sign_inplace)

def warp_items(items, asset, rs, dtype, nodata):
    out = np.full((H_, W_), nodata, dtype=dtype)
    @retry
    def one(it):
        with rasterio.open(it.assets[asset].href) as src, WarpedVRT(src, crs=CRS, transform=T, width=W_, height=H_,
                resampling=rs, src_nodata=src.nodata if src.nodata is not None else nodata, nodata=nodata) as v:
            return v.read(1)
    for it in items:
        a = one(it)
        out = np.where(out == nodata, a, out)
    return out

def save(path, a, dtype, nodata):
    with rasterio.open(path, "w", driver="GTiff", crs=CRS, transform=T, width=W_, height=H_, count=1,
                       dtype=dtype, nodata=nodata, compress="deflate", tiled=True) as d: d.write(a.astype(dtype), 1)

dem_items = list(cat.search(collections=["cop-dem-glo-30"], bbox=BBOX).items())
print("dem tiles", [i.id for i in dem_items])
save("data/dem.tif", warp_items(dem_items, "data", Resampling.bilinear, "float32", -9999), "float32", -9999)

wc = list(cat.search(collections=["esa-worldcover"], bbox=BBOX, query={"esa_worldcover:product_version": {"eq": "2.0.0"}}).items())
print("worldcover", [i.id for i in wc])
save("data/worldcover2021.tif", warp_items(wc, "map", Resampling.nearest, "uint8", 0), "uint8", 0)

io = list(cat.search(collections=["io-lulc-annual-v02"], bbox=BBOX, datetime="2023-01-01/2023-12-31").items())
print("io-lulc", [i.id for i in io])
save("data/io_lulc2023.tif", warp_items(io, "data", Resampling.nearest, "uint8", 0), "uint8", 0)
print("done")
