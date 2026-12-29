"""Row-normalized confusion matrix of the CONUS LLP model on near-pure held-out polygons.

usage: fig_confusion.py RUN_DIR OUT_STEM
Reads RUN_DIR/confusion_pure.npy and RUN_DIR/meta.json (written by eval_conus.py); writes OUT_STEM.{pdf,png,tiff}.
"""
import json, sys
from pathlib import Path
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

run, stem = Path(sys.argv[1]), Path(sys.argv[2])
C = np.load(run / "confusion_pure.npy").astype(float); cls = json.load(open(run / "meta.json"))["classes"]
ORDER = ["UPL", "MTN", "TAB", "PIED", "GL_TILL", "GL_FLU", "FLU_FP", "FLU_TR", "LAC", "WET", "COAST", "EOL", "PLAIN", "VOLC", "MASS", "KARST"]
NAMES = {"UPL": "Erosional uplands", "MTN": "Mountains", "GL_TILL": "Till and moraines", "FLU_FP": "Floodplains", "PIED": "Piedmonts",
         "FLU_TR": "Stream terraces", "TAB": "Tablelands", "COAST": "Coastal and marine", "WET": "Depressions, wetlands", "EOL": "Eolian",
         "LAC": "Lacustrine, playa", "GL_FLU": "Glaciofluvial", "PLAIN": "Plains (undiff.)", "VOLC": "Volcanic", "MASS": "Mass movement", "KARST": "Karst"}
ix = [cls.index(g) for g in ORDER]; C = C[np.ix_(ix, ix)]
R = 100 * C / C.sum(1, keepdims=True); share = 100 * C.sum(1) / C.sum()
sys.path.insert(0, str(Path(__file__).parent)); from figstyle import HEX, INK, INK2
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial"], "font.size": 8, "pdf.fonttype": 42})
cm = LinearSegmentedColormap.from_list("b", ["#ffffff", "#cfe0f5", "#7fb0e6", "#2a78d6", "#123f78"])
fig, ax = plt.subplots(figsize=(7.2, 6.1)); n = len(ORDER)
ax.pcolormesh(np.arange(n + 1) - .5, np.arange(n + 1) - .5, R, cmap=cm, vmin=0, vmax=85, edgecolors="white", linewidth=1.2)
for i in range(n):
    for j in range(n):
        if R[i, j] >= 1.5: ax.text(j, i, f"{R[i, j]:.0f}", ha="center", va="center", fontsize=7.5, color="white" if R[i, j] > 45 else INK, fontweight="bold" if i == j else "normal")
    ax.add_patch(plt.Rectangle((i - .5, i - .5), 1, 1, fill=False, ec=INK2, lw=.8, clip_on=False))
    ax.add_patch(plt.Rectangle((-1.02, i - .32), .36, .64, fc=HEX[ORDER[i]], ec="#9a978f" if ORDER[i] in ("UPL", "PLAIN") else "none", lw=.5, clip_on=False))
    ax.add_patch(plt.Rectangle((i - .32, n - .36), .64, .36, fc=HEX[ORDER[i]], ec="#9a978f" if ORDER[i] in ("UPL", "PLAIN") else "none", lw=.5, clip_on=False))
    ax.text(n - .3, i, f"{share[i]:.1f}" if share[i] >= .1 else f"{share[i]:.2f}", va="center", ha="left", fontsize=7.5, color=INK2)
ax.text(n - .3, -.75, "Area (%)", fontsize=7.5, color=INK2, va="bottom")
ax.set_xlim(-.5, n - .5); ax.set_ylim(n - .5, -.5); ax.set_xticks(range(n)); ax.set_yticks(range(n))
ax.set_xticklabels([NAMES[g] for g in ORDER], rotation=45, ha="right", rotation_mode="anchor", color=INK); ax.set_yticklabels([NAMES[g] for g in ORDER], color=INK)
ax.set_xlabel("Predicted group", color=INK); ax.set_ylabel("Survey group (dominant, near-pure polygons)", color=INK)
ax.tick_params(length=0, pad=13)
for s in ax.spines.values(): s.set_visible(False)
fig.subplots_adjust(left=.235, right=.92, top=.95, bottom=.215)
fig.savefig(stem.with_suffix(".pdf")); fig.savefig(stem.with_suffix(".png"), dpi=300); fig.savefig(stem.with_suffix(".tiff"), dpi=600, pil_kwargs={"compression": "tiff_lzw"})
