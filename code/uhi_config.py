"""
uhi_config.py
Central configuration for the Ibadan Urban Heat Island study.
Edit the paths and scene entries here; every other script reads from this file.

Real study, real data. No values are hard-coded as results; everything is
computed from the Landsat Collection 2 Level-2 scenes you download.

Long-term design: four dry-season epochs spanning about a quarter century and
ending on the most recent complete year -> 2001, 2009, 2017, 2025.
Sensors:  2001 & 2009 -> Landsat 5 TM ;  2017 -> Landsat 8 ;  2025 -> Landsat 8/9.
Landsat 7 is deliberately avoided (post-2003 scan-line-corrector striping).
"""
import os

# ----------------------------------------------------------------------
# 1. FOLDERS  (edit these to match your machine)
# ----------------------------------------------------------------------
ROOT        = r"C:\GIS\Ibadan_UHI"
DATA_DIR    = os.path.join(ROOT, "landsat")
BOUNDARY    = os.path.join(ROOT, "boundary", "ibadan_metro.shp")
GDB         = os.path.join(ROOT, "Ibadan_UHI.gdb")
FIG_DIR     = os.path.join(ROOT, "figures")

# ----------------------------------------------------------------------
# 2. COORDINATE SYSTEM AND GRID
# ----------------------------------------------------------------------
EPSG        = 32631      # WGS84 / UTM Zone 31N
CELL_SIZE   = 30
RURAL_BUFFER_KM = 15

# ----------------------------------------------------------------------
# 3. EARTH ENGINE COMPOSITES  (one LST + one NDVI GeoTIFF per epoch)
#    These are produced by 00_ee_export.py (dry-season median, cloud-masked,
#    LST in Celsius, NDVI), exported to Drive, then downloaded into DATA_DIR.
#    Just confirm the file names match what you downloaded.
# ----------------------------------------------------------------------
YEARS = {}
for _y in (2001, 2009, 2017, 2025):
    YEARS[_y] = {
        "lst":  os.path.join(DATA_DIR, f"LST_{_y}.tif"),
        "ndvi": os.path.join(DATA_DIR, f"NDVI_{_y}.tif"),
    }

# ----------------------------------------------------------------------
# 4. LANDSAT C2 L2 SCALE FACTORS  (same for all sensors; USGS constants)
# ----------------------------------------------------------------------
ST_SCALE,  ST_OFFSET  = 0.00341802, 149.0      # surface temperature -> Kelvin
SR_SCALE,  SR_OFFSET  = 0.0000275, -0.2         # surface reflectance -> reflectance

# Plausible ranges used by the accuracy checkpoints (sanity bounds, not results)
LST_MIN_C, LST_MAX_C = 10.0, 60.0
NDVI_MIN,  NDVI_MAX  = -1.0, 1.0
