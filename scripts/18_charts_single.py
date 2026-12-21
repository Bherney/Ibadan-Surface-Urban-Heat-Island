"""One chart per figure, each with a symbol legend (300 dpi PNG + PDF in figures/charts/)."""
import sys, os; sys.path.insert(0, "scripts"); import netretry
import json, numpy as np, pandas as pd, rasterio, geopandas as gpd
from rasterio import features
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, LogNorm
from matplotlib.patches import Patch
from matplotlib.lines import Line2D

OUT = "figures/charts"; os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.family": "Arial", "font.size": 10, "axes.labelsize": 10, "xtick.labelsize": 9, "ytick.labelsize": 9,
                     "legend.fontsize": 9, "axes.linewidth": 0.7, "axes.edgecolor": "#8a8a8a", "xtick.color": "#4a4a4a",
                     "ytick.color": "#4a4a4a", "axes.labelcolor": "#222222", "text.color": "#222222", "savefig.dpi": 300, "pdf.fonttype": 42})
INK, INK2, GRID = "#222222", "#5a5a5a", "#e7e7e7"
BLUE, ORANGE = "#257de0", "#f47230"
SEQ = LinearSegmentedColormap.from_list("blue", ["#cce3fd", "#84b9f3", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"])
LULC = {7: ("Built area", "#d7301f"), 5: ("Crops", "#f5a53c"), 11: ("Rangeland", "#e2cd8c"), 2: ("Trees", "#2f7a34"), 1: ("Water", "#4182cd")}
COLS = {v[0]: v[1] for v in LULC.values()}
M = "\u2212"

def style(ax, grid="y"):
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    ax.grid(axis=grid, color=GRID, lw=0.6); ax.set_axisbelow(True)

def save(fig, name):
    for e in ("png", "pdf"): fig.savefig(f"{OUT}/{name}.{e}", bbox_inches="tight", pad_inches=0.08)
    plt.close(fig); print("saved", name)

def rd(f):
    with rasterio.open(f) as r: return r.read(1).astype("float64")

# 1. LST vs NDVI -------------------------------------------------------------
st = json.load(open("out/lst_ndvi_stats.json"))
lst, ndvi, msk = rd("data/r90_lst.tif"), rd("data/r90_ndvi.tif"), rd("data/r90_study_mask.tif")
ok = (msk == 1) & np.isfinite(lst) & np.isfinite(ndvi); x, y = ndvi[ok], lst[ok]
fig, ax = plt.subplots(figsize=(6.3, 4.6))
hb = ax.hexbin(x, y, gridsize=75, cmap=SEQ, norm=LogNorm(), mincnt=1, linewidths=0, extent=(-0.2, 0.85, 26, 50))
xs = np.linspace(np.percentile(x, 0.5), np.percentile(x, 99.5), 50)
ax.plot(xs, st["intercept"] + st["slope"] * xs, color=INK, lw=1.6)
bins = np.linspace(xs[0], xs[-1], 26); mid = 0.5 * (bins[1:] + bins[:-1])
ax.plot(mid, [np.median(y[(x >= a) & (x < b)]) for a, b in zip(bins[:-1], bins[1:])], color=ORANGE, lw=1.6, ls=(0, (4, 2)))
ax.set_xlim(-0.2, 0.85); ax.set_ylim(26, 50); ax.set_xlabel("NDVI"); ax.set_ylabel("Land surface temperature (\u00b0C)"); style(ax, "both")
ci = st["r_ci95_block5km"].replace("-", M).replace(" to ", " to ")
h = [Line2D([], [], color=INK, lw=1.6), Line2D([], [], color=ORANGE, lw=1.6, ls=(0, (4, 2)))]
ax.legend(h, [f"OLS fit: LST = {st['intercept']:.1f} {M} {abs(st['slope']):.1f} \u00d7 NDVI",
              "Median LST per NDVI bin"], loc="upper right", frameon=True, facecolor="white", edgecolor="#dddddd",
          title=f"r = {st['r']:.2f}".replace("-", M) + f" (95 % CI {ci}), n = {st['n_90m']:,}", title_fontsize=8.5, alignment="left")
cb = fig.colorbar(hb, ax=ax, pad=0.02, fraction=0.045); cb.set_label("90 m cells per hexagon"); cb.outline.set_linewidth(0.4)
save(fig, "Chart1_LST_vs_NDVI")

# 2. LST by land cover ---------------------------------------------------------
lc = pd.read_csv("out/table_lst_by_landcover.csv"); lc = lc[lc.n_pure_90m >= 500].sort_values("mean")
fig, ax = plt.subplots(figsize=(6.3, 3.6)); yy = np.arange(len(lc))
ax.hlines(yy, lc.p10, lc.p90, color="#c9c9c9", lw=7, capstyle="round", zorder=1)
ax.scatter(lc["mean"], yy, s=70, c=[COLS[c] for c in lc.cls], edgecolors="white", linewidths=1.2, zorder=3)
for i, m in enumerate(lc["mean"]): ax.text(m, i + 0.24, f"{m:.1f} \u00b0C", ha="center", va="bottom", fontsize=8.5)
ax.set_yticks(yy, [f"{c} (n = {n:,})" for c, n in zip(lc.cls, lc.n_pure_90m)])
ax.set_xlabel("Land surface temperature (\u00b0C)"); ax.set_ylim(-0.6, len(lc) - 0.1); style(ax, "x")
h = [Line2D([], [], marker="o", ls="", color="#777777", mec="white", ms=8), Line2D([], [], color="#c9c9c9", lw=7)]
ax.legend(h, ["Mean LST (colour = land-cover class)", "10th\u201390th percentile"], loc="lower right", frameon=True, facecolor="white", edgecolor="#dddddd")
save(fig, "Chart2_LST_by_LandCover")

# 3-4. Transects -----------------------------------------------------------------
tr = pd.read_csv("out/transects.csv")
for name, ends, fn in [("W-E", ("West", "East"), "Chart3_Transect_West_East"), ("N-S", ("North", "South"), "Chart4_Transect_North_South")]:
    d = tr[tr.transect == name].sort_values("dist_m"); km = d.dist_m / 1000
    fig, (ax, sx) = plt.subplots(2, 1, figsize=(7.0, 4.0), sharex=True, gridspec_kw={"height_ratios": [1, 0.07], "hspace": 0.06})
    u = d.in_urban.values.astype(int); e = np.flatnonzero(np.diff(np.r_[0, u, 0]))
    for a, b in zip(e[::2], e[1::2]): ax.axvspan(km.iloc[a], km.iloc[b - 1], color="#f0f0f0", zorder=0, lw=0)
    ax.plot(km, d.lst, color="#b5b5b5", lw=0.6); ax.plot(km, d.lst_1km, color=INK, lw=1.8)
    ax.set_ylabel("Land surface temperature (\u00b0C)"); ax.set_ylim(28, 48); ax.set_xlim(-25, 25); style(ax)
    ax.text(0.0, 1.02, ends[0], transform=ax.transAxes, color=INK2, fontsize=9); ax.text(1.0, 1.02, ends[1], transform=ax.transAxes, color=INK2, fontsize=9, ha="right")
    cols = [LULC.get(int(c), ("", "#ffffff"))[1] if np.isfinite(c) else "#ffffff" for c in d.io_class]
    sx.bar(km, 1, width=0.09, color=cols, linewidth=0); sx.set_yticks([]); sx.set_ylim(0, 1)
    for s in sx.spines.values(): s.set_visible(False)
    sx.set_xlabel("Distance from city centre (km)")
    present = [k for k in [7, 5, 11, 2, 1] if k in set(d.io_class.dropna().astype(int))]
    h = [Line2D([], [], color="#b5b5b5", lw=1), Line2D([], [], color=INK, lw=1.8), Patch(color="#f0f0f0")] + [Patch(color=LULC[k][1]) for k in present]
    lab = ["LST, 90 m", "1 km moving mean", "Inside urban extent"] + [f"{LULC[k][0]} (strip)" for k in present]
    fig.legend(h, lab, loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=4, frameon=False, handlelength=1.8)
    save(fig, fn)

# 5. Urban vs rural distributions ------------------------------------------------
with rasterio.open("data/lst_median.tif") as r:
    L30 = r.read(1).astype("float64"); urb = gpd.read_file("data/vector/ibadan.gpkg", layer="urban_extent").to_crs(r.crs)
    U = features.rasterize(urb.geometry, out_shape=r.shape, transform=r.transform, fill=0, default_value=1)
R = rd("data/rural_ref_mask.tif")
lu, lr = L30[(U == 1) & np.isfinite(L30)], L30[(R == 1) & np.isfinite(L30)]
fig, ax = plt.subplots(figsize=(6.3, 4.0)); bins = np.arange(26, 50.01, 0.25); cx = 0.5 * (bins[1:] + bins[:-1])
for v, c in [(lr, BLUE), (lu, ORANGE)]:
    hst, _ = np.histogram(v, bins=bins, density=True)
    ax.fill_between(cx, hst, color=c, alpha=0.18, lw=0); ax.plot(cx, hst, color=c, lw=1.8); ax.axvline(v.mean(), color=c, lw=1.1, ls=(0, (4, 2)))
ax.annotate("", xy=(lu.mean(), 0.175), xytext=(lr.mean(), 0.175), arrowprops=dict(arrowstyle="<->", color=INK, lw=1))
ax.text((lu.mean() + lr.mean()) / 2, 0.18, f"SUHI = {lu.mean() - lr.mean():.2f} \u00b0C", ha="center", va="bottom", fontsize=9)
ax.set_xlim(27, 48); ax.set_ylim(0, 0.2); ax.set_xlabel("Land surface temperature (\u00b0C)"); ax.set_ylabel("Density"); style(ax)
h = [Patch(fc=BLUE + "40", ec=BLUE, lw=1.5), Patch(fc=ORANGE + "40", ec=ORANGE, lw=1.5), Line2D([], [], color=BLUE, ls=(0, (4, 2))), Line2D([], [], color=ORANGE, ls=(0, (4, 2)))]
ax.legend(h, [f"Rural reference ring (n = {len(lr):,} px)", f"Urban extent (n = {len(lu):,} px)", f"Rural mean {lr.mean():.1f} \u00b0C", f"Urban mean {lu.mean():.1f} \u00b0C"],
          loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2, frameon=False)
save(fig, "Chart5_Urban_vs_Rural_LST")

# 6. SUHI sensitivity ----------------------------------------------------------------
s = pd.read_csv("out/table_suhi_sensitivity.csv")
lo = s.ci95.str.split(" to ").str[0].astype(float); hi = s.ci95.str.split(" to ").str[1].astype(float)
lab = (s.definition.str.replace("MAIN: ", "", regex=False).str.replace(" / ", ", ", regex=False).str.replace("IO built>=", "IO built-up \u2265 ", regex=False)
       .str.replace("2021 built>=", "2021 built-up \u2265 ", regex=False).str.replace("+-", "\u00b1", regex=False)
       .str.replace("OLD (as submitted): ", "As submitted: ", regex=False).str.replace(", no exclusions", "", regex=False))
lab = [l[0].upper() + l[1:] for l in lab]
main = s.definition.str.startswith("MAIN").values; old = s.definition.str.startswith("OLD").values
fig, ax = plt.subplots(figsize=(7.0, 5.2)); yy = np.arange(len(s))[::-1]
for i in range(len(s)):
    c = BLUE if main[i] else ("#9a9a9a" if old[i] else INK)
    ax.hlines(yy[i], lo[i], hi[i], color=c, lw=1.8); ax.plot(s.suhi[i], yy[i], "o", ms=7 if main[i] else 5.5, color=c, mec="white", mew=1)
    ax.text(hi[i] + 0.05, yy[i], f"{s.suhi[i]:.2f}", va="center", fontsize=8.5, color=INK2)
ax.axvline(s.suhi[main].iloc[0], color=BLUE, lw=0.8, ls=(0, (3, 3)))
ax.set_yticks(yy, lab); ax.set_xlim(3.8, 6.6); style(ax, "x"); ax.set_xlabel("SUHI intensity (\u00b0C)")
for t, m, o in zip(ax.get_yticklabels(), main, old):
    if m: t.set_fontweight("bold")
    if o: t.set_color("#7a7a7a")
h = [Line2D([], [], color=BLUE, marker="o", ms=7, mec="white"), Line2D([], [], color=INK, marker="o", ms=5.5, mec="white"),
     Line2D([], [], color="#9a9a9a", marker="o", ms=5.5, mec="white"), Line2D([], [], color=BLUE, lw=0.8, ls=(0, (3, 3)))]
ax.legend(h, ["Main definition (estimate, 95 % CI)", "Alternative definitions", "Definition in submitted manuscript", "Main estimate"],
          loc="upper center", bbox_to_anchor=(0.35, -0.12), ncol=2, frameon=False)
save(fig, "Chart6_SUHI_Sensitivity")
