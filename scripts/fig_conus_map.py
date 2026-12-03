"""Figure 2 (print): most probable genetic landform group across CONUS, plus three 30 m insets.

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
CC = json.load(open("results/conus60k_v3w/meta_llp.json"))["classes"]
HEX = dict(zip(["COAST", "EOL", "FLU_FP", "FLU_TR", "GL_FLU", "GL_TILL", "KARST", "LAC", "MASS", "MTN", "PIED", "PLAIN", "TAB", "UPL", "VOLC", "WET"],
               ["#1f78b4", "#e6c86e", "#33a02c", "#66c2a5", "#a6cee3", "#b2df8a", "#c51b7d", "#6a3d9a", "#e31a1c", "#7f3b08",
                "#fdae61", "#f6e8c3", "#bf812d", "#d9d9d9", "#000000", "#01665e"]))
NAME = {"FLU_FP": "Floodplains and drainageways", "FLU_TR": "Stream terraces", "GL_TILL": "Till plains and moraines",
        "GL_FLU": "Outwash and ice-contact", "EOL": "Eolian (dunes, loess)", "LAC": "Lacustrine and playa",
        "COAST": "Coastal and marine", "WET": "Depressions and wetlands", "KARST": "Karst", "PIED": "Piedmonts (fans, pediments)",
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
INS = [("b", "Des Moines Lobe, Iowa", 208812, 2118177), ("c", "Mississippi valley, Mississippi", 477294, 1043600),
       ("d", "Mojave Desert, California", -1813725, 1394396)]
HALF = 12000                                                         # 24 x 24 km
def inset(cx, cy):
    bnds = (cx - HALF, cy - HALF, cx + HALF, cy + HALF)
    with rasterio.open(src) as s:
        w = from_bounds(*bnds, s.transform); c = s.read(1, window=w, boundless=True, fill_value=0)
        tr = s.window_transform(w)
    dem = np.zeros(c.shape, "float32")
    with rasterio.open(dem_vrt) as d:
        reproject(rasterio.band(d, 1), dem, dst_transform=tr, dst_crs="EPSG:5070", resampling=Resampling.bilinear)
    gy, gx = np.gradient(dem, 30); sl = np.arctan(np.hypot(gx, gy) * 2); asp = np.arctan2(-gx, gy)
    az, alt = np.radians(315), np.radians(42)
    hs = np.clip(np.sin(alt) * np.cos(sl) + np.cos(alt) * np.sin(sl) * np.cos(az - asp), 0, 1)
    img = LUT[c] * (0.62 + 0.38 * hs[..., None]); img[c == 0] = 1
    return img, np.bincount(c[c > 0], minlength=len(CC) + 1)
insets = [(k, t, cx, cy, *inset(cx, cy)) for k, t, cx, cy in INS]

# ---------- layout: 190 mm wide (full page) ----------
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial"],
                     "font.size": 7, "pdf.fonttype": 42})
INK, INK2 = "#1d1d1b", "#5f5d57"
Wmm, Hmm = 190, 220.5
fig = plt.figure(figsize=(Wmm / 25.4, Hmm / 25.4))
def ax_mm(x, y, w, h): return fig.add_axes([x / Wmm, 1 - (y + h) / Hmm, w / Wmm, h / Hmm])

mh = 190 * q.shape[0] / q.shape[1]
ax = ax_mm(0, 6, 190, mh)
ax.imshow(LUT[q], extent=ext, interpolation="nearest"); ax.set_axis_off()
ax.text(0.0, 1.0, "a", transform=ax.transAxes, fontsize=10, fontweight="bold", va="top", color=INK)
for k, t, cx, cy, *_ in insets:
    ax.add_patch(Rectangle((cx - HALF * 1.6, cy - HALF * 1.6), HALF * 3.2, HALF * 3.2, fill=False, ec=INK, lw=0.9))
    ax.text(cx + HALF * 2.2, cy + HALF * 1.2, k, fontsize=8, fontweight="bold", color=INK, va="bottom")
# scale bar (EPSG:5070 is equal-area; distances near true along the standard parallels)
sx, sy = ext[0] + 0.03 * (ext[1] - ext[0]), ext[2] + 0.06 * (ext[3] - ext[2])
for i in range(4):
    ax.add_patch(Rectangle((sx + i * 125000, sy), 125000, 22000, fc=INK if i % 2 == 0 else "white", ec=INK, lw=0.5))
for v in (0, 250, 500):
    ax.text(sx + v * 1000, sy - 18000, f"{v}" + (" km" if v == 500 else ""), ha="center", va="top", fontsize=6.5, color=INK2)

# legend: 4 columns of 4, ordered by process family
ly = 6 + mh + 3
lax = ax_mm(0, ly, 190, 22); lax.set_axis_off(); lax.set_xlim(0, 190); lax.set_ylim(22, 0)
for i, g in enumerate(ORDER):
    col, row = divmod(i, 4); x, y = col * 48, row * 5.2 + 1
    lax.add_patch(Rectangle((x, y), 4.2, 3.4, fc=HEX[g], ec="#9a978f" if g in ("UPL", "PLAIN") else "none", lw=0.4))
    lax.text(x + 5.6, y + 1.8, NAME[g], va="center", fontsize=7, color=INK)

# insets
iy = ly + 27.5; iw = 58; gap = (190 - 3 * iw) / 2
for j, (k, t, cx, cy, img, cnt) in enumerate(insets):
    a = ax_mm(j * (iw + gap), iy, iw, iw)
    a.imshow(img, interpolation="nearest"); a.set_xticks([]); a.set_yticks([])
    for sp in a.spines.values(): sp.set_color("#b9b6ae"); sp.set_linewidth(0.5)
    a.set_title(f"$\\bf{{{k}}}$  {t}", loc="left", fontsize=7.5, color=INK, pad=3)
    n = img.shape[1]; px = 5000 / 30                                     # 5 km bar
    a.add_patch(Rectangle((n - px - 25, n - 40), px, 9, fc=INK, ec="white", lw=0.6))
    a.text(n - px / 2 - 25, n - 48, "5 km", ha="center", va="bottom", fontsize=6.5, color=INK,
           bbox=dict(fc="white", ec="none", alpha=0.7, pad=0.6))
    top = [CC[i - 1] for i in np.argsort(cnt)[::-1][:3] if cnt[i] > 0 and i > 0]
    print(k, "top groups", top)
fig.text(0, 1 - (iy + iw + 2.5) / Hmm, "Insets b–d: native 30 m resolution, 24 × 24 km, shaded with 3DEP relief. "
         "White: water map units or no gNATSGO data.", fontsize=6.5, color=INK2, va="top")

fig.savefig(stem.with_suffix(".pdf"), dpi=600)
fig.savefig(stem.with_suffix(".tiff"), dpi=600, pil_kwargs={"compression": "tiff_lzw"})
fig.savefig(stem.with_suffix(".png"), dpi=300)
print("height used (mm):", iy + iw + 8)
