"""ArcGIS Pro (ArcPy) part: build file geodatabase, ward-level Gi* (contiguity, FDR), and a check that the
Python Gi* implementation reproduces ArcGIS 'Hot Spot Analysis' on a 270 m point grid (1 km fixed band)."""
import arcpy, os, sys, numpy as np
W = os.getcwd(); arcpy.env.overwriteOutput = True
gdb = os.path.join(W, "data", "ibadan_uhi.gdb")
if not arcpy.Exists(gdb): arcpy.management.CreateFileGDB(os.path.join(W, "data"), "ibadan_uhi.gdb")
gpkg = os.path.join(W, "data", "vector", "ibadan.gpkg")
for lyr in ["wards_stats", "lga", "settlements", "urban_extent", "rural_ring", "study_area", "core_5lga_old", "wards"]:
    arcpy.conversion.ExportFeatures(os.path.join(gpkg, f"main.{lyr}"), os.path.join(gdb, lyr))
arcpy.env.workspace = gdb
# Ward-level hot spots
for fld in ["lst_mean", "resid_mean"]:
    out = f"wards_gi_{fld}"
    arcpy.stats.HotSpots("wards_stats", fld, out, "CONTIGUITY_EDGES_CORNERS", "EUCLIDEAN_DISTANCE", "NONE",
                         None, None, None, "APPLY_FDR")
    vals = [r[0] for r in arcpy.da.SearchCursor(out, ["Gi_Bin"])]
    print(fld, {b: vals.count(b) for b in sorted(set(vals))})
# Validation of the Python Gi*: 270 m points

arcpy.conversion.ExportFeatures(os.path.join(gpkg, "main.pts270_check"), "pts270_check")
arcpy.stats.HotSpots("pts270_check", "lst", "pts270_gi_arcgis", "FIXED_DISTANCE_BAND", "EUCLIDEAN_DISTANCE", "NONE", "1000 Meters",
                     None, None, "APPLY_FDR")
zpy = {oid: z for oid, z in arcpy.da.SearchCursor("pts270_check", ["OID@", "z_py"])}
zp = np.array([(zpy[sid], z) for sid, z in arcpy.da.SearchCursor("pts270_gi_arcgis", ["SOURCE_ID", "GiZScore"])])
d = np.abs(zp[:, 0] - zp[:, 1])
print("Python vs ArcGIS Gi* z: n=%d  r=%.6f  max|diff|=%.4f  median|diff|=%.5f" % (len(zp), np.corrcoef(zp.T)[0, 1], d.max(), np.median(d)))
