"""(a) Ward Gi* results (from ArcGIS) with settlement names; (b) W-E and N-S transects through the centroid of the
5 inner-city LGAs, sampled every 90 m on the 90 m LST grid, 1 km moving average, with IO land cover strip."""
import sys; sys.path.insert(0, "scripts"); import netretry
import numpy as np, pandas as pd, geopandas as gpd, rasterio, json
gdb = "data/ibadan_uhi.gdb"
wg = {f: gpd.read_file(gdb, layer=f"wards_gi_{f}") for f in ("lst_mean", "resid_mean")}
ws = gpd.read_file("data/vector/ibadan.gpkg", layer="wards_stats")
sett = gpd.read_file("data/vector/ibadan.gpkg", layer="settlements")
j = gpd.sjoin(sett, ws[["wid", "geometry"]], predicate="within")
names = j.groupby("wid").FULL_NAME.apply(lambda s: ", ".join(sorted(set(s))[:6]))
ws["settlements"] = ws.wid.map(names).fillna("")
# HotSpots output keeps feature order via SOURCE_ID (1-based OID of input)
for f, g in wg.items():
    ws[f"gi_bin_{f}"] = g.sort_values("SOURCE_ID").Gi_Bin.values
    ws[f"gi_z_{f}"] = g.sort_values("SOURCE_ID").GiZScore.values
cols = ["LGA", "Ward_Name", "area_km2", "lst_mean", "resid_mean", "gi_bin_lst_mean", "gi_bin_resid_mean", "built_pct", "settlements"]
t = ws[cols].sort_values(["gi_bin_resid_mean", "resid_mean"], ascending=False).round(2)
t.to_csv("out/table_wards_gi.csv", index=False)
print("Ward hot spots (LST):", int((ws.gi_bin_lst_mean > 0).sum()), " residual:", int((ws.gi_bin_resid_mean > 0).sum()))
print(t[t.gi_bin_resid_mean > 0].head(20).to_string(index=False))
print("LGA x hot (residual) wards:"); print(ws[ws.gi_bin_resid_mean > 0].groupby("LGA").size().to_string())
ws.to_file("data/vector/ibadan.gpkg", layer="wards_stats", driver="GPKG")
# ---- transects
core = gpd.read_file("data/vector/ibadan.gpkg", layer="core_5lga_old").geometry.iloc[0]
cx, cy = core.centroid.x, core.centroid.y
src = rasterio.open("data/r90_lst.tif"); T = src.transform
_l = rasterio.open("data/lst_median.tif").read(1); h, w = (_l.shape[0]//3)*3, (_l.shape[1]//3)*3
with np.errstate(all="ignore"): lst = np.nanmean(_l[:h, :w].reshape(h//3, 3, w//3, 3), axis=(1, 3))
maj = rasterio.open("data/r90_io_major.tif").read(1)
io = rasterio.open("data/io_lulc2023.tif").read(1); iomaj = np.full(lst.shape, np.nan)
cls = np.array([1, 2, 5, 7, 8, 11]); st = np.stack([(io[:h, :w] == c).reshape(h//3, 3, w//3, 3).mean(axis=(1, 3)) for c in cls]); iomaj = cls[st.argmax(0)]
urb = rasterio.open("data/r90_urban_mask.tif").read(1)
d = np.arange(-25000, 25001, 90)
prof = []
for name, dx, dy in [("W-E", 1, 0), ("N-S", 0, -1)]:
    xs, ys = cx + d*dx, cy + d*dy
    rr, cc = rasterio.transform.rowcol(T, xs, ys); rr, cc = np.array(rr), np.array(cc)
    ok = (rr >= 0) & (rr < lst.shape[0]) & (cc >= 0) & (cc < lst.shape[1])
    v = np.full(len(d), np.nan); v[ok] = lst[rr[ok], cc[ok]]
    lc = np.zeros(len(d), int); lc[ok] = iomaj[rr[ok], cc[ok]]
    u = np.zeros(len(d), int); u[ok] = urb[rr[ok], cc[ok]]
    sm = pd.Series(v).rolling(11, center=True, min_periods=6).mean().values     # ~1 km
    prof.append(pd.DataFrame(dict(transect=name, dist_m=d, x=xs, y=ys, lst=v, lst_1km=sm, io_class=lc, in_urban=u)))
P = pd.concat(prof); P.to_csv("out/transects.csv", index=False)
summ = {}
for name, g in P.groupby("transect"):
    neg, pos = ("west", "east") if name == "W-E" else ("north", "south")
    a = g.set_index("dist_m").lst_1km
    summ[name] = {"centre_0-2km": round(a[(a.index.to_series().abs() <= 2000)].mean(), 2),
                  f"{neg}_10-20km": round(a[(a.index <= -10000) & (a.index >= -20000)].mean(), 2),
                  f"{pos}_10-20km": round(a[(a.index >= 10000) & (a.index <= 20000)].mean(), 2),
                  "max_1km": round(a.max(), 2), "max_at_m": int(a.idxmax())}
    # secondary peaks beyond 8 km from centre
    s = a.values; idx = [i for i in range(11, len(s)-11) if np.isfinite(s[i]) and s[i] == np.nanmax(s[i-11:i+12]) and abs(a.index[i]) > 8000]
    pk = []
    for i in idx:
        x, y = g.x.values[i], g.y.values[i]
        nn = sett.distance(gpd.points_from_xy([x], [y], crs=32631)[0]).idxmin()
        pk.append(dict(dist_m=int(a.index[i]), lst_1km=round(float(s[i]), 2), nearest_settlement=sett.FULL_NAME[nn]))
    summ[name]["secondary_peaks"] = sorted(pk, key=lambda p: -p["lst_1km"])[:4]
json.dump(summ, open("out/transect_summary.json", "w"), indent=1); print(json.dumps(summ, indent=1))
