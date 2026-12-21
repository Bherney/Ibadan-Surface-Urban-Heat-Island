"""OLS vs spatial error and spatial lag models (GMM, spreg) on a 270 m grid (3x3 mean of the 90 m layers).
Queen contiguity, row-standardised. Reports coefficients, residual Moran's I and LM diagnostics."""
import sys; sys.path.insert(0, "scripts"); import netretry
import json, numpy as np, rasterio, scipy.sparse as sp
from libpysal.weights import WSP
import spreg, esda
R = lambda k: rasterio.open(f"data/r90_{k}.tif").read(1)
def agg(a):
    H, W = (a.shape[0]//3)*3, (a.shape[1]//3)*3
    b = a[:H, :W].reshape(H//3, 3, W//3, 3)
    with np.errstate(all="ignore"): m = np.nanmean(b, axis=(1, 3))
    m[np.isfinite(b).sum(axis=(1, 3)) < 5] = np.nan; return m
L = {k: agg(R(k)) for k in ("lst", "ndvi", "ndbi", "f_built", "dem")}
sa = agg(R("study_mask").astype("float32")) >= 0.99
v = sa & np.all([np.isfinite(a) for a in L.values()], axis=0)
H, W = v.shape; idx = -np.ones((H, W), int); idx[v] = np.arange(v.sum())
rows, cols = [], []
for dr in (-1, 0, 1):
    for dc in (-1, 0, 1):
        if dr == dc == 0: continue
        a = idx[max(dr, 0):H+min(dr, 0), max(dc, 0):W+min(dc, 0)]
        b = idx[max(-dr, 0):H+min(-dr, 0), max(-dc, 0):W+min(-dc, 0)]
        m = (a >= 0) & (b >= 0); rows.append(a[m]); cols.append(b[m])
n = int(v.sum()); A = sp.csr_matrix((np.ones(sum(len(r) for r in rows)), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n))
w = WSP(A).to_W(silence_warnings=True); w.transform = "r"
y = L["lst"][v][:, None]
Z = lambda a: ((a - a.mean()) / a.std())
Xr = np.column_stack([L[k][v] for k in ("ndvi", "ndbi", "f_built", "dem")]); names = ["NDVI", "NDBI", "built_frac", "elevation"]
out = dict(n_270m=n)
for tag, X, nm in [("ndvi_only", Xr[:, :1], names[:1]), ("full", Xr, names)]:
    ols = spreg.OLS(y, X, w=w, spat_diag=True, moran=True, name_x=nm, name_y="LST")
    err = spreg.GM_Error_Het(y, X, w=w, name_x=nm, name_y="LST")
    lag = spreg.GM_Lag(y, X, w=w, name_x=nm, name_y="LST")
    mi_ols = esda.Moran(ols.u.flatten(), w, permutations=0).I
    mi_err = esda.Moran(err.e_filtered.flatten(), w, permutations=0).I
    out[tag] = dict(
        ols=dict(coef=dict(zip(["const"]+nm, np.round(ols.betas.flatten(), 3).tolist())), r2=round(ols.r2, 3), resid_moran=round(mi_ols, 3),
                 LM_error=round(ols.lm_error[0], 1), LM_lag=round(ols.lm_lag[0], 1)),
        sem=dict(coef=dict(zip(["const"]+nm+["lambda"], np.round(err.betas.flatten(), 3).tolist())), pr2=round(err.pr2, 3),
                 se=dict(zip(["const"]+nm+["lambda"], np.round(np.sqrt(np.diag(err.vm)), 3).tolist())), resid_moran_filtered=round(mi_err, 3)),
        lag=dict(coef=dict(zip(["const"]+nm+["rho"], np.round(lag.betas.flatten(), 3).tolist())), pr2=round(lag.pr2, 3)))
    # standardised OLS for comparability
    std = spreg.OLS(Z(y), np.column_stack([Z(X[:, i]) for i in range(X.shape[1])]), name_x=nm)
    out[tag]["ols_std_beta"] = dict(zip(nm, np.round(std.betas.flatten()[1:], 3).tolist()))
json.dump(out, open("out/spatial_regression.json", "w"), indent=1); print(json.dumps(out, indent=1))
