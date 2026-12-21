"""Getis-Ord Gi* on the LST grid with fixed-distance binary weights (self included), as in ArcGIS Pro
Hot Spot Analysis, plus Incremental Spatial Autocorrelation (global Moran's I z-score vs distance, binary weights),
Benjamini-Hochberg FDR correction (ArcGIS 'Apply FDR correction'), and sensitivity to cell size, distance band and extent."""
import sys; sys.path.insert(0, "scripts"); import netretry
import json, numpy as np, pandas as pd, rasterio, geopandas as gpd
from scipy.signal import fftconvolve
from scipy.stats import norm
from rasterio.features import rasterize
lst90 = rasterio.open("data/r90_lst.tif"); T90 = lst90.transform
_l30 = rasterio.open("data/lst_median.tif").read(1)
_h, _w = (_l30.shape[0]//3)*3, (_l30.shape[1]//3)*3
_b = _l30[:_h, :_w].reshape(_h//3, 3, _w//3, 3)
with np.errstate(all="ignore"): LST = np.nanmean(_b, axis=(1, 3)).astype("float32")
LST[np.isfinite(_b).sum(axis=(1, 3)) < 5] = np.nan
H, W = LST.shape
if len(sys.argv) > 1 and sys.argv[1] == "resid":       # Gi* on residual LST (surface-adjusted)
    LST = rasterio.open("data/r90_lst_resid_full.tif").read(1)
TAG = sys.argv[1] if len(sys.argv) > 1 else "lst"
urban = gpd.read_file("data/vector/ibadan.gpkg", layer="urban_extent").geometry.iloc[0]

def grid(cell, buf_km):
    """LST on a `cell` m grid within urban extent + buf_km buffer."""
    f = cell // 90
    h, w = (H//f)*f, (W//f)*f
    with np.errstate(all="ignore"):
        a = np.nanmean(LST[:h, :w].reshape(h//f, f, w//f, f), axis=(1, 3)) if f > 1 else LST.copy()
    T = rasterio.Affine(cell, 0, T90.c, 0, -cell, T90.f)
    m = rasterize([(urban.buffer(buf_km*1000), 1)], out_shape=a.shape, transform=T, fill=0).astype(bool)
    a[~m] = np.nan
    return a, T

def kernel(d, cell, self_incl=True):
    r = int(d // cell); yy, xx = np.mgrid[-r:r+1, -r:r+1]
    k = ((xx**2 + yy**2) * cell**2 <= d**2).astype("float64")
    if not self_incl: k[r, r] = 0
    return k

def conv(a, k): return np.rint(fftconvolve(a, k, mode="same")*1e6)/1e6

def gi_star(a, cell, d):
    v = np.isfinite(a); x = np.where(v, a, 0.0); n = v.sum()
    xb = x[v].mean(); S = np.sqrt((x[v]**2).mean() - xb**2)
    k = kernel(d, cell)
    sw = conv(v.astype(float), k); swx = conv(x, k)
    num = swx - xb*sw; den = S*np.sqrt((n*sw - sw**2)/(n - 1))
    z = np.where(v, num/den, np.nan)
    return z, int(k.sum())

def bins(z, fdr=True):
    p = 2*norm.sf(np.abs(z)); v = np.isfinite(z); out = np.zeros(z.shape, "int8")
    pv = np.sort(p[v]); m = len(pv)
    for lev, a in ((1, 0.10), (2, 0.05), (3, 0.01)):
        if fdr:
            ok = pv <= a*np.arange(1, m+1)/m
            thr = pv[np.flatnonzero(ok).max()] if ok.any() else -1
        else: thr = a
        sig = v & (p <= thr)
        out[sig] = (lev*np.sign(z[sig])).astype("int8")
    return out

def moran_z(a, cell, d):
    v = np.isfinite(a); n = v.sum(); zz = np.where(v, a - a[v].mean(), 0.0)
    k = kernel(d, cell, self_incl=False)
    wi = conv(v.astype(float), k)*v; S0 = wi.sum()
    I = n/S0 * (zz*conv(zz, k)).sum()/(zz**2).sum()
    S1 = 2*S0; S2 = (4*wi**2).sum(); EI = -1/(n-1)
    VI = (n*n*S1 - n*S2 + 3*S0*S0)/((n*n - 1)*S0*S0) - EI**2
    return I, (I - EI)/np.sqrt(VI)

def summary(b, cell):
    v = b != -9
    tot = v.sum()
    d = {f"{'hot' if l > 0 else 'cold'}_{ {1:90, 2:95, 3:99}[abs(l)] }": round(100*(b == l).sum()/tot, 2) for l in (3, 2, 1, -1, -2, -3)}
    d["not_sig"] = round(100*(b == 0).sum()/tot, 2)
    d["hot_all"] = round(100*(b > 0).sum()/tot, 2); d["cold_all"] = round(100*((b < 0) & v).sum()/tot, 2)
    d["hot99_km2"] = round((b == 3).sum()*cell*cell/1e6, 1)
    return d

out = {}
# ---- 1. Incremental spatial autocorrelation (90 m, main extent)
a90, T = grid(90, 10)
isa = []
for d in [180, 270, 360, 450, 600, 750, 900, 1200, 1500, 2000, 2500, 3000, 4000, 5000]:
    I, z = moran_z(a90, 90, d); isa.append(dict(distance_m=d, moransI=round(I, 4), z=round(z, 1)))
    print(isa[-1], flush=True)
isa = pd.DataFrame(isa); isa.to_csv(f"out/table_isa_{TAG}.csv", index=False)
# distance-ring correlogram (Moran's I for pairs in each annulus) to describe the correlation length
v_ = np.isfinite(a90); zc = np.where(v_, a90 - a90[v_].mean(), 0.0); prev = 0
cor = []
for d in [180, 360, 540, 720, 900, 1200, 1500, 2000, 3000, 4000, 5000, 7500, 10000]:
    r_ = int(d//90); yy, xx = np.mgrid[-r_:r_+1, -r_:r_+1]; dist = np.sqrt(xx**2 + yy**2)*90
    k = ((dist <= d) & (dist > prev)).astype(float); prev = d
    wi = conv(v_.astype(float), k)*v_
    I = v_.sum()/wi.sum()*(zc*conv(zc, k)).sum()/(zc**2).sum(); cor.append(dict(ring_outer_m=d, moransI=round(I, 3)))
pd.DataFrame(cor).to_csv(f"out/table_correlogram_{TAG}.csv", index=False); print(cor, flush=True)
zz = isa.z.values; peaks = [i for i in range(1, len(zz)-1) if zz[i] > zz[i-1] and zz[i] >= zz[i+1]]
band = int(isa.distance_m[peaks[0]]) if peaks else None
print("first peak:", band)
out["isa_first_peak_m"] = band
if band is None: band = 130      # no ISA peak: 3x3 neighbourhood (cell + 8 neighbours, ~native 100 m TIRS); larger bands in sensitivity
# ---- 2. Main Gi*
z, nn = gi_star(a90, 90, band); b = bins(z, fdr=True)
b_main = np.where(np.isfinite(a90), b, -9).astype("int8")
prof = dict(driver="GTiff", crs="EPSG:32631", transform=T, width=a90.shape[1], height=a90.shape[0], count=1, compress="deflate")
with rasterio.open(f"data/gi_z_{TAG}.tif", "w", **prof, dtype="float32", nodata=np.nan) as d_: d_.write(z.astype("float32"), 1)
with rasterio.open(f"data/gi_bin_{TAG}.tif", "w", **prof, dtype="int8", nodata=-9) as d_: d_.write(b_main, 1)
out["main"] = dict(cell_m=90, band_m=band, neighbours_full=nn, fdr=True, extent="urban+10 km") | summary(b_main, 90)
print("MAIN", out["main"], flush=True)
# ---- 3. Sensitivity
rows = [dict(run="MAIN", cell_m=90, band_m=band, extent_km=10, fdr=True) | summary(b_main, 90) | dict(agree_hot_pct=100.0)]
hot_main = b_main > 0
def agree(bb, cell, Tb):
    """% of main hot-spot area (any confidence) also hot in run bb (compared on the 90 m grid)."""
    f = cell // 90
    up = np.kron(bb, np.ones((f, f), "int8"))[:hot_main.shape[0], :hot_main.shape[1]]
    pad = np.full(hot_main.shape, -9, "int8"); pad[:up.shape[0], :up.shape[1]] = up
    common = (pad != -9) & (b_main != -9)
    return round(100*((pad > 0) & hot_main & common).sum()/(hot_main & common).sum(), 1)
for cell, bd, ext, fdr in [(90, band, 10, False), (90, 270, 10, True), (90, 500, 10, True), (90, 1000, 10, True), (90, 2000, 10, True),
                           (180, band, 10, True), (270, band, 10, True), (270, 2000, 10, True),
                           (90, band, 5, True), (90, band, 15, True)]:
    if bd < 1.5*cell: bd = int(1.5*cell)
    a, Tb = grid(cell, ext); zz_, _ = gi_star(a, cell, bd); bb = np.where(np.isfinite(a), bins(zz_, fdr), -9).astype("int8")
    r = dict(run="sens", cell_m=cell, band_m=bd, extent_km=ext, fdr=fdr) | summary(bb, cell) | dict(agree_hot_pct=agree(bb, cell, Tb))
    rows.append(r); print(r, flush=True)
pd.DataFrame(rows).to_csv(f"out/table_hotspot_sensitivity_{TAG}.csv", index=False)
json.dump(out, open(f"out/hotspot_{TAG}.json", "w"), indent=1)
