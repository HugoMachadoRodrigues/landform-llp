"""Figure: precision, recall and F1 per group on near-pure held-out polygons. usage: fig_recognition.py RUNS_DIR OUT_STEM"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); from figstyle import *
C = {k: np.load(Path(sys.argv[1]) / k / "confusion_pure.npy").astype(float) for k in ("llp", "dominant")}
def prf(c):
    tp = np.diag(c); r = tp / c.sum(1); p = np.divide(tp, c.sum(0), out=np.zeros(16), where=c.sum(0) > 0); return p, r, 2 * tp / (c.sum(0) + c.sum(1))
(pl, rl, fl), (_, _, fd) = prf(C["llp"]), prf(C["dominant"]); area = 100 * C["llp"].sum(1) / C["llp"].sum(); rare = C["llp"].sum(0) / C["llp"].sum() < 5e-4
W, H = 190, 98; fig = plt.figure(figsize=(W / 25.4, H / 25.4))
def axm(x, y, w, h): return fig.add_axes([x / W, 1 - (y + h) / H, w / W, h / H])
a = axm(12, 14, 76, 72); g = np.linspace(.001, 1, 400); R_, P_ = np.meshgrid(g, g); F = 2 * R_ * P_ / (R_ + P_)
cs = a.contour(R_, P_, F, levels=[.2, .4, .6, .8], colors="#cfccc4", linewidths=.8)
for v in (.2, .4, .6, .8): p = .965; r = v * p / (2 * p - v); a.text(r, .975, f"F1 {v:.1f}", fontsize=6.8, color=INK2, ha="center", va="top", bbox=dict(fc="white", ec="none", pad=.6))
OFF = {"UPL": (4, 21, "center"), "MTN": (-11, 6, "right"), "GL_TILL": (-9, -3, "right"), "FLU_FP": (9, -3, "left"), "COAST": (7, -1, "left"), "PIED": (-1, -12, "center"), "EOL": (-7, 4, "right"), "TAB": (-5, -7, "right"), "LAC": (-5, 7, "right"), "WET": (7, -4, "left"), "GL_FLU": (6, 2, "left"), "FLU_TR": (-2, -12, "center")}
for k in np.argsort(-area):
    if rare[k]: continue
    n = CLS[k]; a.scatter(rl[k], pl[k], s=26 + 11 * area[k], fc=HEX[n], ec="white" if n != "UPL" else "#8a8880", lw=.9, zorder=3); dx, dy, ha = OFF[n]
    a.annotate(NAME[n].replace("Depressions and wetlands", "Depressions, wetlands"), (rl[k], pl[k]), xytext=(dx, dy), textcoords="offset points", ha=ha, va="center", fontsize=7.3, zorder=4)
a.set_xlim(0, 1); a.set_ylim(0, 1); a.set_xlabel("Recall: share of the survey area that is mapped"); a.set_ylabel("Precision: share of the mapped area that is right"); despine(a, "left", "bottom"); a.set_xticks(np.arange(0, 1.1, .2)); a.set_yticks(np.arange(0, 1.1, .2))
head(a, "a", "Recall and precision of the LLP map", "Point size: area evaluated; gray lines: equal F1")
b = axm(128, 14, 50, 72); o = [k for k in np.argsort(-fl) if not rare[k]]
for i, k in enumerate(o):
    b.plot([fl[k], fd[k]], [i, i], color="#c9c6be", lw=2.2, zorder=1); b.scatter(fd[k], i, s=30, marker="s", color=DOM, zorder=3, ec="white", lw=.6); b.scatter(fl[k], i, s=36, color=LLP, zorder=3, ec="white", lw=.6)
    d = fl[k] - fd[k]; b.text(.94, i, f"{d:+.2f}".replace("-", "−"), va="center", ha="right", fontsize=7.3, color=INK if d > 0 else INK2, fontweight="bold" if d > 0 else "normal")
b.set_ylim(len(o) - .4, -.6); b.set_xlim(.17, .95); b.set_yticks(range(len(o))); b.set_yticklabels([NAME[CLS[k]] for k in o], fontsize=7.8, color=INK); b.tick_params(axis="y", length=0); b.set_xlabel("F1"); b.grid(axis="x", color=GRID, lw=.5); despine(b, "bottom"); b.set_xticks([.2, .4, .6, .8])
head(b, "b", "F1 of the two models", "Right: LLP minus dominant-label", dx=-.66)
b.scatter([], [], s=36, color=LLP, label="LLP"); b.scatter([], [], s=30, marker="s", color=DOM, label="Dominant-label"); b.legend(loc="lower right", bbox_to_anchor=(.88, .0), frameon=False, fontsize=7.3, handletextpad=.2)
print({CLS[k]: (round(pl[k], 2), round(rl[k], 2), round(fl[k], 2), round(fd[k], 2)) for k in o}); save(fig, sys.argv[2])
