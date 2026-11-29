"""Terrain covariates from a DEM + polygon (bag) raster aligned to it.

Outputs (in the AOI folder):
  covariates.tif  float32 stack, band names in descriptions
  bags.tif        int32 polygon index (0 = no data), aligned to the DEM
  bags.csv        polygon index -> mukey
"""
import sys
from pathlib import Path
import numpy as np, rasterio, geopandas as gpd, pandas as pd
from rasterio import features
from scipy import ndimage as ndi

def disk_mean(a, r_px):
    y, x = np.ogrid[-r_px:r_px + 1, -r_px:r_px + 1]
    k = (x * x + y * y <= r_px * r_px).astype("float32"); k /= k.sum()
    return ndi.convolve(a, k, mode="nearest") if r_px <= 15 else ndi.uniform_filter(a, size=2 * r_px + 1, mode="nearest")

def terrain(z, res):
    zf = ndi.gaussian_filter(z, 1.0)
    gy, gx = np.gradient(zf, res)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    zxx = np.gradient(gx, res, axis=1); zyy = np.gradient(gy, res, axis=0); zxy = np.gradient(gx, res, axis=0)
    p, q = gx, gy; denom = p * p + q * q + 1e-9
    prof = -(p * p * zxx + 2 * p * q * zxy + q * q * zyy) / (denom * np.sqrt(1 + denom))
    plan = -(q * q * zxx - 2 * p * q * zxy + p * p * zyy) / (denom ** 1.5)
    out = {"slope": slope, "curv_prof": np.clip(prof, -0.05, 0.05) * 100, "curv_plan": np.clip(plan, -0.05, 0.05) * 100}
    for r_m in (50, 250, 1000, 3000):
        r = max(1, int(r_m / res))
        m = disk_mean(z, r) if r <= 15 else ndi.uniform_filter(z, size=2 * r + 1, mode="nearest")
        out[f"tpi_{r_m}m"] = z - m
    for r_m in (250, 1000):
        r = int(r_m / res)
        out[f"relief_{r_m}m"] = ndi.maximum_filter(z, 2 * r + 1) - ndi.minimum_filter(z, 2 * r + 1)
    return out

def hydro(dem_path, z, res):
    if not hasattr(np, "in1d"): np.in1d = np.isin  # pysheds compat with numpy>=2
    from pysheds.grid import Grid
    g = Grid.from_raster(str(dem_path)); d = g.read_raster(str(dem_path))
    d = g.fill_depressions(g.fill_pits(d)); d = g.resolve_flats(d)
    fdir = g.flowdir(d); acc = g.accumulation(fdir)
    sl = np.radians(np.maximum(terrain_slope := np.degrees(np.arctan(np.hypot(*np.gradient(ndi.gaussian_filter(z, 1.0), res)))), 0.1))
    twi = np.log((np.asarray(acc) + 1) * res / np.tan(sl))
    streams = acc > (1e6 / (res * res))  # ~1 km2 contributing area (keep as pysheds Raster)
    hand = np.asarray(g.compute_hand(fdir, d, streams))
    depth = np.asarray(d) - z  # depression depth (filled - original)
    return {"twi": twi, "hand": np.clip(hand, 0, 200), "log_acc": np.log1p(np.asarray(acc)), "depr_depth": np.clip(depth, 0, 20)}

if __name__ == "__main__":
    aoi = Path(sys.argv[1]); dem = aoi / "dem10.tif"
    with rasterio.open(dem) as src:
        z = src.read(1).astype("float32"); prof = src.profile; res = src.res[0]
        nod = z == src.nodata
    z[nod] = np.nanmean(z[~nod])
    feats = {"elev_rel": z - ndi.uniform_filter(z, size=int(5000 / res) * 2 + 1, mode="nearest")}
    feats.update(terrain(z, res)); feats.update(hydro(dem, z, res))
    names = list(feats)
    prof.update(count=len(names), dtype="float32", nodata=None, BIGTIFF="IF_SAFER")
    with rasterio.open(aoi / "covariates.tif", "w", **prof) as dst:
        for i, n in enumerate(names, 1):
            a = feats[n].astype("float32"); a[nod] = np.nan
            dst.write(a, i); dst.set_band_description(i, n)
    gdf = gpd.read_file(aoi / "mupolygon.gpkg").to_crs(prof["crs"]).reset_index(drop=True)
    gdf["bag"] = np.arange(1, len(gdf) + 1, dtype="int32")
    bags = features.rasterize(zip(gdf.geometry, gdf.bag), out_shape=z.shape, transform=prof["transform"], fill=0, dtype="int32")
    bp = prof.copy(); bp.update(count=1, dtype="int32", nodata=0)
    with rasterio.open(aoi / "bags.tif", "w", **bp) as dst: dst.write(bags, 1)
    gdf[["bag", "mukey"]].to_csv(aoi / "bags.csv", index=False)
    print("bands:", names); print("bags with >=1 pixel:", len(np.unique(bags)) - 1, "of", len(gdf))
