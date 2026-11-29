"""Score the demo models against the hidden truth and draw the demo figure.

usage: python examples/synthetic/report.py DEMO_DIR [FIG_PATH]

Composition (what any survey-based evaluation can measure) and placement (what only a known truth can measure) are
reported side by side, on held-out polygons of the map units that mix two or more landforms:
  tvd_mixed   : total variation distance between the map-unit composition and the predicted composition (lower = better)
  acc_truth   : pixel accuracy against the true landform (higher = better)
  auc_<group> : how well the model's probability for a minor landform ranks its true pixels (0.5 = random placement)
Writes DEMO_DIR/placement.csv and the figure (default docs/img/synthetic_demo.png).
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd, rasterio
from sklearn.metrics import roc_auc_score
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch

d = Path(sys.argv[1]); fig_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("docs/img/synthetic_demo.png")
truth_cls = json.load(open(d / "truth_classes.json"))["classes"]
with rasterio.open(d / "truth.tif") as s: T = s.read(1)
with rasterio.open(d / "bags.tif") as s: B = s.read(1).astype(int)
with rasterio.open(d / "dem10.tif") as s: Z = s.read(1)
bags = pd.read_csv(d / "bags.csv"); pct = pd.read_csv(d / "mu_group_pct_v3.csv", index_col="mukey")
runs = {m: d / "runs" / m for m in ["dominant", "dsmart", "llp"] if (d / "runs" / m / "prob.tif").exists()}
meta = json.load(open(runs["llp"] / "meta.json")); cls = meta["classes"]
test = np.load(runs["llp"] / "bag_test.npy")
mu_of = np.zeros(B.max() + 1, int); mu_of[bags.bag.values] = bags.mukey.values
q = pct[cls].div(pct[cls].sum(axis=1), axis=0)
mixed_mu = q.index[np.sort(q.values, 1)[:, -2] >= 0.15]
sel = test[B] & np.isin(mu_of[B], mixed_mu) & (B > 0)
t_ = np.array([cls.index(c) for c in truth_cls])[T]                    # truth in model class order
rows = []
for m, r in runs.items():
    with rasterio.open(r / "prob.tif") as s: P = s.read()
    hard = P.argmax(0)
    nb = B.max() + 1; b = B[sel]; n = np.bincount(b, minlength=nb).astype(float)
    comp = np.stack([np.bincount(b, (hard[sel] == k).astype(float), nb) for k in range(len(cls))], 1) / np.maximum(n, 1)[:, None]
    Q = q.reindex(mu_of).fillna(0).values; ub = np.nonzero(n)[0]
    tvd = np.average(0.5 * np.abs(comp[ub] - Q[ub]).sum(1), weights=n[ub])
    row = dict(method=m, tvd_mixed=tvd, acc_truth=(hard[sel] == t_[sel]).mean())
    for g in ["WET", "FLU_TR"]:
        k = cls.index(g); y = (t_[sel] == k)
        if y.any() and (~y).any(): row[f"auc_{g}"] = roc_auc_score(y, P[k][sel])
    rows.append(row)
res = pd.DataFrame(rows).round(3); res.to_csv(d / "placement.csv", index=False)
print(f"held-out pixels in mixed map units: {sel.sum()}"); print(res.to_string(index=False))

# ---- figure ----
HEX = {"GL_TILL": "#b2df8a", "WET": "#01665e", "FLU_FP": "#33a02c", "FLU_TR": "#66c2a5", "UPL": "#d9d9d9"}
cmap = ListedColormap([HEX[c] for c in cls]); NAME = {"GL_TILL": "Till plain", "WET": "Depressions", "FLU_FP": "Floodplain",
                                                       "FLU_TR": "Terraces", "UPL": "Hills"}
gy, gx = np.gradient(Z, 10.0); sl = np.arctan(np.hypot(gx, gy) * 3); asp = np.arctan2(-gx, gy)
hs = np.clip(0.64 * np.cos(sl) + 0.77 * np.sin(sl) * np.cos(np.radians(315) - asp), 0, 1)
edge = (np.abs(np.diff(B, axis=0, prepend=B[:1])) + np.abs(np.diff(B, axis=1, prepend=B[:, :1]))) > 0
def paint(C):
    img = cmap(C)[..., :3] * (0.6 + 0.4 * hs[..., None]); img[edge] *= 0.45; return img
dom = q.values.argmax(1); mu_dom = pd.Series(dom, index=q.index).reindex(mu_of).fillna(0).astype(int).values
panels = [("Terrain (synthetic DEM)", np.dstack([hs] * 3)), ("Hidden truth", paint(t_)), ("Map unit: dominant group", paint(mu_dom[B]))]
for m in runs:
    with rasterio.open(runs[m] / "prob.tif") as s: panels.append(({"llp": "LLP U-Net", "dominant": "Dominant-label U-Net", "dsmart": "DSMART"}[m], paint(s.read().argmax(0))))
plt.rcParams.update({"font.family": "sans-serif", "font.size": 8})
fig, axs = plt.subplots(1, len(panels), figsize=(2.3 * len(panels), 2.75))
for ax, (title, img) in zip(axs, panels):
    ax.imshow(img); ax.set_title(title, fontsize=8, loc="left"); ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values(): sp.set_linewidth(0.4)
fig.legend(handles=[Patch(fc=HEX[c], label=NAME[c]) for c in cls], loc="lower center", ncol=5, frameon=False, fontsize=7.5)
fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.14, wspace=0.05)
fig_path.parent.mkdir(parents=True, exist_ok=True); fig.savefig(fig_path, dpi=200); print("figure:", fig_path)
