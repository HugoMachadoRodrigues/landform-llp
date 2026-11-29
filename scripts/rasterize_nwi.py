"""Rasterize NWI polygons onto a pilot's 10 m grid.

usage: rasterize_nwi.py AOI_DIR NWI_GEOJSON OUT_TIF
Codes: 0 none, 1 palustrine wetland (Freshwater Emergent, Freshwater Forested/Shrub), 2 Freshwater Pond,
       3 Lake, 4 Riverine, 5 Estuarine and Marine, 6 Other.
"""
import sys
import geopandas as gpd, numpy as np, rasterio
from rasterio import features
CODE = {"Freshwater Emergent Wetland": 1, "Freshwater Forested/Shrub Wetland": 1, "Freshwater Pond": 2, "Lake": 3,
        "Riverine": 4, "Estuarine and Marine Wetland": 5, "Estuarine and Marine Deepwater": 5, "Other": 6}
aoi, src, dst = sys.argv[1], sys.argv[2], sys.argv[3]
g = gpd.read_file(src)
print(g.WETLAND_TYPE.value_counts().to_dict())
with rasterio.open(f"{aoi}/bags.tif") as s: prof = s.profile; shape, tr, crs = (s.height, s.width), s.transform, s.crs
g = g.set_crs(5070, allow_override=True).to_crs(crs)
g["code"] = g.WETLAND_TYPE.map(CODE).fillna(6).astype(int)
r = np.zeros(shape, "uint8")
for c in sorted(g.code.unique(), reverse=True):   # lower codes (palustrine) drawn last, on top
    sub = g[g.code == c]
    features.rasterize(((geom, c) for geom in sub.geometry if geom is not None), out=r, transform=tr, merge_alg=rasterio.enums.MergeAlg.replace)
prof.update(dtype="uint8", count=1, nodata=0, compress="deflate")
with rasterio.open(dst, "w", **prof) as d: d.write(r, 1)
print("cover %:", {c: round(100 * (r == c).mean(), 2) for c in range(1, 7)})
