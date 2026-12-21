# Study Area Map, Layout Guide for ArcGIS Pro

A journal-standard study area figure has one main map and two locator insets. Build it in an ArcGIS Pro Layout.

## Layers you already have
- `metro_utm` (urban core), `rural_ring`, `study_area`, `transect_WE`, `transect_NS` in your geodatabase.
- Optionally the 2025 LST or a satellite/topographic basemap under them for context.

## Data you still need (free)
- Nigeria state boundaries and the Oyo State polygon. Sources: GADM (gadm.org, level 1), or Nigeria GRID3, or Humanitarian Data Exchange (data.humdata.org). Download the admin-1 (states) layer.
- Optionally admin-0 (Nigeria national outline) from the same source.

## Main map (largest panel)
1. Insert > New Layout, choose A4 portrait.
2. Add a Map Frame. Set the map to your core layers in this draw order (top to bottom):
   transects (WE, NS) > metro_utm (hollow fill, bold outline) > rural_ring (light green, 40% transparent) > study_area (hollow, thin outline) > basemap (Topographic or Imagery).
3. Symbolise: metro core with a bold dark outline and no or light fill so the basemap shows; rural ring a translucent green; transects as dashed gold and orange lines; label the metro "Metropolitan Ibadan (urban core)".
4. Set the frame's coordinate system to WGS 84 / UTM Zone 31N (EPSG:32631).
5. Add: scale bar (km), north arrow, and a graticule or grid showing UTM coordinates.
6. Add a legend listing urban core, rural ring, study area, and the two transects.

## Inset 1, Ibadan within Oyo State (small, top-right or bottom-left)
1. Insert a second Map Frame with a new map.
2. Add the Oyo State polygon (from the states layer, select Oyo) and, on top, your `study_area` or `metro_utm` as a small red box or dot marking Ibadan's position.
3. No basemap needed; a plain fill for Oyo with the study extent highlighted is cleaner.
4. Title it "Ibadan within Oyo State". Keep it small, roughly one sixth of the page.

## Inset 2, Oyo within Nigeria (small, adjacent to inset 1)
1. Insert a third Map Frame.
2. Add all Nigeria states (light grey) and highlight the Oyo polygon in a contrasting colour (e.g. red).
3. Optionally add the national outline as a bold border.
4. Title it "Oyo State within Nigeria".

## Finishing (journal standard)
- Give each of the three frames a thin neat-line border.
- One overall figure title is not needed inside the layout; the caption in the paper handles it.
- Use a consistent, legible font (e.g. Arial or Times New Roman) at 8 to 11 pt.
- Add a data-source note in small text: "Admin boundaries: GADM/GRID3. Basemap: Esri. Projection: WGS 84 / UTM Zone 31N."
- Export: Share > Export Layout > PNG or TIFF at 300 dpi.

## Caption to use in the manuscript
Figure 1. Study area. The main map shows metropolitan Ibadan (urban core), the surrounding 15 km rural ring, the rectangular study extent, and the west-to-east and north-to-south transects, projected to WGS 84 / UTM Zone 31N. Insets show the location of Ibadan within Oyo State and of Oyo State within Nigeria.
