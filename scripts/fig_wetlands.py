"""Figure: amount and place of depressions and wetlands in the pilots, against the NWI.
usage: fig_wetlands.py METHODS_CSV NWI_WITHIN_CSV OUT_STEM
Map: the held-out 5 km block of FL001 with the most NWI wetland inside the evaluated polygons (rule, not choice); polygons as in validate_nwi_within.py."""
import json, sys
from pathlib import Path
import pandas as pd, rasterio
from scipy import ndimage as ndi
from matplotlib.colors import LinearSegmentedColormap
sys.path.insert(0, str(Path(__file__).parent)); from figstyle import *
A = "FL001"; aoi = Path("data/pilot") / A; rd = lambda p, b=1: rasterio.open(p).read(b)
B = rd(aoi / "bags.tif").astype("int64"); N = rd(f"data/nwi/{A}/nwi_10m.tif"); Z = rd(aoi / "dem10.tif").astype(float)
ref = Path(f"runs/{A}_v3_llp_s0"); meta = json.load(open(ref / "meta.json")); cls = meta["classes"]; kw = cls.index("WET")
pct = pd.read_csv(aoi / meta["args"]["pct"], index_col="mukey"); bags = pd.read_csv(aoi / "bags.csv"); kn = pct[cls].sum(axis=1); q = pct[cls].div(kn.replace(0, np.nan), axis=0).fillna(0); w = (kn / pct.sum(axis=1)).fillna(0)
nb = B.max() + 1; qw = np.zeros(nb); qw[bags.bag.values] = q.reindex(bags.mukey)["WET"].fillna(0).values; Wb = np.zeros(nb); Wb[bags.bag.values] = w.reindex(bags.mukey).fillna(0).values
sel = np.load(ref / "bag_test.npy") & (Wb >= .5) & (qw > 0) & (qw < .5); sel[0] = False
m = sel[B] & np.isin(N, [0, 1, 2]); n1 = np.bincount(B[m], np.isin(N[m], [1, 2]), nb); nn = np.bincount(B[m], minlength=nb); both = (n1 > 0) & (n1 < nn); M = m & both[B]
S = 500; H0, W0 = B.shape; NW = M & np.isin(N, [1, 2]); best = max(((NW[i:i + S, j:j + S].sum(), i, j) for i in range(0, H0 - S // 2, S) for j in range(0, W0 - S // 2, S))); print("block", best, "of", NW.sum())
wn = (slice(best[1], best[1] + S), slice(best[2], best[2] + S)); b, mm = B[wn], M[wn]; nw = np.isin(N[wn], [1, 2])
def topk(run):                                                             # each model places the wetland area the survey states, per polygon
    p = np.mean([rd(f"runs/{A}_v3_{run}_s{s}/prob.tif", kw + 1) for s in range(1)], 0); o = np.zeros(B.shape, bool)
    for g in np.unique(b[mm]):
        r, c = np.nonzero(M & (B == g)); k = max(int(round(qw[g] * len(r))), 1); s = np.argsort(-p[r, c], kind="stable")[:k]; o[r[s], c[s]] = True
    return o[wn]
K = {k: topk(k) for k in ("dominant", "llp")}; hit = {k: (K[k] & nw).sum() / K[k].sum() for k in K}; print("hits in block", hit, "wet share", nw[mm].mean(), "polygons", len(np.unique(b[mm])))
hs = hillshade(Z[wn], 10, 5); edg = ndi.maximum_filter(b, 3) != ndi.minimum_filter(b, 3); W, H = 190, 137; fig = plt.figure(figsize=(W / 25.4, H / 25.4))
def axm(x, y, w, h): return fig.add_axes([x / W, 1 - (y + h) / H, w / W, h / H])
def panel(x, img, let, ti, su):
    img = img * (.7 + .3 * hs[..., None]); img[~mm] = img[~mm] * .3 + .66; img[edg & ndi.binary_dilation(mm, iterations=1)] = rgb("#6b6a64"); a = axm(x, 86, 44, 44); a.imshow(img, interpolation="nearest"); a.set_xticks([]); a.set_yticks([]); [s.set_color("#c9c6be") for s in a.spines.values()]; head(a, let, ti, su); return a
base = np.ones((S, S, 3)) * rgb("#f4f1ea"); wet = base.copy(); wet[nw & mm] = rgb("#01665e")
z = Z[wn]; t = np.clip((z - np.percentile(z, 2)) / np.ptp(np.percentile(z, [2, 98])), 0, 1); terr = LinearSegmentedColormap.from_list("t", ["#7d8f8a", "#d9d2bd", "#f7efe0"])(t)[..., :3]
panel(1, terr, "c", "Terrain", f"{np.percentile(z, 2):.0f} to {np.percentile(z, 98):.0f} m, FL001"); panel(49.5, wet, "d", "Mapped wetlands (NWI)", f"{100 * nw[mm].mean():.0f}% of the area shown")
for x, k, l, n in ((98, "dominant", "e", "Dominant-label model"), (146.5 - 2.5 + 1.5, "llp", "f", "LLP model")):
    o = base.copy(); o[nw & mm] = rgb("#b9d8d3"); o[K[k] & nw] = rgb("#01665e"); o[K[k] & ~nw] = rgb("#eb6834"); a = panel(x, o, l, n, f"{100 * hit[k]:.0f}% of placed area on wetland")
a.autoscale(False); a.plot([S - 130, S - 30], [S - 28] * 2, color=INK, lw=2, solid_capstyle="butt"); a.text(S - 80, S - 40, "1 km", ha="center", va="bottom", fontsize=7, bbox=dict(fc="white", ec="none", alpha=.8, pad=.6))
from matplotlib.patches import Patch
fig.legend(handles=[Patch(fc="#01665e", label="placed on wetland"), Patch(fc="#eb6834", label="placed elsewhere"), Patch(fc="#b9d8d3", label="wetland missed")], loc="lower right", bbox_to_anchor=(1, -.005), ncol=3, frameon=False, fontsize=7, handlelength=1, columnspacing=1, handletextpad=.4)
me = pd.read_csv(sys.argv[1]); nd = pd.read_csv(sys.argv[2]).groupby(["pilot", "method"]).mean(numeric_only=True); D3 = [("llp", "LLP", LLP, "o"), ("dominant", "Dominant-label", DOM, "s"), ("dsmart", "DSMART", DSM, "^")]
BASE = {"IA169": .473, "NJ037": .283, "CA794": .574}; NM = {"IA169": "Iowa\n(IA169)", "NJ037": "New Jersey\n(NJ037)", "CA794": "California\n(CA794)", "FL001": "Florida\n(FL001)"}
a = axm(21, 13, 70, 46)
for i, p in enumerate(("IA169", "NJ037", "CA794")):
    v = me[(me.area == p) & (me.kind == "mean")].set_index("a").estimate; a.axhspan(i - .42, i + .42, fc="#f6f5f2", ec="none"); a.plot([BASE[p]] * 2, [i - .36, i + .36], color="#8a8880", lw=1.4, ls=(0, (2, 1.5)))
    a.plot([v.llp, max(v.dominant, v.dsmart)], [i, i], color="#cfccc4", lw=2.2, zorder=1)
    for k, n, c, mk in D3: a.scatter(v[k], i, s=48, color=c, marker=mk, ec="white", lw=.7, zorder=3, label=n if i == 0 else None); a.annotate(f"{v[k]:.3f}", (v[k], i), xytext=(0, 7 if k != "dsmart" else -7), textcoords="offset points", ha="center", va="bottom" if k != "dsmart" else "top", fontsize=6.9, bbox=dict(fc="#f6f5f2", ec="none", pad=.3))
a.set_yticks(range(3)); a.set_yticklabels([NM[p] for p in ("IA169", "NJ037", "CA794")], color=INK); a.set_ylim(2.5, -.5); a.set_xlim(0.1, .62); a.set_xlabel("Composition error on mixed polygons (lower is better)"); despine(a, "bottom"); a.tick_params(axis="y", length=0); a.plot([], [], color="#8a8880", lw=1.4, ls=(0, (2, 1.5)), label="regional baseline")
a.legend(loc="upper left", bbox_to_anchor=(-.32, -.2), ncol=4, frameon=False, fontsize=7.3, handletextpad=.3, columnspacing=1.1, handlelength=1.3); head(a, "a", "How much: LLP reproduces the mixture best", dx=-.29)
a = axm(118, 13, 70, 46)
for i, p in enumerate(("IA169", "NJ037", "FL001")):
    v = nd.loc[p].auc_within; a.axhspan(i - .42, i + .42, fc="#f6f5f2", ec="none"); a.plot([v.min(), v.max()] if 0 else [min(v.llp, v.dsmart), v.dominant], [i, i], color="#cfccc4", lw=2.2, zorder=1)
    for k, n, c, mk in D3: a.scatter(v[k], i, s=48, color=c, marker=mk, ec="white", lw=.7, zorder=3); a.annotate(f"{v[k]:.3f}", (v[k], i), xytext=(0, 7 if k != "dsmart" else -7), textcoords="offset points", ha="center", va="bottom" if k != "dsmart" else "top", fontsize=6.9, bbox=dict(fc="#f6f5f2", ec="none", pad=.3))
a.axvline(.5, color="#8a8880", lw=1, ls=(0, (4, 3))); a.text(.503, 2.47, "no skill", fontsize=6.9, color=INK2, va="bottom"); a.set_yticks(range(3)); a.set_yticklabels([NM[p] for p in ("IA169", "NJ037", "FL001")], color=INK); a.set_ylim(2.5, -.5); a.set_xlim(.48, .82); a.set_xlabel("Within-polygon AUC for wetlands (higher is better)"); despine(a, "bottom"); a.tick_params(axis="y", length=0); head(a, "b", "Where: the dominant-label model places wetlands best", dx=-.29)
save(fig, sys.argv[3])
