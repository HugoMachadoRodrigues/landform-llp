"""Fetch USGS 3DEP seamless DEM (10 m or 30 m) for an AOI from Microsoft Planetary Computer, reprojected to EPSG:5070."""
import sys
from pathlib import Path
import geopandas as gpd, numpy as np, rasterio
import planetary_computer as pc, pystac_client
from rasterio.merge import merge
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling

def fetch(aoi_gpkg, out_tif, gsd=10, res=10.0, buffer_m=500):
    aoi = gpd.read_file(aoi_gpkg).to_crs(5070)
    minx, miny, maxx, maxy = aoi.total_bounds
    minx, miny = np.floor((minx - buffer_m) / res) * res, np.floor((miny - buffer_m) / res) * res
    maxx, maxy = np.ceil((maxx + buffer_m) / res) * res, np.ceil((maxy + buffer_m) / res) * res
    bbox_ll = gpd.GeoSeries.from_xy([minx, maxx], [miny, maxy], crs=5070).to_crs(4326).total_bounds
    cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1", modifier=pc.sign_inplace)
    items = list(cat.search(collections=["3dep-seamless"], bbox=list(bbox_ll), query={"gsd": {"eq": gsd}}).items())
    print(f"{len(items)} 3DEP tiles (gsd={gsd})")
    W, H = int((maxx - minx) / res), int((maxy - miny) / res)
    transform = rasterio.transform.from_origin(minx, maxy, res, res)
    vrts = []
    for it in items:
        src = rasterio.open(it.assets["data"].href)
        vrts.append(WarpedVRT(src, crs="EPSG:5070", resampling=Resampling.bilinear))
    mosaic, _ = merge(vrts, bounds=(minx, miny, maxx, maxy), res=res, nodata=-9999, resampling=Resampling.bilinear)
    prof = dict(driver="GTiff", height=H, width=W, count=1, dtype="float32", crs="EPSG:5070",
                transform=transform, nodata=-9999, compress="deflate", tiled=True, blockxsize=512, blockysize=512)
    with rasterio.open(out_tif, "w", **prof) as dst:
        dst.write(mosaic[0, :H, :W].astype("float32"), 1)
    print(f"wrote {out_tif}: {W}x{H} @ {res} m")

if __name__ == "__main__":
    fetch(sys.argv[1], sys.argv[2], gsd=int(sys.argv[3]) if len(sys.argv) > 3 else 10)
