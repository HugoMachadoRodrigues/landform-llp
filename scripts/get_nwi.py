"""Download National Wetlands Inventory polygons (USFWS map service) inside a pilot's extent, page by page.

usage: get_nwi.py AOI_DIR OUT_DIR [MAX_MB] [OFFSET_M]
Writes OUT_DIR/nwi.geojson (EPSG:5070) with WETLAND_TYPE and ATTRIBUTE. Stops if the download exceeds MAX_MB (default 300).
"""
import json, sys, time, urllib.parse, urllib.request
from pathlib import Path
import rasterio
from rasterio.warp import transform_bounds

URL = "https://fwspublicservices.wim.usgs.gov/wetlandsmapservice/rest/services/Wetlands/MapServer/0/query"
aoi, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
max_mb = float(sys.argv[3]) if len(sys.argv) > 3 else 300.0
OFFSET = float(sys.argv[4]) if len(sys.argv) > 4 else 0  # generalization tolerance in m (0 = full detail)
with rasterio.open(aoi / "bags.tif") as s:
    b = transform_bounds(s.crs, "EPSG:4326", *s.bounds)
base = {"geometry": ",".join(f"{v:.5f}" for v in b), "geometryType": "esriGeometryEnvelope", "inSR": 4326,
        "spatialRel": "esriSpatialRelIntersects"}
def get(params):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(URL + "?" + urllib.parse.urlencode({**base, **params}), timeout=120) as r:
                return r.read()
        except Exception as e:
            print("retry", attempt, e, flush=True); time.sleep(5 * (attempt + 1))
    raise RuntimeError("request failed")
ids = sorted(json.loads(get({"returnIdsOnly": "true", "f": "json"}))["objectIds"] or [])
print(aoi.name, len(ids), "polygons", flush=True)
feats, nbytes = [], 0
for i in range(0, len(ids), 400):
    raw = get({"objectIds": ",".join(map(str, ids[i:i + 400])), "outFields": "WETLAND_TYPE,ATTRIBUTE", "outSR": 5070,
               "returnGeometry": "true", "maxAllowableOffset": OFFSET, "geometryPrecision": 1, "f": "geojson"})
    nbytes += len(raw)
    if nbytes > max_mb * 1e6: raise SystemExit(f"stopped: download exceeded {max_mb} MB")
    feats += json.loads(raw)["features"]
    if (i // 400) % 20 == 0: print(f"  {len(feats)}/{len(ids)}  {nbytes / 1e6:.1f} MB", flush=True)
json.dump({"type": "FeatureCollection", "crs": {"type": "name", "properties": {"name": "EPSG:5070"}}, "features": feats},
          open(out / "nwi.geojson", "w"))
print(aoi.name, "done", len(feats), f"{nbytes / 1e6:.1f} MB", flush=True)
