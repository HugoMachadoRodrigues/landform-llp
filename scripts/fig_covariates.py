"""Figure (print): the 14 terrain covariates plus the input DEM over one window of a pilot region.

usage: fig_covariates.py AOI_DIR ROW COL SIZE_PX OUT_STEM
Reads AOI_DIR/covariates.tif and dem10.tif; shows a SIZE_PX square window centred on (ROW, COL).
Writes OUT_STEM.{pdf,tiff,png}.
"""
import sys
from pathlib import Path
import numpy as np, rasterio
from rasterio.windows import Window
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

aoi, r0, c0, n, stem = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])
win = Window(c0 - n // 2, r0 - n // 2, n, n)
with rasterio.open(aoi / "covariates.tif") as s:
    X = {d: s.read(i + 1, window=win).astype(float) for i, d in enumerate(s.descriptions)}; res = s.res[0]
with rasterio.open(aoi / "dem10.tif") as s:
    Z = s.read(1, window=win).astype(float)

gy, gx = np.gradient(Z, res); sl = np.arctan(np.hypot(gx, gy) * 1.5); asp = np.arctan2(-gx, gy)
HS = np.clip(np.sin(np.radians(40)) * np.cos(sl) + np.cos(np.radians(40)) * np.sin(sl) * np.cos(np.radians(315) - asp), 0, 1)

# (key, title, units, kind) ; kind: seq colormap name or "div"
ROWS = [("Local form and relief", [("slope", "Slope", "°", "Oranges"), ("curv_prof", "Profile curvature", "10⁻² m⁻¹", "div"),
                                   ("curv_plan", "Plan curvature", "10⁻² m⁻¹", "div"), ("relief_250m", "Relief, 250 m", "m", "Oranges"),
                                   ("relief_1000m", "Relief, 1000 m", "m", "Oranges")]),
        ("Relative position", [("elev_rel", "Elevation − 5 km mean", "m", "div"), ("tpi_50m", "TPI, 50 m", "m", "div"),
                               ("tpi_250m", "TPI, 250 m", "m", "div"), ("tpi_1000m", "TPI, 1000 m", "m", "div"),
                               ("tpi_3000m", "TPI, 3000 m", "m", "div")]),
        ("DEM and hydrology", [("dem", "Elevation (input)", "m a.s.l.", "dem"), ("twi", "Topographic wetness index", "–", "Blues"),
                       ("hand", "Height above drainage", "m", "Purples"), ("log_acc", "Flow accumulation", "ln(1 + cells)", "Blues"),
                       ("depr_depth", "Depression depth", "m", "Blues")])]

INK, INK2 = "#1d1d1b", "#5f5d57"
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial"],
                     "font.size": 6.5, "pdf.fonttype": 42})
Wmm = 190; pw = 32.5; gap = 3.6; lx = 190 - 5 * pw - 4 * gap - 2.5; rowh = pw + 17
Hmm = 3 * rowh + 5; fig = plt.figure(figsize=(Wmm / 25.4, Hmm / 25.4))
letters = iter("abcdefghijklmno")
for ri, (rlab, items) in enumerate(ROWS):
    y = 4 + ri * rowh
    fig.text(3.2 / Wmm, 1 - (y + 6 + pw / 2) / Hmm, rlab, fontsize=7.5, fontweight="bold", color=INK, va="center", ha="center", rotation=90)
    for ci, (k, title, unit, kind) in enumerate(items):
        x = lx + ci * (pw + gap)
        ax = fig.add_axes([x / Wmm, 1 - (y + 6 + pw) / Hmm, pw / Wmm, pw / Hmm])
        a = Z if k == "dem" else X[k]
        if kind == "div":
            v = np.nanpercentile(np.abs(a), 98); kw = dict(cmap="RdBu_r", vmin=-v, vmax=v)
        elif kind == "dem":
            lo, hi = np.nanpercentile(a, [1, 99]); kw = dict(cmap="gist_earth", vmin=lo, vmax=hi)
        else:
            lo, hi = np.nanpercentile(a, [2, 98]); kw = dict(cmap=kind, vmin=lo, vmax=hi)
        im = ax.imshow(a, interpolation="nearest", **kw)
        if kind == "dem": ax.imshow(HS, cmap="gray", alpha=0.35, interpolation="nearest")
        ax.set_xticks([]); ax.set_yticks([])
        for sp in ax.spines.values(): sp.set_linewidth(0.4); sp.set_color("#b9b6ae")
        ax.set_title(f"$\\bf{{{next(letters)}}}$  {title}", fontsize=6.8, color=INK, loc="left", pad=2.5)
        cax = fig.add_axes([x / Wmm, 1 - (y + 6 + pw + 4.2) / Hmm, pw / Wmm, 1.6 / Hmm])
        cb = fig.colorbar(im, cax=cax, orientation="horizontal"); cb.outline.set_linewidth(0.3)
        cb.ax.tick_params(labelsize=5.5, length=1.5, width=0.3, colors=INK2, pad=1)
        cb.locator = matplotlib.ticker.MaxNLocator(3); cb.update_ticks()
        cb.ax.text(1.0, -2.6, unit, transform=cb.ax.transAxes, ha="right", va="top", fontsize=5.5, color=INK2)
# scale bar on the DEM panel
ax = fig.axes[[i for i, a in enumerate(fig.axes) if a.get_title(loc="left").endswith("Elevation (input)")][0]]
px = 2000 / res
ax.plot([n * 0.06, n * 0.06 + px], [n * 0.93, n * 0.93], color="white", lw=2.2, solid_capstyle="butt")
ax.text(n * 0.06 + px / 2, n * 0.89, "2 km", color="white", ha="center", va="bottom", fontsize=6, fontweight="bold")

fig.savefig(stem.with_suffix(".pdf"), dpi=600)
fig.savefig(stem.with_suffix(".tiff"), dpi=600, pil_kwargs={"compression": "tiff_lzw"})
fig.savefig(stem.with_suffix(".png"), dpi=300)
print("window", n * res / 1000, "km")
