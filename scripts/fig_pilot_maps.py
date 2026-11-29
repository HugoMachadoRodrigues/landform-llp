"""Figure (print): SSURGO dominant group vs the dominant-label U-Net vs the LLP U-Net, one held-out 5 km block per pilot.

usage: fig_pilot_maps.py OUT_STEM [SEED]
For each pilot, the held-out block with the largest area-weighted LLP gain on mixed polygons is shown
(columns = pilots, rows = SSURGO / dominant model / LLP model). Map-unit polygon boundaries are drawn on every panel.
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd, rasterio
from scipy import ndimage as ndi
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

stem = Path(sys.argv[1]); seed = int(sys.argv[2]) if len(sys.argv) > 2 else 0
HEX = {"COAST": "#1f78b4", "EOL": "#e6c86e", "FLU_FP": "#33a02c", "FLU_TR": "#66c2a5", "GL_FLU": "#a6cee3",
       "GL_TILL": "#b2df8a", "KARST": "#c51b7d", "LAC": "#6a3d9a", "MASS": "#e31a1c", "MTN": "#7f3b08",
       "PIED": "#fdae61", "PLAIN": "#f6e8c3", "TAB": "#bf812d", "UPL": "#d9d9d9", "VOLC": "#000000", "WET": "#01665e"}
NAME = {"FLU_FP": "Floodplains", "FLU_TR": "Stream terraces", "GL_TILL": "Till plains", "GL_FLU": "Outwash",
        "EOL": "Eolian", "LAC": "Lacustrine", "COAST": "Coastal", "WET": "Depressions and wetlands", "KARST": "Karst",
        "PIED": "Piedmonts", "MTN": "Mountains", "UPL": "Erosional uplands", "TAB": "Tablelands", "VOLC": "Volcanic",
        "MASS": "Mass movement", "PLAIN": "Plains"}
PILOTS = [("IA169", "Story County, Iowa"), ("NJ037", "Sussex County, New Jersey"),
          ("FL001", "Alachua County, Florida"), ("CA794", "Joshua Tree NP, California")]
def rgb(h): return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
INK, INK2 = "#1d1d1b", "#5f5d57"

panels, present = [], set()
for code, name in PILOTS:
    A = Path(f"data/pilot/{code}"); RL = Path(f"runs/{code}_v2_llp_s{seed}"); RD = Path(f"runs/{code}_v2_dominant_s{seed}")
    meta = json.load(open(RL / "meta.json")); cls = meta["classes"]; K = len(cls)
    with rasterio.open(A / "bags.tif") as s: B = s.read(1).astype(int); res = s.res[0]
    with rasterio.open(A / "dem10.tif") as s: Z = s.read(1).astype(float)
    with rasterio.open(RL / "prob.tif") as s: PL = s.read().argmax(0)
    with rasterio.open(RD / "prob.tif") as s: PD = s.read().argmax(0)
    pct = pd.read_csv(A / "mu_group_pct_v2.csv", index_col="mukey"); bags = pd.read_csv(A / "bags.csv")
    known = pct[cls].sum(axis=1); q = pct[cls].div(known.replace(0, np.nan), axis=0).fillna(0); w = known / pct.sum(axis=1)
    nb = B.max() + 1
    Q = np.zeros((nb, K)); Q[bags.bag.values] = q.reindex(bags.mukey).fillna(0).values
    Wb = np.zeros(nb); Wb[bags.bag.values] = w.reindex(bags.mukey).fillna(0).values
    test = np.load(RL / "bag_test.npy")
    m = B > 0; n = np.bincount(B[m], minlength=nb).astype(float)
    def comp(P):
        c = np.zeros((nb, K)); np.add.at(c, (B[m], P[m]), 1); return c / np.maximum(n, 1)[:, None]
    tl = 0.5 * np.abs(Q - comp(PL)).sum(1); td = 0.5 * np.abs(Q - comp(PD)).sum(1)
    srt = np.sort(Q, 1); mixed = (srt[:, -2] >= 0.15) & test & (Wb >= 0.5) & (n > 0)
    # choose the held-out 5 km block with the largest pixel-weighted gain on mixed polygons
    bpx = int(5000 / res); H, W = B.shape; nbx = W // bpx + 1
    rr, cc = np.nonzero(m); bb = B[rr, cc]
    cr = np.bincount(bb, rr, nb) / np.maximum(n, 1); ccn = np.bincount(bb, cc, nb) / np.maximum(n, 1)
    blk = (cr // bpx).astype(int) * nbx + (ccn // bpx).astype(int)
    gain = pd.Series(np.where(mixed, (td - tl) * n * Wb, 0)).groupby(blk).sum()
    gain = gain[[b in set(meta["test_blocks"]) for b in gain.index]]
    bsel = int(gain.idxmax()); br, bc = divmod(bsel, nbx)
    win = (slice(br * bpx, (br + 1) * bpx), slice(bc * bpx, (bc + 1) * bpx))
    inwin = np.unique(B[win]); mw = mixed[inwin].sum()
    print(code, "block", bsel, "mixed test polygons in window:", mw)
    # rasters for the window
    Bw = B[win]; dom = Q.argmax(1)
    ss = np.where(Bw > 0, dom[Bw], -1); ss[(Bw > 0) & (Q[Bw].sum(-1) == 0)] = -1
    gy, gx = np.gradient(Z[win], res); sl = np.arctan(np.hypot(gx, gy) * 2.5); asp = np.arctan2(-gx, gy)
    hs = np.clip(np.sin(np.radians(40)) * np.cos(sl) + np.cos(np.radians(40)) * np.sin(sl) * np.cos(np.radians(315) - asp), 0, 1)
    edge = (ndi.maximum_filter(Bw, 3) != ndi.minimum_filter(Bw, 3))
    def paint(C):
        img = np.ones(C.shape + (3,))
        for k in np.unique(C):
            if k < 0: continue
            img[C == k] = rgb(HEX[cls[k]]); present.add(cls[k])
        img = img * (0.6 + 0.4 * hs[..., None]); img[(C < 0)] = 0.93
        img[edge] = img[edge] * 0.5
        return img
    panels.append((code, name, [paint(ss), paint(np.where(Bw > 0, PD[win], -1)), paint(np.where(Bw > 0, PL[win], -1))],
                   int(mw)))

plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial"],
                     "font.size": 7, "pdf.fonttype": 42})
Wmm = 190; pw = 39.5; gap = 2.4; lx = 190 - 4 * pw - 3 * gap - 1.2; top = 9; Hmm = top + 3 * (pw + gap) + 16
fig = plt.figure(figsize=(Wmm / 25.4, Hmm / 25.4))
ROWS = ["SSURGO:\ndominant group\nof the map unit", "U-Net trained on\nthe dominant label", "U-Net trained on\nlabel proportions\n(LLP)"]
for r, lab in enumerate(ROWS):
    fig.text((lx - 2.5) / Wmm, 1 - (top + r * (pw + gap) + pw / 2) / Hmm, lab, fontsize=6.8, color=INK, va="center", ha="right", linespacing=1.25)
letters = iter("abcdefghijkl")
for c, (code, name, imgs, mw) in enumerate(panels):
    x = lx + c * (pw + gap)
    fig.text(x / Wmm, 1 - (top - 2.0) / Hmm, f"{name}", fontsize=7, color=INK, va="bottom", fontweight="bold")
    for r, img in enumerate(imgs):
        ax = fig.add_axes([x / Wmm, 1 - (top + r * (pw + gap) + pw) / Hmm, pw / Wmm, pw / Hmm])
        ax.imshow(img, interpolation="nearest"); ax.set_xticks([]); ax.set_yticks([])
        for sp in ax.spines.values(): sp.set_linewidth(0.4); sp.set_color("#b9b6ae")
        ax.text(0.025, 0.975, next(letters), transform=ax.transAxes, fontsize=8, fontweight="bold", va="top", color=INK,
                bbox=dict(fc="white", ec="none", alpha=0.8, pad=1.0))
        if r == 2 and c == 0:
            n = img.shape[1]; px = 1000 / 10
            ax.plot([n - px - 20, n - 20], [n - 22, n - 22], color=INK, lw=1.8, solid_capstyle="butt")
            ax.text(n - px / 2 - 20, n - 30, "1 km", ha="center", va="bottom", fontsize=6, color=INK,
                    bbox=dict(fc="white", ec="none", alpha=0.8, pad=0.6))
order = ["FLU_FP", "FLU_TR", "GL_TILL", "GL_FLU", "EOL", "LAC", "COAST", "WET", "UPL", "TAB", "MTN", "PIED", "VOLC", "KARST", "MASS", "PLAIN"]
hand = [Patch(fc=HEX[g], ec="#9a978f" if g in ("UPL", "PLAIN") else "none", lw=0.4, label=NAME[g]) for g in order if g in present]
hand.append(Patch(fc="#ededed", ec="none", label="No labelled map unit"))
fig.legend(handles=hand, loc="lower left", bbox_to_anchor=(lx / Wmm, 0.0), ncol=6, frameon=False, fontsize=6.5,
           handlelength=1.2, columnspacing=1.1)
fig.savefig(stem.with_suffix(".pdf"), dpi=600)
fig.savefig(stem.with_suffix(".tiff"), dpi=600, pil_kwargs={"compression": "tiff_lzw"})
fig.savefig(stem.with_suffix(".png"), dpi=300)
