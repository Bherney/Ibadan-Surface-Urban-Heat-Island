"""Layers for the ArcGIS Pro layouts: water bodies (named where verified), transect lines, label points,
and display rasters masked to the study area."""
import sys; sys.path.insert(0, "scripts"); import netretry
import numpy as np, pandas as pd, geopandas as gpd, rasterio
from rasterio.features import shapes, rasterize
from shapely.geometry import shape, LineString
from pyproj import Transformer
G = "data/vector/ibadan.gpkg"; g = lambda l: gpd.read_file(G, layer=l)
sa = g("study_area").geometry.iloc[0]; sett = g("settlements")
# --- water bodies from WorldCover (>= 2 ha)
wc = rasterio.open("data/worldcover2021.tif"); a = wc.read(1)
polys = [shape(p) for p, v in shapes((a == 80).astype("uint8"), mask=(a == 80), transform=wc.transform) if v == 1]
wat = gpd.GeoDataFrame(geometry=polys, crs=32631); wat["area_ha"] = wat.area/1e4
wat = wat[wat.area_ha >= 2].reset_index(drop=True); wat["name"] = ""
tr = Transformer.from_crs(32631, 4326, always_xy=True)
for i, r in wat.iterrows():
    lon, lat = tr.transform(r.geometry.centroid.x, r.geometry.centroid.y); wat.loc[i, "lon"] = lon; wat.loc[i, "lat"] = lat
big = wat.area_ha.idxmax(); print("largest water body", wat.loc[big, ["area_ha", "lon", "lat"]].round(3).to_dict())
if 4.05 < wat.loc[big, "lon"] < 4.20: wat.loc[big, "name"] = "Asejire Reservoir"
for place, label in [("Eleyele", "Eleyele Lake"), ("IITA", "IITA Lake")]:
    p = sett[sett.FULL_NAME == place].geometry.iloc[0]
    d = wat.distance(p); k = d.idxmin(); print(place, "nearest water", round(d[k]), "m", round(wat.loc[k, "area_ha"], 1), "ha")
    if d[k] < 1500 and wat.loc[k, "name"] == "": wat.loc[k, "name"] = label
wat.to_file(G, layer="water", driver="GPKG"); print(wat[wat.name != ""][["name", "area_ha"]])
# --- transect lines (portion inside study area)
P = pd.read_csv("out/transects.csv")
lines = []
for t, d in P.groupby("transect"):
    ln = LineString(list(zip(d.x, d.y))).intersection(sa)
    lines.append(dict(name=t, geometry=ln))
gpd.GeoDataFrame(lines, crs=32631).to_file(G, layer="transects", driver="GPKG")
# --- labels
districts = ["Mapo", "Dugbe", "Mokola", "Old Bodija", "Agodi GRA", "Challenge", "Molete", "Bere", "Oja Oba", "Sango",
             "Agbowo", "University of Ibadan", "Eleyele", "Oke-Ado", "Agugu", "Yemetu", "Oranyan", "Ring Road", "Iwo Road",
             "Jericho", "Felele", "Odo Ona", "Olorunsogo", "Aperin", "Gbagi Market", "Ojoo", "Apata", "Akobo", "Elekuro", "Oluyole", "Liberty Stadium", "Sabo", "Onireke", "Monatan", "Samonda", "Bashorun"]
towns = ["Moniya", "Akinyele", "Ido", "Omin Adio", "Lalupon", "Egbeda", "Iyana Offa", "Akanran", "Idi Ayunre", "Olodo",
         "Apete", "Ajia", "IITA", "Ojoo", "Apata", "Akobo", "Ogbere", "Alakia", "Elebu", "Olomi", "Ologuneru"]
lab = sett[sett.FULL_NAME.isin(set(districts) | set(towns))].drop_duplicates("FULL_NAME").copy()
lab["tier"] = np.where(lab.FULL_NAME.isin(towns), "town", "district")
lab.loc[lab.FULL_NAME.isin(set(districts) & set(towns)), "tier"] = "both"
lab = lab[lab.within(sa)]
missing = (set(districts) | set(towns)) - set(lab.FULL_NAME); print("not found:", missing)
lab.to_file(G, layer="labels", driver="GPKG"); print(lab.tier.value_counts().to_dict())
# --- display rasters (masked to study area)
def mask_write(src_path, dst_path, band=1):
    s = rasterio.open(src_path); a = s.read(band).astype("float32")
    m = rasterize([(sa, 1)], out_shape=a.shape, transform=s.transform, fill=0).astype(bool)
    nod = s.nodata
    if nod is not None and not np.isnan(nod): a[a == nod] = np.nan
    a[~m] = np.nan
    with rasterio.open(dst_path, "w", **dict(s.profile, dtype="float32", nodata=-9999, count=1, compress="deflate")) as d:
        d.write(np.where(np.isfinite(a), a, -9999).astype("float32"), 1)
for sp, dp in [("data/lst_median.tif", "lst.tif"), ("data/ndvi_median.tif", "ndvi.tif"), ("data/io_lulc2023.tif", "lulc_io.tif"),
               ("data/r90_lst_resid_full.tif", "lst_resid.tif"), ("data/gi_bin_lst.tif", "gi_bin_lst.tif"),
               ("data/gi_bin_resid.tif", "gi_bin_resid.tif"), ("data/n_clear.tif", "n_clear.tif"), ("data/dem.tif", "dem.tif")]:
    mask_write(sp, "data/maps/" + dp)
print("rasters written")
