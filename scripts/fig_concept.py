"""Figure: one map unit, two ways of using its survey record. usage: fig_concept.py OUT_STEM
Real example: a held-out polygon of the IA169 pilot (same polygon as the graphical abstract)."""
import json, re, sys
from pathlib import Path
import rasterio
from matplotlib.patches import FancyArrowPatch, Rectangle, Polygon
from scipy.ndimage import gaussian_filter, zoom
sys.path.insert(0, str(Path(__file__).parent)); from figstyle import *
import pandas as pd
A = Path("data/pilot/IA169"); BAG = int(re.search(r"BAG\s*=\s*(\d+)", open(Path(__file__).with_name("graphical_abstract.py")).read())[1])
rd = lambda p, a=False: rasterio.open(p).read().argmax(0) if a else rasterio.open(p).read(1)
B = rd(A / "bags.tif").astype(int); Z = rd(A / "dem10.tif").astype(float)
R = {k: Path(f"runs/IA169_v3_{k}_s0") for k in ("llp", "dominant")}; cls = json.load(open(R["llp"] / "meta.json"))["classes"]
assert np.load(R["llp"] / "bag_test.npy")[BAG]
pct = pd.read_csv(A / "mu_group_pct_v3.csv", index_col="mukey"); mk = pd.read_csv(A / "bags.csv").set_index("bag").mukey[BAG]
q = pct.loc[mk, cls].astype(float).values; q = q / q.sum()
rr, cc = np.nonzero(B == BAG); h = max(np.ptp(rr), np.ptp(cc)) // 2 + 20; r0, c0 = (rr.min() + rr.max()) // 2, (cc.min() + cc.max()) // 2
w = (slice(r0 - h, r0 + h), slice(c0 - h, c0 + h)); m = B[w] == BAG; U = 4
P = {k: rd(R[k] / "prob.tif", True)[w] for k in R}; comp = {k: np.bincount(P[k][m], minlength=len(cls)) / m.sum() for k in R}
err = {k: 0.5 * np.abs(comp[k] - q).sum() for k in R}; print(dict(zip(cls, q.round(3))), {k: v.round(3) for k, v in comp.items()}, err)
mu = zoom(m.astype("uint8"), U, order=0).astype(bool); hs = hillshade(zoom(Z[w], U, order=3), 10 / U, 6)
rel = zoom((Z - gaussian_filter(Z, 30))[w], U, order=1); lo, hi = np.percentile(rel[mu], [2, 98]); t = np.clip((rel - lo) / (hi - lo), 0, 1)
def fade(img, k): o = img.copy(); o[~mu] = o[~mu] * (1 - k) + k; return o
terr = fade((0.25 + 0.75 * t)[..., None] * (0.6 + 0.4 * hs[..., None]) * rgb("#f2eee6"), .5)
col = np.array([rgb(HEX[c]) for c in cls])
pred = {k: fade(col[zoom(P[k], U, order=0)] * (0.62 + 0.38 * hs[..., None]), .8) for k in P}
W, H = 190, 108; fig = plt.figure(figsize=(W / 25.4, H / 25.4)); bg = fig.add_axes([0, 0, 1, 1]); bg.set_xlim(0, W); bg.set_ylim(H, 0); bg.axis("off")
S = 38
def pic(x, y, img, s=S):
    a = fig.add_axes([x / W, 1 - (y + s) / H, s / W, s / H]); a.imshow(img); a.contour(mu, [.5], colors=INK, linewidths=.7); a.set_xticks([]); a.set_yticks([])
    for sp in a.spines.values(): sp.set_color("#c9c6be")
def bar(x, y, f, wd=S, ht=4.6):
    for i in np.argsort(-q):
        v = f[i] * wd
        if v < .15: continue
        bg.add_patch(Rectangle((x, y), v, ht, fc=HEX[cls[i]], ec="white", lw=.8))
        if v > 5: bg.text(x + v / 2, y + ht / 2 + .1, f"{100 * f[i]:.0f}%", ha="center", va="center", fontsize=7, color="white" if cls[i] in ("WET", "TAB") else INK)
        x += v
def arrow(a, b, rad=0): bg.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=9, lw=1.1, color=INK2, connectionstyle=f"arc3,rad={rad}", shrinkA=0, shrinkB=0))
def ttl(x, y, l, s): bg.text(x, y, l, fontsize=10, fontweight="bold", va="baseline"); bg.text(x + 4, y, s, fontsize=8.5, fontweight="medium", va="baseline")
ttl(2, 6, "a", "What the survey records"); ttl(62, 6, "b", "What the network is asked to match"); ttl(143, 6, "c", "What it maps")
pic(2, 29, terr); bg.text(2, 23.8, "One map-unit polygon on terrain,", fontsize=7.5, color=INK2); bg.text(2, 27.3, "Story County, Iowa", fontsize=7.5, color=INK2)
bg.text(2, 72.6, "Stated composition", fontsize=7.5); bar(2, 74, q); bg.text(2, 82.6, "How much of each landform,", fontsize=7.5, color=INK2); bg.text(2, 86.1, "not where it is", fontsize=7.5, color=INK2)
for k, y0, c, name, l1, l2, tgt in [("dominant", 9.5, DOM, "Dominant-label model", "Every pixel is given the", "main landform", None), ("llp", 55.5, LLP, "LLP model", "The mean prediction over the", "polygon must match the survey", q)]:
    ym = y0 + S / 2 + 1; arrow((42, 48 + (-6 if k == "dominant" else 6)), (60, ym), -.15 if k == "dominant" else .15)
    bg.add_patch(Rectangle((62, y0 + 4), 47, 33, fc="#f7f6f3", ec="none")); bg.add_patch(Rectangle((62, y0 + 4), 1.2, 33, fc=c, ec="none"))
    bg.text(66, y0 + 10, name, fontsize=8.5, fontweight="bold"); bg.text(66, y0 + 15.2, l1, fontsize=7.5); bg.text(66, y0 + 18.8, l2, fontsize=7.5)
    f = np.zeros(len(cls)); f[q.argmax()] = 1; bg.text(66, y0 + 25.4, "Target", fontsize=7.3, color=INK2); bar(66, y0 + 26.8, f if tgt is None else q, 38)
    arrow((110, ym), (117, ym))
    x = 118.5                                                              # small encoder-decoder icon, the same for both rows
    for i, hh in enumerate([15, 10.5, 6.5, 10.5, 15]): bg.add_patch(Rectangle((x + i * 3.3, ym - hh / 2), 2.4, hh, fc="#c9c6be" if i != 2 else "#8a8880", ec="none"))
    bg.text(x + 7.8, ym + 11.2, "U-Net", ha="center", fontsize=7.5); bg.text(x + 7.8, ym + 14.6, "14 terrain", ha="center", fontsize=6.8, color=INK2); bg.text(x + 7.8, ym + 17.6, "variables", ha="center", fontsize=6.8, color=INK2)
    arrow((135.5, ym), (142, ym)); pic(143, y0, pred[k], 36); bar(143, y0 + 37.2, comp[k], 36, 4.2)
    bg.text(181, y0 + 12, "Error", fontsize=7.3, color=INK2); bg.text(181, y0 + 17, f"{err[k]:.2f}", fontsize=10.5, fontweight="bold")
x = 2
for g in [cls[i] for i in np.argsort(-q) if q[i] > 0]:
    bg.add_patch(Rectangle((x, 102.4), 3.6, 3, fc=HEX[g])); bg.text(x + 4.8, 104, NAME[g], fontsize=7.5, va="center"); x += 12 + 1.35 * len(NAME[g])
save(fig, sys.argv[1])
