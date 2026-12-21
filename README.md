# Surface Urban Heat Island of Ibadan, Nigeria (revised analysis, 2024/25 dry season)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25481516.svg)](https://doi.org/10.5281/zenodo.25481516)

Code, derived data and figures for the revised manuscript **"Characterising the Surface Urban Heat Island and Thermal Hot Spots of Ibadan in Nigeria and Their Relationships With Vegetation and Land Cover"** (Odeleye, Waheeb and Adeyefa; Discover Geoscience, under revision).

The analysis was repeated in full in response to peer review. The files from the original submission (Google Earth Engine and ArcGIS Pro workflow) are kept in `archive/v1_original_submission/`.

## Key findings (revised analysis)

- Dry-season composite: 9 Landsat 8/9 Collection 2 Level 2 scenes, 1 December 2024 to 28 February 2025, overpass about 11:03 local time; 98.5% of pixels have two or more clear observations.
- Mean land surface temperature (LST) over the 2,771 km² study area was 35.8 °C (5th to 95th percentile 30.5 to 42.7 °C).
- SUHI intensity was **4.70 °C** (95% block-bootstrap CI 4.47 to 4.94 °C): urban extent (Impact Observatory 2023 built-up, 820 km²) 39.67 °C, equal-area elevation-matched rural reference 34.97 °C. Across 13 alternative urban–rural definitions it ranged from 4.14 to 5.56 °C.
- LST and NDVI were strongly negatively correlated at 90 m (r = −0.87, 95% CI −0.90 to −0.82), but within land-cover classes r was −0.56 to −0.84, and in a spatial error model with NDBI the NDVI coefficient fell from −18.4 to −2.6 °C per unit.
- Mean LST by land cover: built area 39.9 °C, crops 38.2 °C, rangeland 36.9 °C, trees 32.9 °C, water 30.2 °C.
- Getis–Ord Gi* (90 m cells, 3 × 3 neighbourhood, FDR-corrected): 25.1% of the study area is a hot spot (18.1% at 99% confidence), 29.2% a cold spot.
- After adjusting LST for NDVI, NDBI, built-up fraction and elevation, six inner-city wards (containing Yeosa, Bere, Oja Igbo, Oranyan and Yemetu) remain hot spots at 99% confidence.

## Repository structure

```
scripts/    Python processing chain, run in numbered order from the repository root
qgis/       QGIS 4.2 map layout scripts (Figure 1 and all thematic maps) and the Nigeria inset layers
data/       Derived rasters (30 m composite and 90 m analysis grids, Gi* results) and vector layers (ibadan.gpkg)
out/        Result tables (CSV) and summary statistics (JSON) used in the manuscript
figures/    Figure 1, thematic maps (figures/maps) and charts (figures/charts) as 300 dpi PNG
archive/    Files from the original submission
```

## Workflow

| Script | Step |
|---|---|
| `01_query_scenes.py` | Query Landsat 8/9 C2 L2 scenes (WRS-2 path 191) from the Microsoft Planetary Computer STAC |
| `02_composite.py` | QA_PIXEL, QA_RADSAT and ST_QA (> 3 K) masking; scaling; median composites of LST, NDVI, NDBI and emissivity |
| `03_reference_layers.py` | Impact Observatory 2023 land cover, ESA WorldCover 2021, Copernicus DEM GLO-30 |
| `04_vectors.py` | Ward, LGA and settlement layers into `data/vector/ibadan.gpkg` |
| `05_suhi.py` | Urban extent, equal-area rural ring with ±50 m elevation filter, SUHI with block bootstrap, 13 sensitivity definitions |
| `06_quality.py` | Clear observations per pixel, per-date coverage, retrieval uncertainty |
| `07_prepare_90m.py` | 3 × 3 aggregation to the 90 m analysis grid; land-cover fractions |
| `08_landcover_ndvi.py` | LST–NDVI correlation and regression with block-bootstrap CIs; LST by land-cover class |
| `09_spatial_regression.py` | Multiple regression and spatial error models (270 m) |
| `10a_residual.py`, `10_hotspots.py` | Residual (surface-adjusted) LST; Gi* with FDR, incremental spatial autocorrelation and sensitivity runs (`python scripts/10_hotspots.py` and `... resid`) |
| `11_ward_stats.py`, `12_arcgis_hotspots.py`, `13_wards_names_transects.py` | Ward statistics; ArcGIS Pro cross-check and ward-level Gi* (needs arcpy); transects |
| `14_map_layers.py`, `14b_map_rasters.py` | Layers for the QGIS maps |
| `18_charts_single.py` | Charts |
| `qgis/fig1_ibadan.py`, `qgis/maps_ibadan.py` | Map layouts; run in the QGIS Python console after setting `FIG1_SCRIPT` / `MAPS_SCRIPT` to the script path |

Install the Python dependencies with `pip install -r requirements.txt` (Python 3.12). Ward and LGA boundary shapefiles (GRID3 Nigeria) are not redistributed; the derived layers are in `data/vector/ibadan.gpkg`. Raw Landsat scenes are not included; `data/items.json` lists the STAC items used, and the scenes are openly available from the USGS and the Microsoft Planetary Computer. All rasters are in WGS 84 / UTM zone 31N (EPSG:32631); LST is in °C.

## Author

Temitope Benedict Waheeb, GIS and GeoAI Consultant
2026 Esri Young Scholars Award winner (Nigeria)
Email: waheebtemitope@gmail.com
## License

Code is released under the MIT License (see `LICENSE`).

## Citation

Please cite the archived release of this repository and the article:

Odeleye, O., Waheeb, T. B., and Adeyefa, A. (2026). Characterising the Surface Urban Heat Island and Thermal Hot Spots of Ibadan in Nigeria and Their Relationships With Vegetation and Land Cover: code, derived data and figures (revised analysis) (v2.0.0). Zenodo. https://doi.org/10.5281/zenodo.25481516


Odeleye, O., Waheeb, T., and Adeyefa, A. Characterising the Surface Urban Heat Island and Thermal Hot Spots of Ibadan in Nigeria and Their Relationships With Vegetation and Land Cover. Discover Geoscience (under revision).
