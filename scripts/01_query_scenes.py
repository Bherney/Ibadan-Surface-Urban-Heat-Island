"""Query Landsat 8/9 Collection 2 Level-2 scenes over Ibadan, 2024/25 dry season (Planetary Computer)."""
import json, pystac_client, planetary_computer, pandas as pd
BBOX = [3.50, 7.05, 4.25, 7.75]          # analysis box (lon/lat), larger than the 2,130 km2 study area
DATES = "2024-12-01/2025-02-28"
cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1",
                                modifier=planetary_computer.sign_inplace)
items = cat.search(collections=["landsat-c2-l2"], bbox=BBOX, datetime=DATES,
                   query={"platform": {"in": ["landsat-8", "landsat-9"]}}).item_collection()
rows = [{"id": it.id, "platform": it.properties["platform"], "datetime": it.properties["datetime"],
         "path": it.properties.get("landsat:wrs_path"), "row": it.properties.get("landsat:wrs_row"),
         "cloud_cover": it.properties.get("eo:cloud_cover"),
         "cloud_land": it.properties.get("landsat:cloud_cover_land"),
         "sun_elev": it.properties.get("view:sun_elevation")} for it in items]
df = pd.DataFrame(rows).sort_values("datetime")
df.to_csv("data/scenes_all.csv", index=False)
items.save_object("data/items.json")
print(df.to_string(index=False))
