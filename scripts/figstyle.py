"""Shared colors, names and helpers of the manuscript figures."""
from pathlib import Path
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HEX = {"COAST": "#1f78b4", "EOL": "#e6c86e", "FLU_FP": "#33a02c", "FLU_TR": "#66c2a5", "GL_FLU": "#a6cee3", "GL_TILL": "#b2df8a",
       "KARST": "#c51b7d", "LAC": "#6a3d9a", "MASS": "#e31a1c", "MTN": "#7f3b08", "PIED": "#fdae61", "PLAIN": "#f6e8c3",
       "TAB": "#bf812d", "UPL": "#d9d9d9", "VOLC": "#000000", "WET": "#01665e"}
NAME = {"UPL": "Erosional uplands", "MTN": "Mountains", "GL_TILL": "Till and moraines", "FLU_FP": "Floodplains", "PIED": "Piedmonts",
        "FLU_TR": "Stream terraces", "TAB": "Tablelands", "COAST": "Coastal and marine", "WET": "Depressions and wetlands", "EOL": "Eolian",
        "LAC": "Lacustrine and playa", "GL_FLU": "Glaciofluvial", "PLAIN": "Plains (undiff.)", "VOLC": "Volcanic", "MASS": "Mass movement", "KARST": "Karst"}
CLS = ["COAST", "EOL", "FLU_FP", "FLU_TR", "GL_FLU", "GL_TILL", "KARST", "LAC", "MASS", "MTN", "PIED", "PLAIN", "TAB", "UPL", "VOLC", "WET"]
PROCESS = ["FLU_FP", "FLU_TR", "GL_TILL", "GL_FLU", "LAC", "WET", "COAST", "EOL", "UPL", "TAB", "MTN", "PIED", "VOLC", "KARST", "MASS", "PLAIN"]
INK, INK2, GRID = "#1d1d1b", "#5f5d57", "#e4e2dc"
LLP, DOM, DSM = "#2a78d6", "#eb6834", "#6b6a64"                          # model colors; markers differ as well (o, s, ^)
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial"], "font.size": 8,
                     "pdf.fonttype": 42, "axes.edgecolor": "#8a8880", "axes.linewidth": 0.6, "xtick.color": INK2, "ytick.color": INK2,
                     "xtick.major.width": 0.5, "ytick.major.width": 0.5, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
                     "axes.labelcolor": INK, "text.color": INK, "axes.axisbelow": True})
def rgb(h): return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
LUT = np.vstack([[1, 1, 1]] + [rgb(HEX[c]) for c in CLS])                 # class raster value -> color; 0 = no data
def edge(g): return "#9a978f" if g in ("UPL", "PLAIN") else "none"
def hillshade(z, res, exag=2.5, az=315, alt=40):
    gy, gx = np.gradient(z, res); sl = np.arctan(np.hypot(gx, gy) * exag); asp = np.arctan2(-gx, gy); a = np.radians(alt)
    return np.clip(np.sin(a) * np.cos(sl) + np.cos(a) * np.sin(sl) * np.cos(np.radians(az) - asp), 0, 1)
def despine(ax, *keep):
    for k, s in ax.spines.items(): s.set_visible(k in keep)
def head(ax, letter, title, sub=None, dx=0.0, pad=4):
    """Bold panel letter + title (+ gray second line) above the axes."""
    y = pad + (10.5 if sub else 0)
    ax.annotate(letter, (dx, 1), xycoords="axes fraction", xytext=(0, y), textcoords="offset points", fontsize=10, fontweight="bold", va="bottom")
    ax.annotate(title, (dx, 1), xycoords="axes fraction", xytext=(11, y), textcoords="offset points", fontsize=8.5, fontweight="medium", va="bottom")
    if sub: ax.annotate(sub, (dx, 1), xycoords="axes fraction", xytext=(11, pad), textcoords="offset points", fontsize=7.3, color=INK2, va="bottom")
def save(fig, stem):
    stem = Path(stem); stem.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(stem.with_suffix(".pdf"), dpi=600); fig.savefig(stem.with_suffix(".png"), dpi=300)
    fig.savefig(stem.with_suffix(".tiff"), dpi=600, pil_kwargs={"compression": "tiff_lzw"}); plt.close(fig); print("wrote", stem)
