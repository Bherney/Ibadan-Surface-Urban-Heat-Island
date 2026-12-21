"""(a) LST by land cover (IO 2023) with spatial block-bootstrap CIs and pairwise differences.
(b) LST-NDVI at 90 m: Pearson r with block-bootstrap CI, class-wise r, non-linearity, multiple regression,
    spatial error / lag models (spreg) on a 270 m grid."""
import sys; sys.path.insert(0, "scripts"); import netretry
import json, numpy as np, pandas as pd, rasterio, statsmodels.api as sm
rng = np.random.default_rng(1)
R = lambda k: rasterio.open(f"data/r90_{k}.tif").read(1)
lst, ndvi, ndbi, dem, fb = R("lst"), R("ndvi"), R("ndbi"), R("dem"), R("f_built")
maj = R("io_major"); sa = R("study_mask").astype(bool); H, W = lst.shape
F = {c: R(k) for c, k in [(1, "f_water"), (2, "f_tree"), (5, "f_crop"), (7, "f_built"), (8, "f_bare"), (11, "f_range")]}
NAMES = {1: "Water", 2: "Trees", 5: "Crops", 7: "Built area", 8: "Bare ground", 11: "Rangeland"}
v = sa & np.isfinite(lst) & np.isfinite(ndvi) & np.isfinite(ndbi) & np.isfinite(dem)
rows_i, cols_i = np.indices((H, W))
def blocks(km): s = int(km*1000/90); return (rows_i//s)*(W//s + 1) + cols_i//s
out = {}

# ---------- (a) land cover
B5 = blocks(5)
def boot_mean(m, n=1000):
    b = B5[m]; x = lst[m]; ub, inv = np.unique(b, return_inverse=True)
    s, c = np.bincount(inv, weights=x), np.bincount(inv)
    idx = rng.integers(0, len(s), (n, len(s)))
    return (s[idx].sum(1) / c[idx].sum(1))
lc_rows, boots = [], {}
for c, nm in NAMES.items():
    allm = v & (maj == c); pure = v & (F[c] >= 7/9)
    if pure.sum() < 50: pure = allm
    if allm.sum() == 0: continue
    bt = boot_mean(pure); boots[c] = bt
    x = lst[pure]
    lc_rows.append(dict(cls=nm, share_pct=round(100*allm.sum()/v.sum(), 1), n_pure_90m=int(pure.sum()),
                        mean=round(float(x.mean()), 2), sd=round(float(x.std()), 2),
                        p10=round(float(np.percentile(x, 10)), 2), p90=round(float(np.percentile(x, 90)), 2),
                        ci95=f"{np.percentile(bt, 2.5):.2f}-{np.percentile(bt, 97.5):.2f}",
                        mean_all_majority=round(float(lst[allm].mean()), 2), ndvi_median=round(float(np.median(ndvi[pure])), 3)))
lc = pd.DataFrame(lc_rows).sort_values("mean", ascending=False); lc.to_csv("out/table_lst_by_landcover.csv", index=False)
print(lc.to_string(index=False))
pairs = []
ks = list(boots)
for i in ks:
    for j in ks:
        if i < j:
            d = boots[i] - boots[j]; a, b = np.percentile(d, [2.5, 97.5])
            mi, mj = (v & (F[i] >= 7/9)), (v & (F[j] >= 7/9))
            xi, xj = lst[mi] if mi.sum() >= 50 else lst[v & (maj == i)], lst[mj] if mj.sum() >= 50 else lst[v & (maj == j)]
            # overlap: probability a random pixel of i is warmer than a random pixel of j (common-language effect size)
            si, sj = rng.choice(xi, 20000), rng.choice(xj, 20000)
            pairs.append(dict(pair=f"{NAMES[i]} - {NAMES[j]}", diff=round(float(d.mean()), 2), ci95=f"{a:.2f} to {b:.2f}",
                              significant=bool(a > 0 or b < 0), p_i_warmer=round(float((si > sj).mean()), 3)))
pairs = pd.DataFrame(pairs); pairs.to_csv("out/table_landcover_pairwise.csv", index=False); print(pairs.to_string(index=False))

# ---------- (b) LST-NDVI
x, y = ndvi[v], lst[v]
r = np.corrcoef(x, y)[0, 1]; ols = sm.OLS(y, sm.add_constant(x)).fit()
res = dict(n_90m=int(v.sum()), r=round(r, 3), r2=round(r**2, 3), intercept=round(ols.params[0], 2), slope=round(ols.params[1], 2))
for km in (2, 5, 10):
    Bk = blocks(km)[v]; ub, inv = np.unique(Bk, return_inverse=True)
    members = [np.flatnonzero(inv == k) for k in range(len(ub))]
    rs, sl = [], []
    for _ in range(500):
        idx = np.concatenate([members[k] for k in rng.integers(0, len(members), len(members))])
        xx, yy = x[idx], y[idx]; rs.append(np.corrcoef(xx, yy)[0, 1]); sl.append(np.polyfit(xx, yy, 1)[0])
    res[f"r_ci95_block{km}km"] = f"{np.percentile(rs, 2.5):.3f} to {np.percentile(rs, 97.5):.3f}"
    res[f"slope_ci95_block{km}km"] = f"{np.percentile(sl, 2.5):.2f} to {np.percentile(sl, 97.5):.2f}"
# class-wise
res["classwise"] = {}
for c, nm in NAMES.items():
    m = v & (F[c] >= 7/9)
    if m.sum() > 200:
        rr = np.corrcoef(ndvi[m], lst[m])[0, 1]; s = np.polyfit(ndvi[m], lst[m], 1)[0]
        res["classwise"][nm] = dict(n=int(m.sum()), r=round(rr, 3), slope=round(s, 2))
# non-linearity
X1 = sm.add_constant(np.column_stack([x])); X2 = sm.add_constant(np.column_stack([x, x**2]))
m1, m2 = sm.OLS(y, X1).fit(), sm.OLS(y, X2).fit()
knot = 0.35; X3 = sm.add_constant(np.column_stack([x, np.clip(x - knot, 0, None)])); m3 = sm.OLS(y, X3).fit()
res["nonlinear"] = dict(linear_r2=round(m1.rsquared, 4), quad_r2=round(m2.rsquared, 4), quad_coef=[round(c, 2) for c in m2.params],
                        piecewise_r2=round(m3.rsquared, 4), piecewise_slopes=[round(m3.params[1], 2), round(m3.params[1] + m3.params[2], 2)],
                        aic=dict(linear=round(m1.aic), quad=round(m2.aic), piecewise=round(m3.aic)))
# multiple regression (standardised)
Z = lambda a: (a - a.mean()) / a.std()
Xm = np.column_stack([Z(ndvi[v]), Z(ndbi[v]), Z(fb[v]), Z(dem[v])]); mm = sm.OLS(Z(y), sm.add_constant(Xm)).fit()
from statsmodels.stats.outliers_influence import variance_inflation_factor as vif
res["multiple_std"] = dict(names=["NDVI", "NDBI", "built_frac", "elevation"], beta=[round(b, 3) for b in mm.params[1:]],
                           r2=round(mm.rsquared, 3), vif=[round(vif(sm.add_constant(Xm), i), 2) for i in range(1, 5)])
for k in ("NDVI", "NDBI", "built_frac", "elevation"): pass
json.dump(res, open("out/lst_ndvi_stats.json", "w"), indent=1); print(json.dumps(res, indent=1))
