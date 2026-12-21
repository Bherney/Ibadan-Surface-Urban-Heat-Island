"""Copy admin/settlement layers into one GeoPackage in EPSG:32631."""
import geopandas as gpd
SRC = r"data/raw/wards"   # folder holding the GRID3 ward shapefile Ibadan_Region_wards.shp (not redistributed)
lga = gpd.read_file(r"data/raw/lga/Ibadan_LGAs.shp").to_crs(32631)   # LGA boundaries (not redistributed)
wards = gpd.read_file(SRC + r"/Ibadan_Region_wards.shp").to_crs(32631)
sett = gpd.read_file(SRC + r"/Ibadan_Region_settlement.shp").to_crs(32631)
lga = lga[["NAME_2", "geometry"]].rename(columns={"NAME_2": "lga"})
lga["area_km2"] = lga.area / 1e6
print(lga[["lga", "area_km2"]].round(1).to_string(index=False))
core5 = lga[lga.lga.str.contains("Ibadan")]
print("5 inner LGAs:", list(core5.lga), "total km2 = %.1f" % core5.area_km2.sum())
wards = wards[["LGA", "Ward_Name", "Ward_code", "geometry"]]
lga.to_file("data/vector/ibadan.gpkg", layer="lga", driver="GPKG")
wards.to_file("data/vector/ibadan.gpkg", layer="wards", driver="GPKG")
sett.to_file("data/vector/ibadan.gpkg", layer="settlements", driver="GPKG")
core5.dissolve().to_file("data/vector/ibadan.gpkg", layer="core_5lga_old", driver="GPKG")
print("wards", len(wards), "settlements", len(sett))
