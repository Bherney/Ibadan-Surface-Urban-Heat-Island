"""
01_boundary.py
Stage 1: build the study geometry.

Produces, all in WGS84 / UTM Zone 31N:
  - metro_utm      : your metropolitan Ibadan polygon, projected
  - study_area     : metro buffered outward by RURAL_BUFFER_KM (urban + rural)
  - rural_ring     : study_area with the metro erased (the rural surroundings)
  - transect_WE    : a west-to-east line across the city for the UHI profile
  - transect_NS    : a north-to-south line across the city for the UHI profile

Accuracy checkpoints confirm the projection, the areas, and that the rural
ring is a sensible size. A quick-look PNG lets you see the layout.

Run inside ArcGIS Pro (Python window) or as a standalone script with the
ArcGIS Pro Python environment active.
"""
import os
import arcpy
import uhi_config as C
from uhi_qa import checkpoint, quicklook_vectors

arcpy.env.overwriteOutput = True
sr = arcpy.SpatialReference(C.EPSG)
arcpy.env.outputCoordinateSystem = sr

# make sure the geodatabase and figure folder exist
if not arcpy.Exists(C.GDB):
    arcpy.management.CreateFileGDB(os.path.dirname(C.GDB), os.path.basename(C.GDB))
os.makedirs(C.FIG_DIR, exist_ok=True)

out = lambda n: os.path.join(C.GDB, n)

print("STAGE 1  study geometry")

# --- 1. project the metro boundary to UTM 31N ------------------------------
metro_utm = out("metro_utm")
arcpy.management.Project(C.BOUNDARY, metro_utm, sr)
d = arcpy.Describe(metro_utm)
checkpoint("metro projected to UTM 31N",
           d.spatialReference.factoryCode == C.EPSG,
           d.spatialReference.name)

# --- 2. build the study area (metro + rural buffer) ------------------------
study_area = out("study_area")
arcpy.analysis.PairwiseBuffer(metro_utm, study_area, f"{C.RURAL_BUFFER_KM} Kilometers",
                              dissolve_option="ALL")

# --- 3. rural ring = study area minus metro --------------------------------
rural_ring = out("rural_ring")
arcpy.analysis.PairwiseErase(study_area, metro_utm, rural_ring)

# --- areas (km2) for the checkpoints ---------------------------------------
def area_km2(fc):
    tot = 0.0
    with arcpy.da.SearchCursor(fc, ["SHAPE@AREA"]) as cur:
        for (a,) in cur:
            tot += a
    return tot / 1_000_000.0

metro_km2 = area_km2(metro_utm)
study_km2 = area_km2(study_area)
rural_km2 = area_km2(rural_ring)
print(f"    metro area : {metro_km2:,.0f} km2")
print(f"    study area : {study_km2:,.0f} km2")
print(f"    rural ring : {rural_km2:,.0f} km2")

checkpoint("study area larger than metro", study_km2 > metro_km2,
           f"{study_km2:,.0f} > {metro_km2:,.0f}")
checkpoint("rural ring is a meaningful share of the study area",
           rural_km2 > 0.3 * study_km2,
           f"rural is {100*rural_km2/study_km2:.0f}% of study area")

# --- 4. transect lines across the city for the UHI profile -----------------
# built from the metro centroid, extended to the study-area edge on each side.
cen = None
with arcpy.da.SearchCursor(metro_utm, ["SHAPE@TRUECENTROID"]) as cur:
    for (c,) in cur:
        cen = c
        break
cx, cy = cen
ext = arcpy.Describe(study_area).extent
half = C.RURAL_BUFFER_KM * 1000 + 2000  # reach a little past the study edge

def make_line(name, p1, p2):
    fc = out(name)
    arcpy.management.CreateFeatureclass(C.GDB, name, "POLYLINE", spatial_reference=sr)
    with arcpy.da.InsertCursor(fc, ["SHAPE@"]) as ic:
        arr = arcpy.Array([arcpy.Point(*p1), arcpy.Point(*p2)])
        ic.insertRow([arcpy.Polyline(arr, sr)])
    return fc

transect_we = make_line("transect_WE", (ext.XMin, cy), (ext.XMax, cy))
transect_ns = make_line("transect_NS", (cx, ext.YMin), (cx, ext.YMax))
checkpoint("two transect lines created",
           int(arcpy.management.GetCount(transect_we)[0]) == 1 and
           int(arcpy.management.GetCount(transect_ns)[0]) == 1,
           "west-east and north-south")

# --- 5. visual check -------------------------------------------------------
quicklook_vectors(
    [(study_area, "#888888", None, "study area"),
     (rural_ring, "#2E8B3D", "#cfe3d0", "rural ring"),
     (metro_utm,  "#15315c", "#cfe0f5", "metro (urban)"),
     (transect_we, "#d9a441", None, "transect W-E"),
     (transect_ns, "#E8821A", None, "transect N-S")],
    os.path.join(C.FIG_DIR, "01_study_geometry.png"),
    "Ibadan UHI  |  study geometry (UTM 31N)")

print("STAGE 1 complete. Open figures/01_study_geometry.png and confirm the")
print("metro sits inside the rural ring and the transects cross the city.")
