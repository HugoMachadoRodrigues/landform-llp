"""Covariates + polygon bags for one gNATSGO tile at 30 m (EPSG:5070).

usage: conus_tile.py TILE_ID DEM_VRT OUT_ROOT
Writes OUT_ROOT/TILE_ID/{cov.npy (float16, 14xHxW, NaN = no DEM), bags.npy (int32, 0 = no map unit),
bags.csv (bag, mukey, n), meta.json (transform, crs, band names)}.
Hydrology and focal statistics are computed on a 6 km buffered window, then cropped.
"""
import sys, json, time, tempfile
from pathlib import Path
import numpy as np, pandas as pd, rasterio
import planetary_computer as pc, pystac_client
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from scipy import ndimage as ndi
from skimage.measure import label
sys.path.insert(0, str(Path(__file__).parent))
from features import terrain, hydro

RES, BUF = 30.0, 200  # 30 m, 200 px = 6 km buffer
tid, dem_vrt, root = sys.argv[1], sys.argv[2], Path(sys.argv[3])
out = root / tid; out.mkdir(parents=True, exist_ok=True)
if (out / "meta.json").exists(): print("exists", tid); sys.exit(0)
t0 = time.time()
cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1", modifier=pc.sign_inplace)
item = cat.get_collection("gnatsgo-rasters").get_item(tid)
with rasterio.open(item.assets["mukey"].href) as s:
    b = s.bounds; src_crs = s.crs
x0, y1 = np.floor(b.left / RES) * RES, np.ceil(b.top / RES) * RES
x1, y0 = np.ceil(b.right / RES) * RES, np.floor(b.bottom / RES) * RES
W, H = int(round((x1 - x0) / RES)), int(round((y1 - y0) / RES))
tr = from_origin(x0, y1, RES, RES)
trb = from_origin(x0 - BUF * RES, y1 + BUF * RES, RES, RES); Wb, Hb = W + 2 * BUF, H + 2 * BUF

# --- map units (mode resampling 10 m -> 30 m) ---
with rasterio.open(item.assets["mukey"].href) as s, WarpedVRT(s, crs="EPSG:5070", transform=tr, width=W, height=H,
                                                            resampling=Resampling.mode, nodata=s.nodata) as v:
    mk = v.read(1).astype("int64"); mk[(mk == s.nodata) | (mk < 0)] = 0
# --- DEM on buffered grid ---
with rasterio.open(dem_vrt) as s, WarpedVRT(s, crs="EPSG:5070", transform=trb, width=Wb, height=Hb,
                                            resampling=Resampling.bilinear, nodata=-9999, src_nodata=s.nodata) as v:
    z = v.read(1).astype("float32")
nod = (z <= -9990) | ~np.isfinite(z)
if nod.all():
    print("no DEM", tid); json.dump({"empty": True}, open(out / "meta.json", "w")); sys.exit(0)
z[nod] = 0.0  # ocean / outside 3DEP -> sea level
with tempfile.TemporaryDirectory() as td:
    p = Path(td) / "dem.tif"
    with rasterio.open(p, "w", driver="GTiff", width=Wb, height=Hb, count=1, dtype="float32", crs="EPSG:5070",
                       transform=trb, nodata=-9999) as d: d.write(z, 1)
    feats = {"elev_rel": z - ndi.uniform_filter(z, size=int(5000 / RES) * 2 + 1, mode="nearest")}
    feats.update(terrain(z, RES)); feats.update(hydro(p, z, RES))
names = list(feats)
crop = (slice(BUF, BUF + H), slice(BUF, BUF + W)); nodc = nod[crop]
cov = np.empty((len(names), H, W), "float16")
for i, n in enumerate(names):
    a = feats[n][crop].astype("float32"); a[nodc] = np.nan; cov[i] = a
del feats
mk[nodc] = 0
bags = label(mk, background=0, connectivity=1).astype("int32")
n = np.bincount(bags.ravel()); idx = np.nonzero(n)[0]; idx = idx[idx > 0]
first = np.zeros(len(n), "int64"); first[bags.ravel()] = mk.ravel()  # any pixel's mukey (constant within a bag)
rr, cc = np.nonzero(bags); bb = bags[rr, cc]                 # bag centroids (EPSG:5070 m) for spatial block splits
cx = x0 + (np.bincount(bb, cc, len(n)) / np.maximum(n, 1) + 0.5) * RES
cy = y1 - (np.bincount(bb, rr, len(n)) / np.maximum(n, 1) + 0.5) * RES
pd.DataFrame({"bag": idx, "mukey": first[idx], "n": n[idx], "cx": cx[idx].round(1), "cy": cy[idx].round(1)}).to_csv(out / "bags.csv", index=False)
np.save(out / "cov.npy", cov); np.save(out / "bags.npy", bags)
json.dump({"tile": tid, "transform": list(tr)[:6], "crs": "EPSG:5070", "width": W, "height": H, "bands": names,
           "dem_valid": float(1 - nodc.mean()), "mu_valid": float((mk > 0).mean()), "sec": time.time() - t0},
          open(out / "meta.json", "w"), indent=1)
print(f"{tid} {W}x{H} bags={len(idx)} dem_valid={1-nodc.mean():.2f} mu_valid={(mk>0).mean():.2f} {time.time()-t0:.0f}s")
