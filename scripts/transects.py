"""Elevation and mapped landform groups along a parallel and a meridian.

usage: transects.py CLASS_30M_TIF DEM_VRT OUT_NPZ
Elevation: 3DEP sampled every 1 arc-second along the line, summarized (min, mean, max) in 4 km steps.
Groups: composition of the 30 m map (240 m overview, mode) in a swath 25 km either side of the line, per 4 km step.
"""
import sys
import numpy as np, rasterio
from rasterio.warp import transform
from rasterio.enums import Resampling

src, dem, out = sys.argv[1:4]; STEP, HALF = 4000, 25000; res = {}
with rasterio.open(src) as s:
    f = max(o for o in s.overviews(1) if o <= 8); print("overview", f)
    A = s.read(1, out_shape=(s.height // f, s.width // f), resampling=Resampling.mode)
    L, B, R, T = s.bounds; rx, ry = (R - L) / A.shape[1], (T - B) / A.shape[0]
for name, kind, v, a, b in [("p40", "lat", 40.0, -124.6, -73.9), ("m90", "lon", -90.0, 48.2, 29.0)]:
    n = int(abs(b - a) * 3600); t = a + (np.arange(n) + .5) / n * (b - a)
    with rasterio.open(dem) as d:
        if kind == "lat":
            r, c0 = d.index(a, v); _, c1 = d.index(b, v); z = d.read(1, window=((r, r + 1), (c0, c1)), boundless=True, fill_value=np.nan)[0]
            lon, lat = a + (np.arange(len(z)) + .5) / len(z) * (b - a), np.full(len(z), v)
        else:
            r0, c = d.index(v, a); r1, _ = d.index(v, b); z = d.read(1, window=((r0, r1), (c, c + 1)), boundless=True, fill_value=np.nan)[:, 0]
            lat, lon = a + (np.arange(len(z)) + .5) / len(z) * (b - a), np.full(len(z), v)
    z = np.where(z < -500, np.nan, z); x, y = map(np.array, transform("EPSG:4269", "EPSG:5070", lon, lat))
    dist = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))]); k = (dist // STEP).astype(int); m = k.max() + 1
    Z = np.full((m, 3), np.nan); C = np.zeros((m, 17)); ll = np.full((m, 2), np.nan)
    for i in range(m):
        w = k == i; zz = z[w]; ll[i] = lon[w].mean(), lat[w].mean()
        if np.isfinite(zz).any(): Z[i] = np.nanmin(zz), np.nanmean(zz), np.nanmax(zz)
        xm, ym = x[w].mean(), y[w].mean(); dx, dy = x[w][-1] - x[w][0], y[w][-1] - y[w][0]; h = np.hypot(dx, dy); dx, dy = dx / h, dy / h
        u, q = np.meshgrid(np.arange(-STEP / 2, STEP / 2, 240), np.arange(-HALF, HALF, 240))
        cc = ((xm + u * dx - q * dy - L) / rx).astype(int); rr = ((T - (ym + u * dy + q * dx)) / ry).astype(int)
        ok = (rr >= 0) & (rr < A.shape[0]) & (cc >= 0) & (cc < A.shape[1]); C[i] = np.bincount(A[rr[ok], cc[ok]], minlength=17)[:17]
    res |= {name + "_z": Z, name + "_c": C, name + "_ll": ll, name + "_km": (np.arange(m) + .5) * STEP / 1000}
    print(name, m, np.nanmax(Z), C.sum(0))
np.savez(out, **res)
