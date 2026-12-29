"""Figure (print): SSURGO dominant group vs the dominant-label U-Net vs the LLP U-Net, two held-out 5 km blocks per pilot.

usage: fig_pilot_maps.py OUT_STEM [SEED]
Blocks are not hand-picked. For every held-out block with at least 30% labelled test area, the paired difference in
hard composition error (TVD, dominant minus LLP, pixel-weighted over all held-out polygons with w >= 0.5, averaged over
the three seeds) is computed; the block closest to the median difference ("typical") and the block with the lowest
difference ("least favourable to LLP") are shown. Maps are from seed SEED (default 0). Legend v3.
Rows = pilots; columns = SSURGO / dominant model / LLP model for the typical block, then the same for the least
favourable block. Map-unit polygon boundaries are drawn on every panel.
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
NAME = {"FLU_FP": "Floodplains", "FLU_TR": "Stream terraces", "GL_TILL": "Till and moraines", "GL_FLU": "Glaciofluvial",
        "EOL": "Eolian", "LAC": "Lacustrine and playa", "COAST": "Coastal and marine", "WET": "Depressions and wetlands", "KARST": "Karst",
        "PIED": "Piedmonts", "MTN": "Mountains", "UPL": "Erosional uplands", "TAB": "Tablelands", "VOLC": "Volcanic",
        "MASS": "Mass movement", "PLAIN": "Plains"}
PILOTS = [("IA169", "Story County, Iowa"), ("NJ037", "Sussex County, New Jersey"),
          ("FL001", "Alachua County, Florida"), ("CA794", "Joshua Tree NP, California")]
def rgb(h): return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
INK, INK2 = "#1d1d1b", "#5f5d57"

panels, present = [], set()
for code, name in PILOTS:
    A = Path(f"data/pilot/{code}"); RL = Path(f"runs/{code}_v3_llp_s{seed}"); RD = Path(f"runs/{code}_v3_dominant_s{seed}")
    meta = json.load(open(RL / "meta.json")); cls = meta["classes"]; K = len(cls)
    with rasterio.open(A / "bags.tif") as s: B = s.read(1).astype(int); res = s.res[0]
    with rasterio.open(A / "dem10.tif") as s: Z = s.read(1).astype(float)
    with rasterio.open(RL / "prob.tif") as s: PL = s.read().argmax(0)
    with rasterio.open(RD / "prob.tif") as s: PD = s.read().argmax(0)
    pct = pd.read_csv(A / "mu_group_pct_v3.csv", index_col="mukey"); bags = pd.read_csv(A / "bags.csv")
    known = pct[cls].sum(axis=1); q = pct[cls].div(known.replace(0, np.nan), axis=0).fillna(0); w = known / pct.sum(axis=1)
    nb = B.max() + 1
    Q = np.zeros((nb, K)); Q[bags.bag.values] = q.reindex(bags.mukey).fillna(0).values
    Wb = np.zeros(nb); Wb[bags.bag.values] = w.reindex(bags.mukey).fillna(0).values
    test = np.load(RL / "bag_test.npy")
    m = B > 0; n = np.bincount(B[m], minlength=nb).astype(float)
    def comp(P):
        c = np.zeros((nb, K)); np.add.at(c, (B[m], P[m]), 1); return c / np.maximum(n, 1)[:, None]
    def tvd(run):
        with rasterio.open(f"runs/{run}/prob.tif") as src: P = src.read().argmax(0)
        return 0.5 * np.abs(Q - comp(P)).sum(1)
    tl = np.mean([tvd(f"{code}_v3_llp_s{s_}") for s_ in range(3)], 0)
    td = np.mean([tvd(f"{code}_v3_dominant_s{s_}") for s_ in range(3)], 0)
    ev = test & (Wb >= 0.5) & (n > 0); ev[0] = False
    bpx = int(5000 / res); H, W = B.shape; nbx = W // bpx + 1
    rr, cc = np.nonzero(m); bb = B[rr, cc]
    cr = np.bincount(bb, rr, nb) / np.maximum(n, 1); ccn = np.bincount(bb, cc, nb) / np.maximum(n, 1)
    blk = (cr // bpx).astype(int) * nbx + (ccn // bpx).astype(int)
    df = pd.DataFrame({"blk": blk[ev], "d": (td - tl)[ev] * n[ev], "n": n[ev]}).groupby("blk").sum()
    df = df[df.n >= 0.3 * bpx * bpx]; df["gain"] = df.d / df.n
    med = df.gain.median()
    picks = [("typical", int((df.gain - med).abs().idxmin())), ("least favourable", int(df.gain.idxmin()))]
    print(code, f"{len(df)} blocks; median gain {med:.3f}; picks", [(k, b, round(df.gain[b], 3)) for k, b in picks])
    dom = Q.argmax(1); row = []
    for kind, bsel in picks:
        br, bc = divmod(bsel, nbx)
        win = (slice(br * bpx, (br + 1) * bpx), slice(bc * bpx, (bc + 1) * bpx))
        Bw = B[win]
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
        row.append((kind, float(df.gain[bsel]), [paint(ss), paint(np.where(Bw > 0, PD[win], -1)), paint(np.where(Bw > 0, PL[win], -1))]))
    panels.append((code, name, row))

plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial"],
                     "font.size": 7, "pdf.fonttype": 42})
Wmm = 190; lx = 21; pw = 25.0; gap = 1.5; cgap = 4.5; top = 14
Hmm = top + 4 * (pw + gap + 4.2) + 18
fig = plt.figure(figsize=(Wmm / 25.4, Hmm / 25.4))
COLS = ["Soil survey", "Dominant-label model", "LLP model"]
xs = [lx + j * (pw + gap) for j in range(3)] + [lx + 3 * (pw + gap) + cgap + j * (pw + gap) for j in range(3)]
for half, title in enumerate(["Typical block (median difference)", "Least favorable block for LLP"]):
    x0 = xs[3 * half]; fig.text(x0 / Wmm, 1 - (top - 7.5) / Hmm, title, fontsize=7.5, fontweight="bold", color=INK, va="bottom")
    for j in range(3):
        fig.text((xs[3 * half + j] + pw / 2) / Wmm, 1 - (top - 1.2) / Hmm, COLS[j], fontsize=7.2, color=INK, ha="center", va="bottom")
letters = iter("abcdefghijklmnopqrstuvwx")
for r, (code, name, row) in enumerate(panels):
    y = top + r * (pw + gap + 4.2)
    fig.text((lx - 2.0) / Wmm, 1 - (y + pw / 2) / Hmm, name.replace(", ", ",\n"), fontsize=6.8, color=INK, va="center", ha="right", linespacing=1.25)
    for half, (kind, g, imgs) in enumerate(row):
        fig.text(xs[3 * half] / Wmm, 1 - (y + pw + 3.4) / Hmm, f"Composition error, dominant \u2212 LLP: {g:+.3f}".replace("-", "\u2212"),
                 fontsize=6.8, color=INK2, va="bottom")
        for j, img in enumerate(imgs):
            ax = fig.add_axes([xs[3 * half + j] / Wmm, 1 - (y + pw) / Hmm, pw / Wmm, pw / Hmm])
            ax.imshow(img, interpolation="nearest"); ax.set_xticks([]); ax.set_yticks([])
            for sp in ax.spines.values(): sp.set_linewidth(0.4); sp.set_color("#b9b6ae")
            ax.text(0.03, 0.97, next(letters), transform=ax.transAxes, fontsize=7, fontweight="bold", va="top", color=INK,
                    bbox=dict(fc="white", ec="none", alpha=0.8, pad=0.8))
            if r == 3 and half == 0 and j == 0:
                n_ = img.shape[1]; px = 1000 / 10
                ax.plot([n_ - px - 20, n_ - 20], [n_ - 22, n_ - 22], color=INK, lw=1.6, solid_capstyle="butt")
                ax.text(n_ - px / 2 - 20, n_ - 34, "1 km", ha="center", va="bottom", fontsize=5.8, color=INK,
                        bbox=dict(fc="white", ec="none", alpha=0.8, pad=0.5))
order = ["FLU_FP", "FLU_TR", "GL_TILL", "GL_FLU", "EOL", "LAC", "COAST", "WET", "UPL", "TAB", "MTN", "PIED", "VOLC", "KARST", "MASS", "PLAIN"]
hand = [Patch(fc=HEX[g], ec="#9a978f" if g in ("UPL", "PLAIN") else "none", lw=0.4, label=NAME[g]) for g in order if g in present]
hand.append(Patch(fc="#ededed", ec="none", label="No labelled map unit"))
fig.legend(handles=hand, loc="lower left", bbox_to_anchor=(lx / Wmm, 0.0), ncol=5, frameon=False, fontsize=7,
           handlelength=1.2, columnspacing=1.1)
fig.savefig(stem.with_suffix(".pdf"), dpi=600)
fig.savefig(stem.with_suffix(".tiff"), dpi=600, pil_kwargs={"compression": "tiff_lzw"})
fig.savefig(stem.with_suffix(".png"), dpi=300)
