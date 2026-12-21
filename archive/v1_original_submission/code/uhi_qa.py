"""
uhi_qa.py
Accuracy checkpoints and quick-look visuals, shared by every stage.

The idea: after each processing step you call checkpoint(...) to test the
numbers against sensible bounds, and quicklook(...) to write a PNG you can
open and examine. If a checkpoint fails, the script stops, so a problem is
caught before it flows into the next stage.
"""
import os
import numpy as np
import arcpy

# matplotlib ships with the ArcGIS Pro conda environment
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


class CheckpointError(Exception):
    pass


def checkpoint(name, passed, detail=""):
    """Print a PASS/FAIL line. Raise (stop the run) on failure."""
    tag = "PASS" if passed else "FAIL"
    print(f"  [{tag}] {name}{('  ->  ' + detail) if detail else ''}")
    if not passed:
        raise CheckpointError(f"Checkpoint failed: {name} :: {detail}")


def raster_stats(raster):
    """Return (min, max, mean, std, nodata_fraction) for a raster, ignoring NoData."""
    arr = arcpy.RasterToNumPyArray(raster, nodata_to_value=np.nan)
    arr = arr.astype("float64")
    total = arr.size
    valid = arr[~np.isnan(arr)]
    nod = 1.0 - (valid.size / total) if total else 1.0
    if valid.size == 0:
        return None, None, None, None, nod
    return (float(valid.min()), float(valid.max()),
            float(valid.mean()), float(valid.std()), float(nod))


def describe_raster(raster, label=""):
    """Print a compact numeric summary plus CRS and cell size for a raster."""
    r = arcpy.Raster(raster) if not isinstance(raster, arcpy.Raster) else raster
    mn, mx, mean, std, nod = raster_stats(r)
    sr = r.spatialReference
    print(f"  {label or r.name}")
    print(f"    CRS       : {sr.name}  (EPSG {sr.factoryCode})")
    print(f"    cell size : {r.meanCellWidth:.2f} x {r.meanCellHeight:.2f}")
    print(f"    extent    : {r.extent.XMin:.0f}, {r.extent.YMin:.0f} .. "
          f"{r.extent.XMax:.0f}, {r.extent.YMax:.0f}")
    if mn is not None:
        print(f"    values    : min {mn:.2f}  max {mx:.2f}  mean {mean:.2f}  std {std:.2f}")
    print(f"    NoData    : {nod*100:.1f}%")
    return mn, mx, mean, std, nod


def quicklook(raster, out_png, title, cmap="inferno", units="",
              vmin=None, vmax=None):
    """Save a labelled PNG of a raster so you can visually confirm the result."""
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    arr = arcpy.RasterToNumPyArray(raster, nodata_to_value=np.nan).astype("float64")
    fig, ax = plt.subplots(figsize=(7, 6))
    im = ax.imshow(arr, cmap=cmap, vmin=vmin, vmax=vmax)
    ax.set_title(title, fontsize=12, fontweight="bold")
    ax.axis("off")
    cb = plt.colorbar(im, ax=ax, shrink=0.8)
    if units:
        cb.set_label(units)
    fig.tight_layout()
    fig.savefig(out_png, dpi=130)
    plt.close(fig)
    print(f"    quick-look saved: {out_png}")


def quicklook_vectors(layers, out_png, title, extent=None):
    """
    Save a PNG of one or more polygon/line layers for visual checking.
    layers: list of (feature_class_path, edgecolor, facecolor_or_None, label)
    """
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig, ax = plt.subplots(figsize=(7, 7))
    for fc, edge, face, label in layers:
        shp = arcpy.Describe(fc).shapeType
        first = True
        with arcpy.da.SearchCursor(fc, ["SHAPE@"]) as cur:
            for (geom,) in cur:
                if geom is None:
                    continue
                for part in geom:
                    xs, ys = [], []
                    for pt in part:
                        if pt:
                            xs.append(pt.X); ys.append(pt.Y)
                    if shp == "Polygon":
                        ax.fill(xs, ys, facecolor=(face or "none"),
                                edgecolor=edge, lw=1.5,
                                label=label if first else None, alpha=0.5 if face else 1)
                    else:
                        ax.plot(xs, ys, color=edge, lw=2,
                                label=label if first else None)
                    first = False
    ax.set_title(title, fontsize=12, fontweight="bold")
    ax.set_aspect("equal"); ax.legend(loc="upper right", fontsize=8)
    ax.ticklabel_format(style="plain")
    fig.tight_layout(); fig.savefig(out_png, dpi=130); plt.close(fig)
    print(f"    quick-look saved: {out_png}")
