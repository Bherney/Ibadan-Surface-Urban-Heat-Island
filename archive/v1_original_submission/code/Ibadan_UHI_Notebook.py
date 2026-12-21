# ======================================================================
# IBADAN URBAN HEAT ISLAND  ·  compiled ArcGIS Pro Notebook
# One script, run cell by cell. Earth Engine prepares the data, ArcPy does
# the analysis. Every stage prints PASS/FAIL checkpoints and saves quick-look
# PNGs so you can confirm each step before moving on.
#
# HOW TO USE: paste each numbered CELL into its own notebook cell, in order.
# Run a cell with Shift+Enter. Read the checkpoints, open the PNGs, then go on.
# ======================================================================


# ==========================  CELL 1  ==================================
# Configuration and shared helpers. Edit the paths, then run once.
# ======================================================================
import os, numpy as np, arcpy
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ---- EDIT THESE PATHS ----
ROOT     = r"C:\GIS\Ibadan_UHI"
DATA_DIR = os.path.join(ROOT, "landsat")                        # EE composites land here
BOUNDARY = os.path.join(ROOT, "boundary", "ibadan_metro.shp")   # your metro polygon
GDB      = os.path.join(ROOT, "Ibadan_UHI.gdb")
FIG_DIR  = os.path.join(ROOT, "figures")

# ---- Earth Engine ----
EE_PROJECT   = "ee-waheebtemitope"
DRIVE_FOLDER = "Ibadan_UHI_EE"
CLOUD_MAX    = 20

# ---- study parameters ----
EPSG            = 32631     # WGS84 / UTM Zone 31N
CELL_SIZE       = 30
RURAL_BUFFER_KM = 15
YEARS_LIST      = [2001, 2009, 2017, 2025]

# ---- Landsat C2 L2 constants (do not change) ----
ST_SCALE, ST_OFFSET = 0.00341802, 149.0
SR_SCALE, SR_OFFSET = 0.0000275, -0.2
LST_MIN_C, LST_MAX_C = 10.0, 60.0
NDVI_MIN,  NDVI_MAX  = -1.0, 1.0

# composite files produced by Earth Engine (Cell 3), read by Cell 4
YEARS = {y: {"lst":  os.path.join(DATA_DIR, f"LST_{y}.tif"),
             "ndvi": os.path.join(DATA_DIR, f"NDVI_{y}.tif")} for y in YEARS_LIST}

SR = arcpy.SpatialReference(EPSG)
arcpy.env.overwriteOutput = True
arcpy.env.outputCoordinateSystem = SR
os.makedirs(FIG_DIR, exist_ok=True)
out = lambda n: os.path.join(GDB, n)

class CheckpointError(Exception): pass

def checkpoint(name, passed, detail=""):
    print(f"  [{'PASS' if passed else 'FAIL'}] {name}{('  ->  ' + detail) if detail else ''}")
    if not passed:
        raise CheckpointError(f"{name} :: {detail}")

def raster_stats(raster):
    arr = arcpy.RasterToNumPyArray(raster, nodata_to_value=np.nan).astype("float64")
    valid = arr[~np.isnan(arr)]
    nod = 1.0 - (valid.size / arr.size) if arr.size else 1.0
    if valid.size == 0: return None, None, None, None, nod
    return float(valid.min()), float(valid.max()), float(valid.mean()), float(valid.std()), float(nod)

def describe_raster(raster, label=""):
    r = arcpy.Raster(raster) if not isinstance(raster, arcpy.Raster) else raster
    mn, mx, mean, std, nod = raster_stats(r)
    sr = r.spatialReference
    print(f"  {label or r.name}: CRS {sr.name} (EPSG {sr.factoryCode}), "
          f"cell {r.meanCellWidth:.0f} m")
    if mn is not None:
        print(f"    min {mn:.2f}  max {mx:.2f}  mean {mean:.2f}  std {std:.2f}  NoData {nod*100:.1f}%")
    return mn, mx, mean, std, nod

def quicklook(raster, out_png, title, cmap="inferno", units="", vmin=None, vmax=None):
    arr = arcpy.RasterToNumPyArray(raster, nodata_to_value=np.nan).astype("float64")
    fig, ax = plt.subplots(figsize=(7, 6))
    im = ax.imshow(arr, cmap=cmap, vmin=vmin, vmax=vmax)
    ax.set_title(title, fontsize=12, fontweight="bold"); ax.axis("off")
    cb = plt.colorbar(im, ax=ax, shrink=0.8)
    if units: cb.set_label(units)
    fig.tight_layout(); fig.savefig(out_png, dpi=130); plt.show(); plt.close(fig)
    print(f"    saved {out_png}")

def quicklook_vectors(layers, out_png, title):
    fig, ax = plt.subplots(figsize=(7, 7))
    for fc, edge, face, label in layers:
        shp = arcpy.Describe(fc).shapeType; first = True
        with arcpy.da.SearchCursor(fc, ["SHAPE@"]) as cur:
            for (geom,) in cur:
                if geom is None: continue
                for part in geom:
                    xs, ys = [], []
                    for pt in part:
                        if pt: xs.append(pt.X); ys.append(pt.Y)
                    if shp == "Polygon":
                        ax.fill(xs, ys, facecolor=(face or "none"), edgecolor=edge,
                                lw=1.5, alpha=0.5 if face else 1, label=label if first else None)
                    else:
                        ax.plot(xs, ys, color=edge, lw=2, label=label if first else None)
                    first = False
    ax.set_title(title, fontsize=12, fontweight="bold"); ax.set_aspect("equal")
    ax.legend(loc="upper right", fontsize=8); ax.ticklabel_format(style="plain")
    fig.tight_layout(); fig.savefig(out_png, dpi=130); plt.show(); plt.close(fig)
    print(f"    saved {out_png}")

print("Cell 1 done: config and helpers loaded.")


# ==========================  CELL 2  ==================================
# STAGE 1 - study geometry: metro, study area, rural ring, transects.
# ======================================================================
if not arcpy.Exists(GDB):
    arcpy.management.CreateFileGDB(os.path.dirname(GDB), os.path.basename(GDB))

metro_utm = out("metro_utm")
arcpy.management.Project(BOUNDARY, metro_utm, SR)
checkpoint("metro projected to UTM 31N",
           arcpy.Describe(metro_utm).spatialReference.factoryCode == EPSG)

study_area = out("study_area")
arcpy.analysis.PairwiseBuffer(metro_utm, study_area, f"{RURAL_BUFFER_KM} Kilometers", dissolve_option="ALL")
rural_ring = out("rural_ring")
arcpy.analysis.PairwiseErase(study_area, metro_utm, rural_ring)

def area_km2(fc):
    tot = 0.0
    with arcpy.da.SearchCursor(fc, ["SHAPE@AREA"]) as cur:
        for (a,) in cur: tot += a
    return tot / 1_000_000.0

m_km2, s_km2, r_km2 = area_km2(metro_utm), area_km2(study_area), area_km2(rural_ring)
print(f"  metro {m_km2:,.0f} km2 | study {s_km2:,.0f} km2 | rural {r_km2:,.0f} km2")
checkpoint("study area larger than metro", s_km2 > m_km2)
checkpoint("rural ring meaningful", r_km2 > 0.3 * s_km2, f"{100*r_km2/s_km2:.0f}% of study")

# transects from metro centroid to the study-area edges
with arcpy.da.SearchCursor(metro_utm, ["SHAPE@TRUECENTROID"]) as cur:
    for (c,) in cur: cx, cy = c; break
ext = arcpy.Describe(study_area).extent
def make_line(name, p1, p2):
    fc = out(name)
    arcpy.management.CreateFeatureclass(GDB, name, "POLYLINE", spatial_reference=SR)
    with arcpy.da.InsertCursor(fc, ["SHAPE@"]) as ic:
        ic.insertRow([arcpy.Polyline(arcpy.Array([arcpy.Point(*p1), arcpy.Point(*p2)]), SR)])
    return fc
transect_we = make_line("transect_WE", (ext.XMin, cy), (ext.XMax, cy))
transect_ns = make_line("transect_NS", (cx, ext.YMin), (cx, ext.YMax))
checkpoint("two transects created", True, "west-east and north-south")

quicklook_vectors(
    [(study_area, "#888888", None, "study area"),
     (rural_ring, "#2E8B3D", "#cfe3d0", "rural ring"),
     (metro_utm,  "#15315c", "#cfe0f5", "metro (urban)"),
     (transect_we, "#d9a441", None, "transect W-E"),
     (transect_ns, "#E8821A", None, "transect N-S")],
    os.path.join(FIG_DIR, "01_study_geometry.png"),
    "Ibadan UHI  |  study geometry (UTM 31N)")
print("Cell 2 done: confirm the metro sits inside the rural ring, transects cross the city.")


# ==========================  CELL 3  ==================================
# EARTH ENGINE - dry-season median LST (Celsius) + NDVI per epoch, export to Drive.
# Run ee.Authenticate() once (first time only), then run this cell.
# ======================================================================
import ee
# ee.Authenticate()          # <-- uncomment and run ONCE the first time
ee.Initialize(project=EE_PROJECT)

sr4326 = arcpy.SpatialReference(4326)
proj = arcpy.management.Project(BOUNDARY, "memory/b4326", sr4326)[0]
e = arcpy.Describe(proj).extent
pad = 0.20
AOI = ee.Geometry.Rectangle([e.XMin-pad, e.YMin-pad, e.XMax+pad, e.YMax+pad])
print(f"  AOI lon/lat: {e.XMin-pad:.2f},{e.YMin-pad:.2f} .. {e.XMax+pad:.2f},{e.YMax+pad:.2f}")

EPOCHS = {
    2001: {"sensor": "L5",  "cols": ["LANDSAT/LT05/C02/T1_L2"]},
    2009: {"sensor": "L5",  "cols": ["LANDSAT/LT05/C02/T1_L2"]},
    2017: {"sensor": "L89", "cols": ["LANDSAT/LC08/C02/T1_L2"]},
    2025: {"sensor": "L89", "cols": ["LANDSAT/LC08/C02/T1_L2", "LANDSAT/LC09/C02/T1_L2"]},
}
def to_lst_ndvi(img, sensor):
    qa = img.select("QA_PIXEL")
    good = (qa.bitwiseAnd(1<<1).eq(0)
              .And(qa.bitwiseAnd(1<<3).eq(0))
              .And(qa.bitwiseAnd(1<<4).eq(0)))
    r, n, s = ("SR_B3","SR_B4","ST_B6") if sensor=="L5" else ("SR_B4","SR_B5","ST_B10")
    red = img.select(r).multiply(SR_SCALE).add(SR_OFFSET)
    nir = img.select(n).multiply(SR_SCALE).add(SR_OFFSET)
    lst = img.select(s).multiply(ST_SCALE).add(ST_OFFSET).subtract(273.15)
    ndvi = nir.subtract(red).divide(nir.add(red))
    return ee.Image.cat([lst.rename("LST"), ndvi.rename("NDVI")]).updateMask(good).clip(AOI)

for year, cfg in EPOCHS.items():
    start, end = ee.Date.fromYMD(year-1,11,15), ee.Date.fromYMD(year,2,28)
    merged = None
    for cid in cfg["cols"]:
        col = (ee.ImageCollection(cid).filterBounds(AOI).filterDate(start, end)
               .filter(ee.Filter.lt("CLOUD_COVER", CLOUD_MAX)))
        merged = col if merged is None else merged.merge(col)
    n = merged.size().getInfo()
    print(f"  {year} (sensor {cfg['sensor']}): {n} scenes")
    if n == 0:
        print(f"  WARNING: no scenes for {year}; widen window or raise CLOUD_MAX."); continue
    med = merged.map(lambda im: to_lst_ndvi(im, cfg["sensor"])).median()
    for band in ("LST", "NDVI"):
        ee.batch.Export.image.toDrive(
            image=med.select(band).toFloat(), description=f"{band}_{year}",
            folder=DRIVE_FOLDER, fileNamePrefix=f"{band}_{year}",
            region=AOI, scale=CELL_SIZE, crs=f"EPSG:{EPSG}", maxPixels=int(1e13)).start()
        print(f"    export started: {band}_{year}")
print("Cell 3 done: wait for tasks to finish, then download the 8 GeoTIFFs into DATA_DIR.")


# ==========================  CELL 4  ==================================
# STAGE 2 - ingest the EE composites, clip to study area, check, visualise.
# Run only AFTER the GeoTIFFs are downloaded into DATA_DIR.
# ======================================================================
arcpy.CheckOutExtension("Spatial")
from arcpy.sa import ExtractByMask
arcpy.env.cellSize = CELL_SIZE
study = out("study_area")
checkpoint("study area exists", arcpy.Exists(study))

for year, s in YEARS.items():
    print(f"\n  --- ingest {year} ---")
    checkpoint(f"{year} LST present",  arcpy.Exists(s["lst"]),  s["lst"])
    checkpoint(f"{year} NDVI present", arcpy.Exists(s["ndvi"]), s["ndvi"])
    checkpoint(f"{year} LST is UTM 31N",
               arcpy.Describe(s["lst"]).spatialReference.factoryCode == EPSG)

    lst = ExtractByMask(arcpy.Raster(s["lst"]), study); lst_o = out(f"LST_{year}"); lst.save(lst_o)
    mn, mx, mean, std, nod = describe_raster(lst_o, f"LST {year} (C)")
    checkpoint(f"{year} LST range ok", LST_MIN_C <= mn and mx <= LST_MAX_C, f"{mn:.1f}..{mx:.1f}")
    checkpoint(f"{year} LST not mostly empty", nod < 0.6, f"NoData {nod*100:.0f}%")
    quicklook(lst_o, os.path.join(FIG_DIR, f"02_LST_{year}.png"),
              f"Land Surface Temperature {year}", "inferno", "deg C")

    ndvi = ExtractByMask(arcpy.Raster(s["ndvi"]), study); ndvi_o = out(f"NDVI_{year}"); ndvi.save(ndvi_o)
    mn, mx, mean, std, nod = describe_raster(ndvi_o, f"NDVI {year}")
    checkpoint(f"{year} NDVI range ok", NDVI_MIN-0.001 <= mn and mx <= NDVI_MAX+0.001, f"{mn:.2f}..{mx:.2f}")
    quicklook(ndvi_o, os.path.join(FIG_DIR, f"02_NDVI_{year}.png"),
              f"NDVI {year}", "RdYlGn", "NDVI", -0.2, 0.8)

arcpy.CheckInExtension("Spatial")
print("\nCell 4 done: confirm the city reads warmer and vegetation cooler in every epoch.")
