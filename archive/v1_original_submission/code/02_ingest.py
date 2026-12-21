"""
02_ingest.py
Stage 2: bring the Earth Engine LST and NDVI composites into the study.

Earth Engine already did the hard data work (dry-season median, cloud masking,
scaling to Celsius and NDVI). This stage simply:
  1. reads each LST and NDVI GeoTIFF you downloaded from Drive
  2. clips it to the study area from Stage 1
  3. runs accuracy checkpoints (value ranges, NoData share, CRS)
  4. writes quick-look PNGs for visual examination
  5. saves clean rasters into the geodatabase for the later stages

Requires the Spatial Analyst extension.
"""
import os
import arcpy
from arcpy.sa import ExtractByMask
import uhi_config as C
from uhi_qa import checkpoint, describe_raster, quicklook

arcpy.env.overwriteOutput = True
sr = arcpy.SpatialReference(C.EPSG)
arcpy.env.outputCoordinateSystem = sr
arcpy.env.cellSize = C.CELL_SIZE
arcpy.CheckOutExtension("Spatial")

out   = lambda n: os.path.join(C.GDB, n)
study = out("study_area")
checkpoint("study area from Stage 1 exists", arcpy.Exists(study), study)

for year, s in C.YEARS.items():
    print(f"\nSTAGE 2  ingest {year}")

    # confirm the downloaded composites are present
    checkpoint(f"{year} LST composite present",  arcpy.Exists(s["lst"]),  s["lst"])
    checkpoint(f"{year} NDVI composite present", arcpy.Exists(s["ndvi"]), s["ndvi"])

    # confirm Earth Engine exported in the expected CRS before we trust it
    lst_sr = arcpy.Describe(s["lst"]).spatialReference
    checkpoint(f"{year} LST is UTM 31N", lst_sr.factoryCode == C.EPSG,
               f"{lst_sr.name} (EPSG {lst_sr.factoryCode})")

    # --- LST: clip to study area, check, visualise ------------------------
    lst = ExtractByMask(arcpy.Raster(s["lst"]), study)
    lst_out = out(f"LST_{year}")
    lst.save(lst_out)
    mn, mx, mean, std, nod = describe_raster(lst_out, f"LST {year} (Celsius)")
    checkpoint(f"{year} LST within plausible range",
               C.LST_MIN_C <= mn and mx <= C.LST_MAX_C,
               f"min {mn:.1f}, max {mx:.1f} C")
    checkpoint(f"{year} LST not mostly empty", nod < 0.6, f"NoData {nod*100:.0f}%")
    quicklook(lst_out, os.path.join(C.FIG_DIR, f"02_LST_{year}.png"),
              f"Land Surface Temperature  {year}", cmap="inferno", units="deg C")

    # --- NDVI: clip to study area, check, visualise -----------------------
    ndvi = ExtractByMask(arcpy.Raster(s["ndvi"]), study)
    ndvi_out = out(f"NDVI_{year}")
    ndvi.save(ndvi_out)
    mn, mx, mean, std, nod = describe_raster(ndvi_out, f"NDVI {year}")
    checkpoint(f"{year} NDVI within [-1, 1]",
               C.NDVI_MIN - 0.001 <= mn and mx <= C.NDVI_MAX + 0.001,
               f"min {mn:.2f}, max {mx:.2f}")
    quicklook(ndvi_out, os.path.join(C.FIG_DIR, f"02_NDVI_{year}.png"),
              f"NDVI  {year}", cmap="RdYlGn", units="NDVI", vmin=-0.2, vmax=0.8)

arcpy.CheckInExtension("Spatial")
print("\nSTAGE 2 complete. Open the LST and NDVI PNGs in the figures folder and")
print("confirm the city reads warmer and vegetated areas cooler in every epoch.")
