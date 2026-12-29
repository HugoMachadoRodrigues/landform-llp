"""Drainage covariates in the 6 km buffer around each CONUS tile (needed to blend predictions across tile borders).

usage: conus_hydro_buffer.py TILES_ROOT DEM_VRT TILE_ID [TILE_ID ...]
conus_tile.py computes the drainage covariates (twi, hand, log_acc, depr_depth) on a 6 km buffered window and keeps the tile
only. This script repeats that computation on the same window and writes the discarded buffer to TILE/hydro_buf.npz
(north, south: 4 x 200 x W+400; west, east: 4 x H x 200; float16). The part inside the tile must equal cov.npy; the largest
share of pixels that differ is written to the file and printed.
"""
import sys, json, time, tempfile
from pathlib import Path
import numpy as np, rasterio
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from rasterio.transform import from_origin
sys.path.insert(0, str(Path(__file__).parent))
from features import hydro

RES, BUF = 30.0, 200; HYD = ["twi", "hand", "log_acc", "depr_depth"]
root, dem_vrt = Path(sys.argv[1]), sys.argv[2]
for tid in sys.argv[3:]:
    d = root / tid; o = d / "hydro_buf.npz"; m = json.load(open(d / "meta.json")); t0 = time.time()
    if m.get("empty") or o.exists(): continue
    W, H, x0, y1 = m["width"], m["height"], m["transform"][2], m["transform"][5]; Wb, Hb = W + 2 * BUF, H + 2 * BUF
    trb = from_origin(x0 - BUF * RES, y1 + BUF * RES, RES, RES)
    with rasterio.open(dem_vrt) as s, WarpedVRT(s, crs="EPSG:5070", transform=trb, width=Wb, height=Hb,
                                                resampling=Resampling.bilinear, nodata=-9999, src_nodata=s.nodata) as v:
        z = v.read(1).astype("float32")
    z[(z <= -9990) | ~np.isfinite(z)] = 0.0
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "dem.tif"
        with rasterio.open(p, "w", driver="GTiff", width=Wb, height=Hb, count=1, dtype="float32", crs="EPSG:5070", transform=trb, nodata=-9999) as ds: ds.write(z, 1)
        f = hydro(p, z, RES)
    F = np.stack([f[n].astype("float32") for n in HYD]).astype("float16"); del f
    cov = np.load(d / "cov.npy", mmap_mode="r"); diff = 0.0
    for k, n in enumerate(HYD):
        a = np.asarray(cov[m["bands"].index(n)]); b = F[k, BUF:BUF + H, BUF:BUF + W]; ok = np.isfinite(a)
        diff = max(diff, float((~np.isclose(a, b, rtol=2e-3, atol=2e-3, equal_nan=True))[ok].mean()))
    tmp = d / "hydro_buf.part.npz"
    np.savez(tmp, north=F[:, :BUF], south=F[:, -BUF:], west=F[:, BUF:BUF + H, :BUF], east=F[:, BUF:BUF + H, -BUF:], diff=diff); tmp.replace(o)
    print(f"{tid} diff={diff:.2e} {time.time()-t0:.0f}s", flush=True)
