"""'LLP in one picture': one held-out polygon of the synthetic demo, what the label says, what each model predicts.

usage: python examples/synthetic/concept_figure.py DEMO_DIR [FIG_PATH]
Picks the held-out polygon of the till-plain map unit (75 % till plain, 25 % depressions) with the most true depression
pixels and draws: the map-unit label, the dominant-label prediction, the LLP prediction, and the bag means that the
LLP loss compares with the label.
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd, rasterio
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

d = Path(sys.argv[1]); fig_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("docs/img/llp_concept.png")
with rasterio.open(d / "bags.tif") as s: B = s.read(1).astype(int)
with rasterio.open(d / "truth.tif") as s: T = s.read(1)
with rasterio.open(d / "dem10.tif") as s: Z = s.read(1)
bags = pd.read_csv(d / "bags.csv"); pct = pd.read_csv(d / "mu_group_pct_v3.csv", index_col="mukey")
meta = json.load(open(d / "runs/llp/meta.json")); cls = meta["classes"]; kW, kT = cls.index("WET"), cls.index("GL_TILL")
test = np.load(d / "runs/llp/bag_test.npy")
P = {}
for m in ("dominant", "llp"):
    with rasterio.open(d / "runs" / m / "prob.tif") as s: P[m] = s.read()
mu = bags.set_index("bag").mukey
H, W = B.shape
def interior(b):
    r, c = np.nonzero(B == b); return r.min() > 15 and c.min() > 15 and r.max() < H - 16 and c.max() < W - 16
cand = [b for b in bags.bag if test[b] and mu[b] == 9001 and interior(b)] or [b for b in bags.bag if test[b] and mu[b] == 9001]
b = max(cand, key=lambda b: ((B == b) & (T == 1)).sum())
rr, cc = np.nonzero(B == b); pad = 12
win = (slice(max(rr.min() - pad, 0), rr.max() + pad), slice(max(cc.min() - pad, 0), cc.max() + pad))
m = B[win] == b; q = pct.loc[9001, cls] / pct.loc[9001, cls].sum()
gy, gx = np.gradient(Z[win], 10.0); sl = np.arctan(np.hypot(gx, gy) * 8); asp = np.arctan2(-gx, gy)
hs = np.clip(0.64 * np.cos(sl) + 0.77 * np.sin(sl) * np.cos(np.radians(315) - asp), 0, 1)

plt.rcParams.update({"font.family": "sans-serif", "font.size": 8.5})
fig = plt.figure(figsize=(11, 3.1)); gs = fig.add_gridspec(1, 4, width_ratios=[1, 1, 1, 1.25], wspace=0.12)
def show(ax, img, title, cmap=None):
    ax.imshow(img, cmap=cmap, vmin=0, vmax=1); ax.contour(m, [0.5], colors="#1d1d1b", linewidths=1.2)
    ax.contour(m & (T[win] == 1), [0.5], colors="#eb6834", linewidths=0.9, linestyles="--")   # true depressions
    ax.set_title(title, loc="left", fontsize=8.5); ax.set_xticks([]); ax.set_yticks([])
ax = fig.add_subplot(gs[0]); show(ax, hs, "a  One polygon; the survey says\n    75 % till plain, 25 % depressions", "gray")
ax = fig.add_subplot(gs[1]); show(ax, np.where(m, P["dominant"][kW][win], np.nan), "b  Dominant-label U-Net:\n    P(depression)", "Blues")
ax = fig.add_subplot(gs[2]); show(ax, np.where(m, P["llp"][kW][win], np.nan), "c  LLP U-Net:\n    P(depression)", "Blues")
ax = fig.add_subplot(gs[3])
x = np.arange(2); wdt = 0.26
vals = {"Survey label q": [q["GL_TILL"], q["WET"]],
        "Dominant: mean p": [P["dominant"][kT][win][m].mean(), P["dominant"][kW][win][m].mean()],
        "LLP: mean p": [P["llp"][kT][win][m].mean(), P["llp"][kW][win][m].mean()]}
for i, (lab, v) in enumerate(vals.items()):
    ax.bar(x + (i - 1) * wdt, v, wdt, label=lab, color=["#5f5d57", "#eb6834", "#2a78d6"][i])
    for xi, vi in zip(x + (i - 1) * wdt, v): ax.text(xi, vi + 0.02, f"{vi:.2f}", ha="center", fontsize=7)
ax.set_xticks(x, ["Till plain", "Depressions"]); ax.set_ylim(0, 1.1); ax.spines[["top", "right"]].set_visible(False)
ax.set_title("d  The LLP loss compares the polygon's mean\n    prediction with q (KL divergence)", loc="left", fontsize=8.5)
ax.legend(frameon=False, fontsize=7.5, loc="upper right")
fig.text(0.01, 0.02, "Black line: polygon boundary.  Dashed orange: true depressions (known only in the synthetic example).", fontsize=7.5, color="#5f5d57")
fig.subplots_adjust(left=0.01, right=0.99, top=0.8, bottom=0.12)
fig_path.parent.mkdir(parents=True, exist_ok=True); fig.savefig(fig_path, dpi=200); print("figure:", fig_path, "bag", b)
