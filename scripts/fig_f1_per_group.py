"""Figure 1 (static, print): F1 per group on pure held-out polygons across CONUS, LLP vs dominant.

usage: fig_f1_per_group.py RESULTS_DIR OUT_STEM
Reads RESULTS_DIR/eval_conus_{llp,dominant}.json, writes OUT_STEM.{pdf,tiff,png}.
Groups with F1 <= 0.011 for both models are left out (named in the footnote).
"""
import json, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

res, stem = Path(sys.argv[1]), Path(sys.argv[2])
f = {m: json.load(open(res / f"eval_conus_{m}.json"))["f1_per_class"] for m in ["llp", "dominant"]}
NAMES = {"UPL": "Erosional uplands", "MTN": "Mountains", "GL_TILL": "Till and moraines", "FLU_FP": "Floodplains",
         "PIED": "Piedmonts", "FLU_TR": "Stream terraces", "TAB": "Tablelands", "COAST": "Coastal and marine",
         "WET": "Depressions and wetlands", "EOL": "Eolian", "LAC": "Lacustrine and playa",
         "GL_FLU": "Glaciofluvial", "PLAIN": "Plains (undiff.)", "VOLC": "Volcanic", "MASS": "Mass movement",
         "KARST": "Karst"}
drop = sorted(g for g in f["llp"] if max(f["llp"][g], f["dominant"][g]) <= 0.011)
groups = [g for g in f["llp"] if g not in drop]
groups.sort(key=lambda g: f["llp"][g] - f["dominant"][g])          # largest LLP gain ends up on top

BLUE, ORANGE = "#2a78d6", "#eb6834"                                 # validated categorical slots 1-2
INK, INK2, GRID = "#1f1f1e", "#5f5e58", "#e4e3df"
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
                     "font.size": 8, "axes.linewidth": 0.6, "pdf.fonttype": 42})

fig, ax = plt.subplots(figsize=(140 / 25.4, 92 / 25.4))
for i, g in enumerate(groups):
    a, b = f["llp"][g], f["dominant"][g]
    ax.plot([a, b], [i, i], color="#b9b8b1", lw=1.2, zorder=1, solid_capstyle="round")
    ax.scatter(b, i, s=26, marker="s", color=ORANGE, edgecolor="white", linewidth=0.8, zorder=3)
    ax.scatter(a, i, s=30, marker="o", color=BLUE, edgecolor="white", linewidth=0.8, zorder=4)
    d = a - b
    ax.text(1.02, i, f"{d:+.3f}".replace("-", "\u2212"), va="center", ha="left", fontsize=7.5, color=INK if d > 0 else INK2,
            fontweight="bold" if d > 0 else "normal", transform=ax.get_yaxis_transform())

ax.set_yticks(range(len(groups)))
ax.set_yticklabels([f"{NAMES[g]} ({g})" for g in groups], color=INK)
ax.set_xlim(0, 0.8); ax.set_ylim(-0.6, len(groups) - 0.4)
ax.set_xlabel("F1 on pure held-out polygons", color=INK)
ax.grid(axis="x", color=GRID, lw=0.6); ax.set_axisbelow(True)
for s in ["top", "right", "left"]: ax.spines[s].set_visible(False)
ax.spines["bottom"].set_color(INK2); ax.tick_params(axis="y", length=0); ax.tick_params(axis="x", colors=INK2, width=0.6)
ax.text(1.02, len(groups) - 0.45, "LLP − dom.", ha="left", va="bottom", fontsize=7.5, color=INK2,
        transform=ax.get_yaxis_transform())
leg = [Line2D([], [], marker="o", ls="", color=BLUE, markeredgecolor="white", markersize=6, label="LLP"),
       Line2D([], [], marker="s", ls="", color=ORANGE, markeredgecolor="white", markersize=5.5, label="Dominant label")]
ax.legend(handles=leg, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=7.5, handletextpad=0.3, columnspacing=1.5, borderaxespad=0.2)
fig.text(0.01, 0.01, f"Not shown (F1 ≤ 0.011 for both models): {', '.join(drop)}.", fontsize=6.5, color=INK2)
fig.subplots_adjust(left=0.33, right=0.87, top=0.91, bottom=0.15)

fig.savefig(stem.with_suffix(".pdf"))
fig.savefig(stem.with_suffix(".tiff"), dpi=600, pil_kwargs={"compression": "tiff_lzw"})
fig.savefig(stem.with_suffix(".png"), dpi=300)
print("groups:", groups, "dropped:", drop)
