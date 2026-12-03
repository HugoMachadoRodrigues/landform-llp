"""Figure (print): the 17 genetic landform groups - share of described CONUS SSURGO area (v3, with v1 marked)
and the number of SSURGO landform terms harmonized into each group.

usage: fig_legend_groups.py OUT_STEM
Reads data/legend/conus_group_area.csv and data/legend/landform_crosswalk.csv. Writes OUT_STEM.{pdf,tiff,png}.
"""
import sys
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.lines import Line2D

stem = Path(sys.argv[1])
area = pd.read_csv("data/legend/conus_group_area.csv", index_col=0)
terms = pd.read_csv("data/legend/landform_crosswalk.csv").groupby("group").landform_term.nunique()
assert terms.sum() == 394

HEX = {"COAST": "#1f78b4", "EOL": "#e6c86e", "FLU_FP": "#33a02c", "FLU_TR": "#66c2a5", "GL_FLU": "#a6cee3",
       "GL_TILL": "#b2df8a", "KARST": "#c51b7d", "LAC": "#6a3d9a", "MASS": "#e31a1c", "MTN": "#7f3b08",
       "PIED": "#fdae61", "PLAIN": "#f6e8c3", "TAB": "#bf812d", "UPL": "#d9d9d9", "VOLC": "#000000", "WET": "#01665e",
       "UNK": "#ffffff", "OTHER": "#ffffff"}                         # same colours as the CONUS map
NAME = {"FLU_FP": "Floodplains and drainageways", "FLU_TR": "Stream terraces", "GL_TILL": "Till plains and moraines",
        "GL_FLU": "Outwash and ice-contact", "EOL": "Eolian: dunes, loess", "LAC": "Lacustrine and playa",
        "COAST": "Coastal and marine", "WET": "Depressions and wetlands", "KARST": "Karst", "PIED": "Piedmonts: fans, pediments",
        "MTN": "Mountains", "UPL": "Erosional uplands", "TAB": "Tablelands and scarps", "VOLC": "Volcanic",
        "MASS": "Mass movement", "PLAIN": "Plains (undifferentiated)",
        "OTHER": "Unmatched and anthropogenic", "UNK": "No landform described"}
groups = list(area.drop(["UNK", "OTHER"]).sort_values("v3", ascending=False).index) + ["OTHER", "UNK"]
y = {g: i + (0.6 if g in ("OTHER", "UNK") else 0) for i, g in enumerate(groups)}   # small gap before the two residual rows

INK, INK2, GRID, EDGE = "#1d1d1b", "#5f5d57", "#e4e3df", "#9a978f"
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial"],
                     "font.size": 7, "pdf.fonttype": 42, "axes.linewidth": 0.6})
fig, (a, b) = plt.subplots(1, 2, figsize=(190 / 25.4, 98 / 25.4), sharey=True,
                           gridspec_kw={"width_ratios": [2.3, 1], "wspace": 0.08})
H = 0.68
for g in groups:
    v1, v2 = area.loc[g, "v1"], area.loc[g, "v3"]; yy = y[g]
    light = g in ("UPL", "PLAIN", "UNK", "OTHER")
    a.barh(yy, v2, height=H, color=HEX[g], edgecolor=EDGE if light else "none", linewidth=0.5,
           hatch="////" if g == "UNK" else None)
    if abs(v1 - v2) >= 0.05:
        a.plot([v1, v1], [yy - H / 2 - 0.08, yy + H / 2 + 0.08], color=INK, lw=1.1, solid_capstyle="butt")
    d = v2 - v1
    lab = f"{v2:.2f}" if v2 < 1 else f"{v2:.1f}"
    t = a.annotate(lab, (max(v1, v2), yy), xytext=(3, 0), textcoords="offset points", va="center", ha="left",
                   fontsize=7, color=INK)
    if abs(d) >= 0.1:
        a.annotate(f"({d:+.1f})".replace("-", "−"), xy=(1, 0.5), xycoords=t, xytext=(2.5, 0),
                   textcoords="offset points", va="center", ha="left", fontsize=6.5, color=INK2)
    if g in terms.index:
        b.barh(yy, terms[g], height=H, color="#8c8a83")
        b.text(terms[g] + 1.2, yy, f"{terms[g]}", va="center", ha="left", fontsize=7, color=INK)

a.set_yticks([y[g] for g in groups]); a.set_yticklabels([f"{NAME[g]} ({g})" for g in groups], color=INK)
a.invert_yaxis(); a.tick_params(axis="y", length=0)
a.set_xlim(0, 36); a.set_xlabel("Share of described CONUS SSURGO area (%)", color=INK)
b.set_xlim(0, 86); b.set_xlabel("SSURGO landform terms in the group", color=INK)
for ax in (a, b):
    ax.grid(axis="x", color=GRID, lw=0.6); ax.set_axisbelow(True)
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(INK2); ax.tick_params(axis="x", colors=INK2, width=0.6); ax.tick_params(axis="y", length=0)
fig.text(0.008, 0.965, "a", transform=fig.transFigure, fontsize=10, fontweight="bold", ha="right", color=INK)
b.text(-0.04, 1.04, "b", transform=b.transAxes, fontsize=10, fontweight="bold", ha="right", color=INK)
key = [Rectangle((0, 0), 1, 1, fc="#8c8a83", ec="none", label="v3, hierarchy and landscape rules (used)"),
       Line2D([], [], color=INK, ls="none", marker="|", markersize=8, markeredgewidth=1.1, label="v1, landform term only")]
a.legend(handles=key, loc="lower right", frameon=False, fontsize=7, handlelength=1.2)
fig.subplots_adjust(left=0.27, right=0.985, top=0.94, bottom=0.11)

fig.savefig(stem.with_suffix(".pdf"))
fig.savefig(stem.with_suffix(".tiff"), dpi=600, pil_kwargs={"compression": "tiff_lzw"})
fig.savefig(stem.with_suffix(".png"), dpi=300)
print("rows:", groups)
