# Data dictionary

Derived result tables from the Ibadan 2025 surface urban heat island analysis.
Values are computed from Landsat 8/9 Collection 2 Level 2 data for the 2025 dry season.

## suhi_2025.csv
Urban and rural mean land surface temperature and the resulting heat island intensity.

| Column | Description |
|--------|-------------|
| year | Study year (2025) |
| urban_LST_C | Mean LST of the urban core, degrees Celsius |
| rural_LST_C | Mean LST of the rural ring, degrees Celsius |
| SUHI_C | Surface urban heat island intensity (urban minus rural), degrees Celsius |

## hotspot_distribution_2025.csv
Count of 150 m grid points in each Getis-Ord Gi* significance class.

| Column | Description |
|--------|-------------|
| class | Gi* significance class (Hot/Cold at 90, 95, 99 percent, or Not significant) |
| points | Number of grid points in the class |
| share_pct | Percentage of all grid points in the class |

## hotspot_area_share_2025.csv
Share of the study area in each Getis-Ord Gi* significance class.

| Column | Description |
|--------|-------------|
| class | Gi* significance class |
| share_pct | Percentage of the study area in the class |
| area_km2 | Area in square kilometres (each grid point represents 0.0225 km2) |
