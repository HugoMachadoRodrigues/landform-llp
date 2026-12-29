"""Figure: terrain signature of the genetic groups. usage: fig_signature.py SIGNATURE_NPZ LLP_RUN_DIR OUT_STEM"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); from figstyle import *
D = np.load(sys.argv[1]); cls, bands = list(D["classes"]), list(D["bands"]); Q, HI = D["Q"], D["H"]; assert cls == CLS
C = np.load(Path(sys.argv[2]) / "confusion_pure.npy").astype(float); f1 = 2 * np.diag(C) / (C.sum(0) + C.sum(1))
order = sorted(range(16), key=lambda k: -f1[k]); W, H = 190, 168; fig = plt.figure(figsize=(W / 25.4, H / 25.4))
def axm(x, y, w, h): return fig.add_axes([x / W, 1 - (y + h) / H, w / W, h / H])
VAR = [("slope", "Slope (°)", [0, 1, 10], True), ("relief_1000m", "Relief within 1 km (m)", [1, 10, 100], True),
       ("hand", "Height above drainage (m)", [0, 1, 10, 100], True), ("tpi_3000m", "Relative position, 3 km (m)", [-100, 0, 100], False)]
tr = {True: lambda v: np.log10(np.maximum(v, 0) + .1), False: lambda v: np.arcsinh(v / 2)}
for j, (b, lab, tk, lg) in enumerate(VAR):
    v = bands.index(b); a = axm(39 + j * 38, 13, 34.5, 82); T = tr[lg]
    lo_, hi_ = T(np.nanmin(Q[:, v, 0])), T(np.nanmax(Q[:, v, 4]))
    for r in range(16):
        if r % 2 == 0: a.axhspan(r - .5, r + .5, fc="#f6f5f2", ec="none")
    a.axvline(T(D["pooled"][v, 2]), color="#a9a69d", lw=.8, ls=(0, (3, 2)))
    for r, k in enumerate(order):
        x = T(Q[k, v]); g = cls[k]; ec = INK2 if g in ("UPL", "PLAIN") else HEX[g]
        a.plot(x[[0, 4]], [r, r], color=ec if g not in ("UPL", "PLAIN") else "#a9a69d", lw=1, solid_capstyle="round")
        a.barh(r, x[3] - x[1], left=x[1], height=.62, fc=HEX[g], ec=ec, lw=.5); a.plot([x[2]] * 2, [r - .31, r + .31], color="white" if g in ("VOLC", "MTN", "WET", "LAC", "COAST") else INK, lw=1.6)
    a.set_ylim(15.5, -.5); a.set_xlim(lo_ - .08 * (hi_ - lo_), hi_ + .04 * (hi_ - lo_)); a.set_xticks([T(np.array(float(t_))) for t_ in tk]); a.set_xticklabels([str(t_).replace("-", "−") for t_ in tk]); a.set_xlabel(lab, fontsize=7.8)
    a.set_yticks(range(16)); a.set_yticklabels([NAME[cls[k]] for k in order] if j == 0 else [], fontsize=7.8, color=INK); a.tick_params(axis="y", length=0); despine(a, "bottom")
    for y in (6.5 + 1, ): pass
    if j == 0: head(a, "a", "Terrain of the area each group covers in the soil survey", "Groups ordered by how well the map recognizes them (F1, best at top). Box: middle 50% of pixels; line: 5–95%; dashed: median of all groups", dx=-1.1)
PAIRS = [("GL_TILL", "GL_FLU", "relief_1000m"), ("FLU_FP", "FLU_TR", "hand"), ("COAST", "LAC", "relief_1000m"), ("MTN", "MASS", "relief_1000m")]
LB = {"relief_1000m": "Relief within 1 km (m)", "hand": "Height above drainage (m)"}
for j, (p, s, b) in enumerate(PAIRS):
    a = axm(4 + j * 47, 122, 41, 28); v = bands.index(b); e = np.linspace(D["lo"][v], D["hi"][v], 81); x = (e[1:] + e[:-1]) / 2; hh = []
    for g in (p, s):
        y = HI[cls.index(g), v]; y = y / y.sum(); y = np.concatenate([y[:1], np.convolve(np.pad(y[1:-1], 2, "edge"), np.ones(5) / 5, "valid"), y[-1:]]); hh.append(y / y.sum())
        c = {"GL_TILL": "#6fae3a", "GL_FLU": "#4f93bd"}.get(g, HEX[g]); hh[-1] = np.where((np.arange(80) == 0) | (np.arange(80) == 79), np.nan, hh[-1]); a.fill_between(x, hh[-1], color=c, alpha=.30, lw=0); a.plot(x, hh[-1], color=c, lw=1.5, label=NAME[g])
    ov = np.minimum(*[HI[cls.index(g), v] / HI[cls.index(g), v].sum() for g in (p, s)]).sum(); print(p, s, b, "overlap", round(ov, 3))
    a.set_ylim(0, max(map(np.nanmax, hh)) * 1.62); a.set_yticks([]); despine(a, "bottom"); a.set_xticks([np.log10(t_ + .1) for t_ in (1, 10, 100, 1000)]); a.set_xticklabels(["1", "10", "100", "1000"]); a.set_xlim(max(e[0], -1), e[-1])
    a.set_xlabel(LB[b], fontsize=7.5); a.legend(loc="upper left", bbox_to_anchor=(-.03, 1.05), frameon=False, fontsize=7.2, handlelength=1.1, labelspacing=.25, borderpad=0); a.text(1, .97, f"{100 * ov:.0f}%", transform=a.transAxes, ha="right", va="top", fontsize=10.5, fontweight="bold"); a.text(1, .78, "overlap", transform=a.transAxes, ha="right", va="top", fontsize=7, color=INK2)
    if j == 0: head(a, "b", "Groups that share a form", "Distribution of one variable in pairs of groups; overlap: area common to the two curves")
save(fig, sys.argv[3])
