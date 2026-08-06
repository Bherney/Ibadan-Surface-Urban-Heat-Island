"""
00_ee_export.py
Earth Engine data step, run inside an ArcGIS Pro Notebook.

It builds a cloud-masked DRY-SEASON MEDIAN for each epoch, computes land surface
temperature in Celsius and NDVI, harmonises Landsat 5 and Landsat 8/9, and
EXPORTS one LST and one NDVI GeoTIFF per epoch to your Google Drive, already in
WGS84 / UTM Zone 31N at 30 m. You then download them into DATA_DIR and continue
with the ArcPy stages.

SETUP (once):
  1. Clone ArcGIS Pro's default Python environment (Pro > Settings > Package Manager),
     activate the clone, then install the API:  conda install -c conda-forge earthengine-api
  2. In an ArcGIS Pro Notebook run:  import ee; ee.Authenticate()
     and sign in with your Earth Engine enabled Google account.
  3. Set EE_PROJECT below to your Cloud project id.

The area of interest is taken from YOUR metro boundary using arcpy, so this step
still starts from ArcGIS Pro. Earth Engine only does the data preparation.
"""
import arcpy
import ee
import uhi_config as C

EE_PROJECT = "ee-waheebtemitope"
DRIVE_FOLDER = "Ibadan_UHI_EE"      # export destination folder in your Drive
CLOUD_MAX = 20                      # scene-level cloud cover ceiling (%)

ee.Initialize(project=EE_PROJECT)

# ----------------------------------------------------------------------
# Area of interest, derived from your boundary with arcpy (keeps Pro in the loop)
# ----------------------------------------------------------------------
sr4326 = arcpy.SpatialReference(4326)
proj = arcpy.management.Project(C.BOUNDARY, "memory/b4326", sr4326)[0]
ext = arcpy.Describe(proj).extent
pad = 0.20  # degrees of padding so the rural ring is fully covered
AOI = ee.Geometry.Rectangle([ext.XMin - pad, ext.YMin - pad,
                             ext.XMax + pad, ext.YMax + pad])
print(f"AOI (lon/lat): {ext.XMin-pad:.3f}, {ext.YMin-pad:.3f} .. "
      f"{ext.XMax+pad:.3f}, {ext.YMax+pad:.3f}")

# ----------------------------------------------------------------------
# Epoch -> collections and sensor
# ----------------------------------------------------------------------
EPOCHS = {
    2001: {"sensor": "L5",  "cols": ["LANDSAT/LT05/C02/T1_L2"]},
    2009: {"sensor": "L5",  "cols": ["LANDSAT/LT05/C02/T1_L2"]},
    2017: {"sensor": "L89", "cols": ["LANDSAT/LC08/C02/T1_L2"]},
    2025: {"sensor": "L89", "cols": ["LANDSAT/LC08/C02/T1_L2",
                                     "LANDSAT/LC09/C02/T1_L2"]},
}

def dry_season(year):
    """Dry-season window centred on the epoch: mid-Nov (year-1) to end-Feb (year)."""
    return ee.Date.fromYMD(year - 1, 11, 15), ee.Date.fromYMD(year, 2, 28)

def to_lst_ndvi(img, sensor):
    """Cloud-mask, scale, and return a 2-band image: LST (Celsius) and NDVI."""
    qa = img.select("QA_PIXEL")
    good = (qa.bitwiseAnd(1 << 1).eq(0)      # dilated cloud
              .And(qa.bitwiseAnd(1 << 3).eq(0))   # cloud
              .And(qa.bitwiseAnd(1 << 4).eq(0)))  # cloud shadow
    if sensor == "L5":
        red_b, nir_b, st_b = "SR_B3", "SR_B4", "ST_B6"
    else:
        red_b, nir_b, st_b = "SR_B4", "SR_B5", "ST_B10"
    red = img.select(red_b).multiply(C.SR_SCALE).add(C.SR_OFFSET)
    nir = img.select(nir_b).multiply(C.SR_SCALE).add(C.SR_OFFSET)
    lst = img.select(st_b).multiply(C.ST_SCALE).add(C.ST_OFFSET).subtract(273.15)
    ndvi = nir.subtract(red).divide(nir.add(red))
    return (ee.Image.cat([lst.rename("LST"), ndvi.rename("NDVI")])
            .updateMask(good).clip(AOI))

def epoch_median(year, cfg):
    start, end = dry_season(year)
    merged = None
    for cid in cfg["cols"]:
        col = (ee.ImageCollection(cid)
               .filterBounds(AOI).filterDate(start, end)
               .filter(ee.Filter.lt("CLOUD_COVER", CLOUD_MAX)))
        merged = col if merged is None else merged.merge(col)
    n = merged.size().getInfo()
    print(f"  {year}: {n} scenes in dry-season window")
    proc = merged.map(lambda im: to_lst_ndvi(im, cfg["sensor"]))
    return proc.median(), n

def export(img, band, year):
    task = ee.batch.Export.image.toDrive(
        image=img.select(band).toFloat(),
        description=f"{band}_{year}",
        folder=DRIVE_FOLDER,
        fileNamePrefix=f"{band}_{year}",
        region=AOI, scale=C.CELL_SIZE, crs=f"EPSG:{C.EPSG}",
        maxPixels=int(1e13))
    task.start()
    print(f"  export started: {band}_{year}  (check the Tasks tab / Drive)")

for year, cfg in EPOCHS.items():
    print(f"\nEPOCH {year}  (sensor {cfg['sensor']})")
    median, n = epoch_median(year, cfg)
    if n == 0:
        print(f"  WARNING: no scenes found for {year}. Widen the window or raise CLOUD_MAX.")
        continue
    export(median, "LST", year)
    export(median, "NDVI", year)

print("\nAll export tasks submitted. When they finish, download the GeoTIFFs from")
print(f"Drive/{DRIVE_FOLDER} into your DATA_DIR, then run 02_ingest.py in ArcGIS Pro.")
