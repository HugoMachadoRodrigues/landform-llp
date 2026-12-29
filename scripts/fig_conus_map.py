"""Figure (print): most probable genetic landform group across CONUS, plus six 30 m insets.

usage: fig_conus_map.py CLASS_30M_TIF DEM_VRT OUT_STEM
Main map: mode-resampled overview of the 30 m map (~960 m pixels). Insets: native 30 m, shaded with 3DEP relief.
Writes OUT_STEM.{pdf,tiff,png}.
"""
import json, sys
from pathlib import Path
import numpy as np, rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject
from rasterio.windows import from_bounds
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

src, dem_vrt, stem = sys.argv[1], sys.argv[2], Path(sys.argv[3])
CC = json.load(open("results/conus60k_v3b/meta_llp.json"))["classes"]
HEX = dict(zip(["COAST", "EOL", "FLU_FP", "FLU_TR", "GL_FLU", "GL_TILL", "KARST", "LAC", "MASS", "MTN", "PIED", "PLAIN", "TAB", "UPL", "VOLC", "WET"],
               ["#1f78b4", "#e6c86e", "#33a02c", "#66c2a5", "#a6cee3", "#b2df8a", "#c51b7d", "#6a3d9a", "#e31a1c", "#7f3b08",
                "#fdae61", "#f6e8c3", "#bf812d", "#d9d9d9", "#000000", "#01665e"]))
NAME = {"FLU_FP": "Floodplains, drainageways", "FLU_TR": "Stream terraces", "GL_TILL": "Till and moraines",
        "GL_FLU": "Glaciofluvial", "EOL": "Eolian (dunes, loess)", "LAC": "Lacustrine and playa",
        "COAST": "Coastal and marine", "WET": "Depressions, wetlands", "KARST": "Karst", "PIED": "Piedmonts (fans, pediments)",
        "MTN": "Mountains", "UPL": "Erosional uplands", "TAB": "Tablelands and scarps", "VOLC": "Volcanic",
        "MASS": "Mass movement", "PLAIN": "Plains (undifferentiated)"}
ORDER = ["FLU_FP", "FLU_TR", "GL_TILL", "GL_FLU", "EOL", "LAC", "COAST", "WET",
         "UPL", "TAB", "MTN", "PIED", "VOLC", "KARST", "MASS", "PLAIN"]
def rgb(h): return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
LUT = np.vstack([[1, 1, 1]] + [rgb(HEX[c]) for c in CC])            # 0 = no data / water

# ---------- main map from the mode overview ----------
with rasterio.open(src) as s:
    ovr = max(o for o in s.overviews(1) if s.width / o >= 4600)
    shape = (s.height // ovr, s.width // ovr)
    q = s.read(1, out_shape=shape, resampling=Resampling.mode)
    L, B, R, T = s.bounds; res_m = (R - L) / shape[1]
ys, xs = np.nonzero(q); r0, r1, c0, c1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
q = q[r0:r1, c0:c1]
ext = (L + c0 * res_m, L + c1 * res_m, T - r1 * res_m, T - r0 * res_m)
print("main map", q.shape, f"{res_m:.0f} m pixels")

# ---------- 30 m insets ----------
from rasterio.warp import transform
INS = [("b", "Des Moines Lobe, Iowa", "depressions in the till plain", 208812, 2118177),
       ("c", "Lower Mississippi valley", "floodplain against loess bluffs", 477294, 1043600),
       ("d", "Mojave Desert, California", "ranges, piedmonts and washes", -1813725, 1394396)]
for k, t, sub, lon, lat in [("e", "Valley and Ridge, Pennsylvania", "ridges and valleys", -77.75, 40.45),
                            ("f", "Sandhills, Nebraska", "dune field and drainageways", -101.4, 42.2),
                            ("g", "Central Valley, California", "error: basin floor mapped as coastal", -119.71, 36.33)]:
    x, y = transform("EPSG:4326", "EPSG:5070", [lon], [lat]); INS.append((k, t, sub, x[0], y[0]))
HALF = 12000                                                         # 24 x 24 km
def inset(cx, cy, ex=2):
    bnds = (cx - HALF, cy - HALF, cx + HALF, cy + HALF)
    with rasterio.open(src) as s:
        w = from_bounds(*bnds, s.transform); c = s.read(1, window=w, boundless=True, fill_value=0)
        tr = s.window_transform(w)
    dem = np.zeros(c.shape, "float32")
    with rasterio.open(dem_vrt) as d:
        reproject(rasterio.band(d, 1), dem, dst_transform=tr, dst_crs="EPSG:5070", resampling=Resampling.bilinear)
    gy, gx = np.gradient(dem, 30); sl = np.arctan(np.hypot(gx, gy) * ex); asp = np.arctan2(-gx, gy)
    az, alt = np.radians(315), np.radians(42)
    hs = np.clip(np.sin(alt) * np.cos(sl) + np.cos(alt) * np.sin(sl) * np.cos(az - asp), 0, 1)
    img = LUT[c] * (0.62 + 0.38 * hs[..., None]); img[c == 0] = 1
    return img, np.bincount(c[c > 0], minlength=len(CC) + 1)

# ---------- layout: 190 mm wide (full page) ----------
sys.path.insert(0, str(Path(__file__).parent)); from figstyle import INK, INK2, head, save
insets = [(k, t, sub, cx, cy, *inset(cx, cy, 6 if k == "f" else 2)) for k, t, sub, cx, cy in INS]
W, H = 190, 236; fig = plt.figure(figsize=(W / 25.4, H / 25.4))
def axm(x, y, w, h): return fig.add_axes([x / W, 1 - (y + h) / H, w / W, h / H])
mw = 146; mh = mw * q.shape[0] / q.shape[1]; ax = axm(0, 7, mw, mh)
ax.imshow(LUT[q], extent=ext, interpolation="antialiased"); ax.set_axis_off(); head(ax, "a", "Most probable landform group, 30 m map of the conterminous United States", pad=2)
for k, t, sub, cx, cy, *_ in insets:
    ax.add_patch(Rectangle((cx - HALF * 2, cy - HALF * 2), HALF * 4, HALF * 4, fill=False, ec="white", lw=2)); ax.add_patch(Rectangle((cx - HALF * 2, cy - HALF * 2), HALF * 4, HALF * 4, fill=False, ec=INK, lw=1))
    ax.text(cx + HALF * 2.8, cy, k, fontsize=8.5, fontweight="bold", va="center", bbox=dict(fc="white", ec="none", alpha=.8, pad=.7))
sx, sy = ext[0] + 0.03 * (ext[1] - ext[0]), ext[2] + 0.06 * (ext[3] - ext[2])
for i in range(2): ax.add_patch(Rectangle((sx + i * 250000, sy), 250000, 22000, fc=INK if i == 0 else "white", ec=INK, lw=0.5))
for v in (0, 250, 500): ax.text(sx + v * 1000, sy - 18000, f"{v}" + (" km" if v == 500 else ""), ha="center", va="top", fontsize=6.8, color=INK2)
lax = axm(148, 9, 42, 84); lax.set_axis_off(); lax.set_xlim(0, 42); lax.set_ylim(84, 0); y = 0
for fam, gs in [("Water and ice", ["FLU_FP", "FLU_TR", "GL_TILL", "GL_FLU", "LAC", "WET", "COAST"]), ("Wind", ["EOL"]), ("Erosion and structure", ["UPL", "TAB", "MTN", "PIED"]), ("Not recognized or rare", ["VOLC", "KARST", "MASS", "PLAIN"])]:
    lax.text(0, y + 2, fam, fontsize=7.3, fontweight="bold", va="center"); y += 4.4
    for g in gs:
        lax.add_patch(Rectangle((0, y), 4.2, 3, fc=HEX[g], ec="#9a978f" if g in ("UPL", "PLAIN") else "none", lw=0.4)); lax.text(5.6, y + 1.6, NAME[g], va="center", fontsize=7); y += 4
    y += 1.2
iw = 58; gap = (190 - 3 * iw) / 2; y0 = 7 + mh + 10
for j, (k, t, sub, cx, cy, img, cnt) in enumerate(insets):
    a = axm((j % 3) * (iw + gap), y0 + (j // 3) * (iw + 9.5), iw, iw); a.imshow(img, interpolation="nearest"); a.set_xticks([]); a.set_yticks([]); head(a, k, t, sub, pad=2)
    for sp in a.spines.values(): sp.set_color("#c9c6be")
    n = img.shape[1]; px = 5000 / 30; a.plot([n - px - 25, n - 25], [n - 35] * 2, color=INK, lw=2, solid_capstyle="butt"); a.text(n - px / 2 - 25, n - 52, "5 km", ha="center", va="bottom", fontsize=7, bbox=dict(fc="white", ec="none", alpha=.75, pad=.6))
    print(k, [(CC[i - 1], round(cnt[i] / cnt.sum(), 2)) for i in np.argsort(cnt)[::-1][:5] if i > 0])
print("bottom", y0 + 2 * iw + 9.5); save(fig, stem)
