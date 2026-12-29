"""Figure: where percentages help, by tile and longitude band. usage: fig_regions.py RESULTS_DIR QUICKLOOK_TIF OUT_STEM"""
import sys
from pathlib import Path
import pandas as pd, rasterio
from matplotlib.colors import LinearSegmentedColormap
sys.path.insert(0, str(Path(__file__).parent)); from figstyle import *
R = Path(sys.argv[1]); L, D = (pd.read_csv(R / f"eval_tiles_{m}.csv").set_index("tile") for m in ("llp", "dominant"))
t = pd.DataFrame({"el": L.tvd_hard_multi / L.w_multi, "ed": D.tvd_hard_multi / D.w_multi, "acc": L.pure_correct / L.n_pure - D.pure_correct / D.n_pure, "w": L.w_multi}); t["gain"] = t.ed - t.el
t[["x0", "y1", "x1", "y0"]] = t.index.str.replace("conus_", "").str.split("_", expand=True).to_frame().astype(float).values
xc = (t.x0 + t.x1) / 2; t["reg"] = np.select([xc < -1.2e6, xc < -2e5, xc < 1e6], ["West", "Interior", "MidSouth"], "East")
ci = pd.read_csv(R / "eval_regions_ci.csv").set_index("reg"); print(t.reg.value_counts().to_dict(), (t.gain > 0).sum(), t.gain.notna().sum(), (t.acc > 0).sum(), t.acc.notna().sum())
for r in ci.index: print(r, (t[t.reg == r].gain * t[t.reg == r].w).sum() / t[t.reg == r].w.sum(), ci.gain[r])
q = rasterio.open(sys.argv[2]); A = q.read(1); T = q.transform; ys, xs = np.nonzero(A); W, H = 190, 146
fig = plt.figure(figsize=(W / 25.4, H / 25.4))
def axm(x, y, w, h): return fig.add_axes([x / W, 1 - (y + h) / H, w / W, h / H])
cm = LinearSegmentedColormap.from_list("d", ["#9e3f14", "#eb6834", "#f3b79c", "#efede8", "#a9c9f2", "#2a78d6", "#123f78"])
sl = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1)); ext = (T.c + xs.min() * T.a, T.c + (xs.max() + 1) * T.a, T.f + (ys.max() + 1) * T.e, T.f + ys.min() * T.e)
for j, (c, let, ti, su, l0, l1) in enumerate([("gain", "a", "Mixture of map units (mixed polygons)", f"LLP closer to the survey in {(t.gain > 0).sum()} of {t.gain.notna().sum()} tiles", "Composition error, dominant-label − LLP", None), ("acc", "b", "Main landform (near-pure polygons)", f"LLP more accurate in {(t.acc > 0).sum()} of {t.acc.notna().sum()} tiles", "Accuracy, LLP − dominant-label", None)]):
    V = np.full(A.shape, np.nan)
    for _, r in t.iterrows():
        c0, r0 = ~T * (r.x0, r.y1); c1, r1 = ~T * (r.x1, r.y0); V[max(round(r0), 0):round(r1), max(round(c0), 0):round(c1)] = r[c]
    V[A == 0] = np.nan; a = axm(1 + j * 96, 12, 92, 57); a.imshow(np.where(A[sl] > 0, 1, np.nan), extent=ext, cmap="Greys", vmin=0, vmax=8, interpolation="nearest"); im = a.imshow(V[sl], extent=ext, cmap=cm, vmin=-.12, vmax=.12, interpolation="nearest"); a.axis("off")
    for x in (-1.2e6, -2e5, 1e6): a.axvline(x, color=INK, lw=.6, ls=(0, (4, 3)))
    head(a, let, ti, su); cx = axm(20 + j * 96, 71.5, 54, 2.4); cb = fig.colorbar(im, cax=cx, orientation="horizontal"); cb.outline.set_visible(False); cb.set_ticks([-.12, -.06, 0, .06, .12]); cb.set_ticklabels(["≤−0.12", "−0.06", "0", "+0.06", "≥+0.12"]); cx.tick_params(labelsize=7, length=2); cb.set_label(l0, fontsize=7.5, labelpad=1.5)
    fig.text((18 + j * 96) / W, 1 - 73.5 / H, "dominant\nbetter", fontsize=6.8, color=INK2, ha="right", va="center"); fig.text((76 + j * 96) / W, 1 - 73.5 / H, "LLP\nbetter", fontsize=6.8, color=INK2, va="center")
a = axm(13, 96, 55, 38); m = t.gain.notna(); a.plot([0, 1], [0, 1], color="#8a8880", lw=.8, ls=(0, (4, 3))); up = t.gain > 0
for f, c in ((up, LLP), (~up, DOM)): a.scatter(t.ed[m & f], t.el[m & f], s=2 + 60 * t.w[m & f] / t.w.max(), color=c, alpha=.45, lw=0)
a.set_xlim(.1, 1); a.set_ylim(.1, 1); a.set_xlabel("Error of the dominant-label model"); a.set_ylabel("Error of LLP"); despine(a, "left", "bottom"); a.set_xticks([.2, .4, .6, .8, 1]); a.set_yticks([.2, .4, .6, .8, 1]); a.text(.97, .12, "LLP better", color=LLP, ha="right", fontsize=7.5, fontweight="bold"); a.text(.13, .9, "dominant better", color="#b9471a", fontsize=7.5, fontweight="bold")
head(a, "c", "Composition error of each tile", dx=-.2)
REG = [("West", "West"), ("Interior", "Interior West\nand Plains"), ("MidSouth", "Midwest\nand South"), ("East", "East")]; rng = np.random.default_rng(1)
b = axm(85, 96, 103, 38); b.axhline(0, color="#8a8880", lw=.8)
for i, (r, n) in enumerate(REG):
    g = t[(t.reg == r) & m]; b.scatter(i + rng.uniform(-.3, -.02, len(g)), g.gain.clip(-.15, .25), s=5, color="#b9b6ae", alpha=.8, lw=0)
    for k, (e, lo, hi, c, mk) in enumerate([(ci.gain[r], ci.g_lo[r], ci.g_hi[r], LLP, "o"), (ci.pdiff[r], ci.p_lo[r], ci.p_hi[r], DOM, "s")]):
        x = i + .13 + .2 * k; b.plot([x, x], [lo, hi], color=c, lw=1.8, solid_capstyle="round"); b.scatter(x, e, s=17, marker=mk, color=c, ec="white", lw=.7, zorder=3); b.text(x + .045, e, f"{e:+.3f}".replace("-", "−"), fontsize=6.8, va="center", ha="left") if k == 0 else b.text(x + .045, e, f"{e:+.3f}".replace("-", "−"), fontsize=6.8, va="center", ha="left")
b.set_xticks(range(4)); b.set_xticklabels([n for _, n in REG], color=INK); b.set_xlim(-.45, 3.65); b.set_ylim(-.16, .32); b.set_ylabel("Difference (+: LLP better)"); despine(b, "left"); b.tick_params(axis="x", length=0); b.set_yticks([-.1, 0, .1, .2]); b.set_yticklabels(["−0.1", "0", "0.1", "0.2"])
b.scatter([], [], s=8, color="#b9b6ae", label="tile, mixture"); b.scatter([], [], s=34, color=LLP, label="mixture, band mean and 95% interval"); b.scatter([], [], s=30, marker="s", color=DOM, label="near-pure accuracy, same"); b.legend(loc="upper center", bbox_to_anchor=(.5, 1.04), ncol=3, frameon=False, fontsize=7, handletextpad=.1, columnspacing=.9)
head(b, "d", "Gain in the mixture and loss in accuracy, west to east", dx=-.09)
save(fig, sys.argv[3])
