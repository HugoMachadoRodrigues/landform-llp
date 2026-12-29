"""Two print figures built on the 357 CONUS tiles.

usage: fig_conus_tiles.py OUT_DIR
  study_area.*  (a) CONUS tiles coloured by the share of held-out labelled area in mixed map units, pilot locations;
                (b-e) the four pilots: SSURGO dominant group (v3) over relief, held-out 5 km blocks outlined.
  tile_gain.*   LLP minus dominant, per tile: (a) mixed-polygon composition error, (b) pure-polygon accuracy.
"""
import json, os, sys
from pathlib import Path
import numpy as np, pandas as pd, rasterio
from rasterio.enums import Resampling
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, ListedColormap, BoundaryNorm
from matplotlib.patches import Rectangle, Patch

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
QL = Path(os.environ.get("GEOMORPH_DATA", Path.home() / "GeomorphData")) / "conus" / os.environ.get("CONUS_QUICKLOOK", "conus_landform_class_quicklook_60k_v3b.tif")
R = Path(os.environ.get("CONUS_RESULTS", "results/conus60k_v3b"))   # folder with eval_tiles_{llp,dominant}.csv and meta_llp.json
INK, INK2, LAND = "#1d1d1b", "#5f5d57", "#e9e7e2"
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial"],
                     "font.size": 7, "pdf.fonttype": 42})
HEX = {"COAST": "#1f78b4", "EOL": "#e6c86e", "FLU_FP": "#33a02c", "FLU_TR": "#66c2a5", "GL_FLU": "#a6cee3",
       "GL_TILL": "#b2df8a", "KARST": "#c51b7d", "LAC": "#6a3d9a", "MASS": "#e31a1c", "MTN": "#7f3b08",
       "PIED": "#fdae61", "PLAIN": "#f6e8c3", "TAB": "#bf812d", "UPL": "#d9d9d9", "VOLC": "#000000", "WET": "#01665e"}
NAME = {"FLU_FP": "Floodplains", "FLU_TR": "Stream terraces", "GL_TILL": "Till and moraines", "GL_FLU": "Glaciofluvial",
        "EOL": "Eolian", "LAC": "Lacustrine and playa", "COAST": "Coastal and marine", "WET": "Depressions and wetlands", "KARST": "Karst",
        "PIED": "Piedmonts", "MTN": "Mountains", "UPL": "Erosional uplands", "TAB": "Tablelands", "VOLC": "Volcanic",
        "MASS": "Mass movement", "PLAIN": "Plains"}
def rgb(h): return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
def save(fig, name):
    fig.savefig(out / f"{name}.pdf", dpi=600)
    fig.savefig(out / f"{name}.tiff", dpi=600, pil_kwargs={"compression": "tiff_lzw"})
    fig.savefig(out / f"{name}.png", dpi=300)

# ---------- tiles ----------
def tile_stats(m):
    t = pd.read_csv(R / f"eval_tiles_{m}.csv").set_index("tile")
    return t
L, D = tile_stats("llp"), tile_stats("dominant")
tiles = pd.DataFrame({"share_multi": L.w_multi / L.w,
                      "gain": D.tvd_hard_multi / D.w_multi - L.tvd_hard_multi / L.w_multi,
                      "acc_diff": L.pure_correct / L.n_pure - D.pure_correct / D.n_pure, "w_multi": L.w_multi})
bb = tiles.index.str.replace("conus_", "").str.split("_", expand=True).to_frame().astype(float).values
tiles[["x0", "y1", "x1", "y0"]] = bb
print(len(tiles), "tiles;", (tiles.gain > 0).sum(), "with LLP better")

with rasterio.open(QL) as s: q = s.read(1); qt = s.transform
land = q > 0
ys, xs = np.nonzero(land); r0, r1, c0, c1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
ext = (qt.c + c0 * qt.a, qt.c + c1 * qt.a, qt.f + r1 * qt.e, qt.f + r0 * qt.e)
def tile_raster(col):
    v = np.full(q.shape, np.nan)
    for _, t in tiles.iterrows():
        if not np.isfinite(t[col]): continue
        ca, ra = ~qt * (t.x0, t.y1); cb, rb = ~qt * (t.x1, t.y0)
        sl = (slice(max(int(round(ra)), 0), int(round(rb))), slice(max(int(round(ca)), 0), int(round(cb))))
        v[sl] = np.where(land[sl], t[col], np.nan)
    return v[r0:r1, c0:c1]
def base(ax):
    bg = np.where(land[r0:r1, c0:c1], 1.0, np.nan)
    ax.imshow(bg, extent=ext, cmap=ListedColormap([LAND]), interpolation="nearest"); ax.set_axis_off()
def scalebar(ax, km=500):
    sx, sy = ext[0] + 0.03 * (ext[1] - ext[0]), ext[2] + 0.05 * (ext[3] - ext[2])
    for i in range(2):
        ax.add_patch(Rectangle((sx + i * km * 500, sy), km * 500, 20000, fc=INK if i == 0 else "white", ec=INK, lw=0.5))
    ax.text(sx, sy - 15000, "0", ha="center", va="top", fontsize=6, color=INK2)
    ax.text(sx + km * 1000, sy - 15000, f"{km} km", ha="center", va="top", fontsize=6, color=INK2)

PILOTS = [("IA169", "Story County, Iowa", "Des Moines Lobe till plain"), ("NJ037", "Sussex County, New Jersey", "glaciated Valley and Ridge"),
          ("FL001", "Alachua County, Florida", "karstic coastal plain"), ("CA794", "Joshua Tree NP, California", "Mojave ranges and piedmonts")]

# ---------- study area ----------
Wmm, Hmm = 190, 173
fig = plt.figure(figsize=(Wmm / 25.4, Hmm / 25.4))
mh = 112
ax = fig.add_axes([0, 1 - (8 + 95.5) / Hmm, 0.80, 95.5 / Hmm])
base(ax)
blues = LinearSegmentedColormap.from_list("b", ["#dbe8f7", "#86b6ef", "#2a78d6", "#184f95", "#0d366b"])
im = ax.imshow(tile_raster("share_multi"), extent=ext, cmap=blues, vmin=0, vmax=0.5, interpolation="nearest")
for _, t in tiles.iterrows():
    ax.add_patch(Rectangle((t.x0, t.y0), t.x1 - t.x0, t.y1 - t.y0, fill=False, ec="white", lw=0.25))
for k, (code, name, _) in enumerate(PILOTS):
    with rasterio.open(f"data/pilot/{code}/bags.tif") as s: b = s.bounds
    cx, cy = (b.left + b.right) / 2, (b.bottom + b.top) / 2
    ax.plot(cx, cy, marker="o", ms=5.5, mfc="#eb6834", mec="white", mew=0.9)
    ax.annotate("bcde"[k], (cx, cy), xytext=(5, 4), textcoords="offset points", fontsize=8, fontweight="bold", color=INK)
scalebar(ax)
fig.text(0, 1 - 5 / Hmm, "a", fontsize=10, fontweight="bold", color=INK); fig.text(0.02, 1 - 5 / Hmm, "How much of the surveyed area lies in mixed map units, by map tile", fontsize=8.5, color=INK)
cax = fig.add_axes([0.83, 1 - (4 + mh * 0.62) / Hmm, 0.018, mh * 0.42 / Hmm])
cb = fig.colorbar(im, cax=cax); cb.outline.set_linewidth(0.3); cb.ax.tick_params(labelsize=6.5, length=2, width=0.4, colors=INK2)
cb.set_ticks([0, 0.1, 0.2, 0.3, 0.4, 0.5]); cb.set_ticklabels(["0", "10", "20", "30", "40", "≥50"])
cax.set_title("Mixed map\nunits (% of\nheld-out area)", fontsize=6.5, color=INK, loc="left", pad=4)
fig.text(0.83, 1 - (4 + mh * 0.70) / Hmm, "Tiles: 164 × 164 km;\n346 with held-out\nlabelled polygons\n● pilot regions (10 m)", fontsize=6.3,
         color=INK2, va="top")

# pilots
pw, gap = 44.5, 3.0; py = 103
present = set()
for k, (code, name, desc) in enumerate(PILOTS):
    A = Path(f"data/pilot/{code}")
    with rasterio.open(A / "bags.tif") as s:
        f = max(s.width, s.height) / 1100
        shp = (int(s.height / f), int(s.width / f))
        B = s.read(1, out_shape=shp, resampling=Resampling.nearest).astype(int); res = s.res[0] * s.width / shp[1]
    with rasterio.open(A / "dem10.tif") as s:
        Z = s.read(1, out_shape=shp, resampling=Resampling.average).astype(float)
    pct = pd.read_csv(A / "mu_group_pct_v3.csv", index_col="mukey"); bags = pd.read_csv(A / "bags.csv")
    groups = [c for c in pct.columns if c != "UNK"]
    dom = pct[groups].idxmax(axis=1).where(pct[groups].sum(axis=1) > 0)
    lut = np.full(B.max() + 1, "", dtype=object); lut[bags.bag.values] = dom.reindex(bags.mukey).fillna("").values
    G = lut[B]
    img = np.ones(B.shape + (3,))
    for g in set(G.ravel()) - {""}:
        img[G == g] = rgb(HEX[g]); present.add(g)
    gy, gx = np.gradient(Z, res); sl = np.arctan(np.hypot(gx, gy) * 2.5); asp = np.arctan2(-gx, gy)
    hs = np.clip(np.sin(np.radians(40)) * np.cos(sl) + np.cos(np.radians(40)) * np.sin(sl) * np.cos(np.radians(315) - asp), 0, 1)
    img = img * (0.55 + 0.45 * hs[..., None]); img[B == 0] = 1
    a = fig.add_axes([(k * (pw + gap)) / Wmm, 1 - (py + 7 + pw) / Hmm, pw / Wmm, pw / Hmm])
    a.imshow(img, interpolation="nearest"); a.set_xticks([]); a.set_yticks([])
    for sp in a.spines.values(): sp.set_visible(False)
    # held-out 5 km blocks (same split as training, split seed 0)
    meta = json.load(open(f"runs/{code}_v3_llp_s0/meta.json")); tb = meta["test_blocks"]
    with rasterio.open(A / "bags.tif") as s: H0, W0 = s.height, s.width
    bpx = int(5000 / 10); nbx = W0 // bpx + 1
    for t in tb:
        br, bc = divmod(t, nbx)
        blk = B[int(br * bpx / f):int((br + 1) * bpx / f), int(bc * bpx / f):int((bc + 1) * bpx / f)]
        if not (blk > 0).any(): continue
        a.add_patch(Rectangle((bc * bpx / f - 0.5, br * bpx / f - 0.5), bpx / f, bpx / f, fill=False, ec=INK, lw=0.6, ls=(0, (2, 1.2))))
    a.set_xlim(-0.5, shp[1] - 0.5); a.set_ylim(shp[0] - 0.5, -0.5); a.set_anchor("N")
    a.annotate(f"$\\bf{{{'bcde'[k]}}}$  {name}", (0, 1), xycoords="axes fraction", xytext=(0, 12), textcoords="offset points",
               fontsize=7, color=INK, va="bottom")
    a.annotate(desc, (0, 1), xycoords="axes fraction", xytext=(0, 3), textcoords="offset points", fontsize=6.3, color=INK2, va="bottom")
    km = 10; a.plot([shp[1] * 0.05, shp[1] * 0.05 + km * 1000 / res], [shp[0] * 0.95] * 2, color=INK, lw=1.6, solid_capstyle="butt")
    a.text(shp[1] * 0.05 + km * 500 / res, shp[0] * 0.93, f"{km} km", ha="center", va="bottom", fontsize=6, color=INK,
           bbox=dict(fc="white", ec="none", alpha=0.75, pad=0.8))
order = ["FLU_FP", "FLU_TR", "GL_TILL", "GL_FLU", "EOL", "LAC", "COAST", "WET", "UPL", "TAB", "MTN", "PIED", "VOLC", "KARST", "MASS", "PLAIN"]
hand = [Patch(fc=HEX[g], ec="#9a978f" if g in ("UPL", "PLAIN") else "none", lw=0.4, label=NAME[g]) for g in order if g in present]
hand.append(Rectangle((0, 0), 1, 1, fill=False, ec=INK, lw=0.6, ls=(0, (2, 1.2)), label="Held-out 5 km block"))
fig.legend(handles=hand, loc="lower left", bbox_to_anchor=(0, 0.0), ncol=6, frameon=False, fontsize=6.5,
           handlelength=1.2, handleheight=1.0, columnspacing=1.2)
save(fig, "study_area"); plt.close(fig)

# ---------- tile gain ----------
div = LinearSegmentedColormap.from_list("d", ["#a04016", "#eb6834", "#f4b49a", "#ecebe7", "#9ec5f4", "#2a78d6", "#184f95"])
Wmm, Hmm = 190, 70
fig = plt.figure(figsize=(Wmm / 25.4, Hmm / 25.4))
for j, (col, title, lim, fmt, lab) in enumerate([
        ("gain", "Mixed-polygon composition error, dominant − LLP", 0.12, "{:+.2f}", ("dominant better", "LLP better")),
        ("acc_diff", "Pure-polygon accuracy, LLP − dominant", 0.12, "{:+.2f}", ("dominant better", "LLP better"))]):
    ax = fig.add_axes([j * 0.5 + 0.005, 0.2, 0.485, 0.6]); base(ax)
    v = tiles[col].where(tiles.w_multi > 0) if col == "gain" else tiles[col]
    tiles["_v"] = v
    im = ax.imshow(tile_raster("_v"), extent=ext, cmap=div, vmin=-lim, vmax=lim, interpolation="nearest")
    for _, t in tiles.iterrows():
        ax.add_patch(Rectangle((t.x0, t.y0), t.x1 - t.x0, t.y1 - t.y0, fill=False, ec="white", lw=0.25))
    ax.text(0.0, 1.17, f"$\\bf{{{'ab'[j]}}}$  {title}", transform=ax.transAxes, fontsize=7.5, color=INK)
    n_pos = int((v > 0).sum()); n = int(v.notna().sum())
    ax.text(0.0, 1.07, f"LLP better in {n_pos} of {n} tiles", transform=ax.transAxes, fontsize=6.5, color=INK2, va="bottom")
    cax = fig.add_axes([j * 0.5 + 0.12, 0.12, 0.26, 0.03])
    cb = fig.colorbar(im, cax=cax, orientation="horizontal"); cb.outline.set_linewidth(0.3)
    cb.set_ticks([-lim, -lim / 2, 0, lim / 2, lim]); cb.set_ticklabels([f"≤{-lim:.2f}".replace("-", "−"), f"{-lim/2:.2f}".replace("-", "−"), "0", f"+{lim/2:.2f}", f"≥+{lim:.2f}"])
    cb.ax.tick_params(labelsize=6, length=2, width=0.4, colors=INK2)
    cax.text(0, -2.4, lab[0], transform=cax.transAxes, fontsize=6, color=INK2, va="top")
    cax.text(1, -2.4, lab[1], transform=cax.transAxes, fontsize=6, color=INK2, va="top", ha="right")
save(fig, "tile_gain"); plt.close(fig)
print("done")
