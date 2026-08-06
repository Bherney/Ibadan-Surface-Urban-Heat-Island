# Ibadan Urban Heat Island — real study in ArcGIS Pro with ArcPy

A staged, checkpointed workflow that measures the surface urban heat island of
metropolitan Ibadan from Landsat Collection 2 Level-2 data, and establishes the
effect both as an urban-minus-rural difference and as an urban-to-rural profile.

All results are computed from your own downloaded scenes. Nothing is assumed or
carried over from the earlier teaching manuscript.

## What you need
- ArcGIS Pro with the Spatial Analyst extension (confirmed on your side).
- A metropolitan Ibadan boundary polygon (shapefile). If you do not have one, you
  can assemble it from the Ibadan LGA boundaries (the five urban LGAs: Ibadan
  North, North-East, North-West, South-East, South-West) via a national boundary
  source, then merge them into one polygon.
- Landsat Collection 2 Level-2 scenes for the study years (Landsat 5 for
  2001 and 2009, Landsat 8/9 for 2017 and 2025; Landsat 7 is avoided due to
  post-2003 striping), downloaded from
  USGS EarthExplorer. Pick dry-season (about late November to February),
  low-cloud, low-haze scenes over the Ibadan WRS-2 path/row.

## Design (fixed with you)
- Time scope: dry-season, clear-sky scenes at four epochs, 2001, 2009, 2017 and 2025,
  compared like-with-like so change reflects the city, not the season. This
  spans about a quarter century and ends on the most recent complete year.
- CRS: WGS84 / UTM Zone 31N (EPSG 32631), 30 m grid.
- Urban core: the metro polygon. Rural: a 15 km buffer ring around it.
- UHI measured two ways: zonal (urban mean minus rural mean) and a transect
  profile from city centre out to rural land.

## Files
- `uhi_config.py`   — all paths, epochs, composite file names, and parameters. Edit this first.
- `uhi_qa.py`       — accuracy checkpoints and quick-look PNG helpers (shared).
- `00_ee_export.py` — Earth Engine data step (run in an ArcGIS Pro Notebook): dry-season
  median LST (Celsius) and NDVI per epoch, cloud-masked, exported to Drive in UTM 31N.
- `01_boundary.py`  — Stage 1: metro, study area, rural ring, transects. Visual: study geometry.
- `02_ingest.py`    — Stage 2: ingest the Earth Engine LST and NDVI composites, clip to the
  study area, check, and visualise. Visuals: LST and NDVI maps per epoch.

## Everything runs in ArcGIS Pro
Earth Engine runs through its Python API inside an ArcGIS Pro Notebook, and ArcPy
does all the analysis. One environment, one application. Set up once: clone Pro's
Python environment, install `earthengine-api`, then `ee.Authenticate()` in a Notebook.

## How to run
1. Edit `uhi_config.py`: set the folders and confirm the composite file names.
2. Run `01_boundary.py` in ArcGIS Pro. Open `figures/01_study_geometry.png` and
   confirm the metro sits inside the rural ring with the transects crossing it.
3. In an ArcGIS Pro Notebook, set `EE_PROJECT` in `00_ee_export.py`, then run it.
   It submits export tasks; when they finish, download the GeoTIFFs from
   `Drive/Ibadan_UHI_EE` into your `DATA_DIR` (named `LST_<year>.tif`, `NDVI_<year>.tif`).
4. Run `02_ingest.py`. Read the PASS/FAIL lines, then open the LST and NDVI PNGs.
   The city should read warmer; green areas cooler, in every epoch.

## The checkpoint idea
Every stage prints `[PASS]` or `[FAIL]` lines that test the numbers against sensible
bounds (for example, LST between 10 and 60 C, NDVI within -1 to 1, the rural ring a
real share of the study area). A `[FAIL]` stops the run, so a problem is caught
before it flows downstream. Each stage also writes a PNG so you can see the result,
not just trust the numbers.

## Coming next (after you confirm Stages 1 and 2 run clean)
- Stage 3: urban-rural SUHI (zonal difference) with significance.
- Stage 4: the transect profile — LST sampled along each transect, plotted against
  distance from the city centre. This is the clearest visual proof of the UHI.
- Stage 5: statistics — LST vs NDVI correlation, mean LST by land cover (zonal).
- Stage 6: Getis-Ord hot spots of LST.
- Stage 7: change across 2001, 2009, 2017 and 2025, tied to built-up expansion.
- Stage 8: final map and figure/table export in the manuscript layout.
