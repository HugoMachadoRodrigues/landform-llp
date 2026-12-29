"""Figure: two transects across the national map. usage: fig_transects.py TRANSECTS_NPZ OUT_STEM"""
import sys
from pathlib import Path
from matplotlib.patches import Patch
sys.path.insert(0, str(Path(__file__).parent)); from figstyle import *
D = np.load(sys.argv[1]); W, H = 190, 150; fig = plt.figure(figsize=(W / 25.4, H / 25.4))
def axm(x, y, w, h): return fig.add_axes([x / W, 1 - (y + h) / H, w / W, h / H])
LAB = {"p40": [(-123.0, "Coast\nRanges"), (-122.05, "Central\nValley"), (-119.55, "Sierra\nNevada"), (-115.4, "Basin and Range"), (-110.3, "Colorado\nPlateau"), (-106.2, "Rocky\nMountains"), (-101.0, "Great Plains"), (-94.6, "Dissected\ntill plains"), (-87.3, "Till plains"), (-79.6, "Appalachians"), (-75.0, "Coastal\nPlain")],
       "m90": [(47.45, "Lake\nSuperior"), (45.85, "Northern\nWisconsin"), (44.15, "Glacial Lake\nWisconsin"), (42.9, "Driftless\nArea"), (40.6, "Illinois till plain"), (37.6, "Shawnee\nHills"), (34.9, "Loess hills and\nMississippi valley"), (31.6, "Southern\nMississippi uplands"), (30.0, "Gulf\ncoast")]}
seen = set()
def panel(key, y, h1, zmax, letter, title, sub, coord, ticks, fmt):
    Z, C, ll, km = D[key + "_z"], D[key + "_c"][:, 1:], D[key + "_ll"][:, coord], D[key + "_km"]
    ok = (C.sum(1) > 0) & np.isfinite(Z[:, 1]); km0 = km[ok][0]; x = km - km0
    n5 = np.stack([np.convolve(C[:, k], np.ones(5), "same") for k in range(16)], 1); mode = np.where(n5.sum(1) > 0, n5.argmax(1), -1)
    a = axm(15, y, 172, h1); st = 4
    for i in np.nonzero(ok)[0]:
        a.fill_between([x[i] - st / 2 - .3, x[i] + st / 2 + .3], 0, max(Z[i, 1], zmax * .004), color=HEX[CLS[mode[i]]], lw=0)
    a.plot(x[ok], Z[ok, 1], color=INK, lw=.7); a.set_xlim(0, x[ok][-1]); a.set_ylim(0, zmax); a.set_ylabel("Elevation (m)"); a.set_xticks([]); despine(a, "left"); a.yaxis.set_major_locator(plt.MaxNLocator(4))
    head(a, letter, title, sub, dx=-.07)
    for v, t in LAB[key]:
        i = np.nanargmin(np.abs(ll - v)); near = np.nanmax(Z[max(i - 25, 0):i + 26, 1]); a.text(x[i], near + zmax * (.05 if t != "Central\nValley" else .2), t, ha="center", va="bottom", fontsize=6.8, color=INK, linespacing=1.05)
    b = axm(15, y + h1 + 2.5, 172, 17); S = np.stack([np.convolve(np.pad(C[:, k], 4, "edge"), np.ones(9), "valid") for k in range(16)], 1); tot = S.sum(1); F = 100 * S / np.where(tot > 0, tot, np.nan)[:, None]
    base = np.zeros(len(F))
    for g in PROCESS:
        f = np.nan_to_num(F[:, CLS.index(g)]); b.fill_between(x, base, base + f, color=HEX[g], lw=0, step="mid"); base += f
        if np.nanmean(F[ok, CLS.index(g)]) > .05: seen.add(g)
    b.set_xlim(0, x[ok][-1]); b.set_ylim(0, 100); b.set_yticks([0, 50, 100]); b.set_ylabel("Area (%)"); despine(b, "left", "bottom")
    b.set_xticks([x[np.nanargmin(np.abs(ll - t))] for t in ticks]); b.set_xticklabels([fmt.format(abs(t)) for t in ticks])
panel("p40", 13, 37, 4300, "a", "West to east along 40° N", "Terrain profile colored by the most extensive group; below, composition of the map within 25 km of the line", 0, range(-120, -74, 5), "{}° W")
panel("m90", 85, 27, 720, "b", "North to south along 90° W", "Same scheme; the vertical scale differs from (a)", 1, range(47, 29, -3), "{}° N")
fig.legend(handles=[Patch(fc=HEX[g], ec=edge(g), lw=.4, label=NAME[g]) for g in PROCESS if g in seen], loc="lower center", ncol=6, frameon=False, fontsize=7.2, handlelength=1.1, columnspacing=1.1, handletextpad=.5, bbox_to_anchor=(.5, 0))
save(fig, sys.argv[2])
