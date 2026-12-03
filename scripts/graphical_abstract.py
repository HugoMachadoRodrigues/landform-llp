"""Graphical abstract (SVG, plus PDF/PNG/TIFF via rsvg-convert) built from real data.

usage: graphical_abstract.py OUT_STEM
Example polygon: IA169 bag 30474 (map unit 411327, legend v3: 80% till plain, 5% tablelands, 15% depressions), a held-out
polygon chosen as the one whose LLP composition error is closest to the median of the 14 held-out polygons of that map unit;
LLP and dominant U-Net runs with seed 0 (legend v3). National panel: CONUS 30 m LLP quicklook (60 000 iterations).
"""
import base64, io, json, os, subprocess, sys
from pathlib import Path
import numpy as np, rasterio
from rasterio import features
from scipy.ndimage import gaussian_filter, zoom
from PIL import Image

out = Path(sys.argv[1]); out.parent.mkdir(parents=True, exist_ok=True)
A = Path("data/pilot/IA169"); BAG = 30474; UP = 4
QL = Path(os.environ.get("GEOMORPH_DATA", Path.home() / "GeomorphData")) / "conus" / os.environ.get("CONUS_QUICKLOOK", "conus_landform_class_quicklook_60k_v3w.tif")

# ---------- local example ----------
with rasterio.open(A / "bags.tif") as s: B = s.read(1).astype(int); tr = s.transform
with rasterio.open(A / "dem10.tif") as s: Z = s.read(1).astype(float)
with rasterio.open("runs/IA169_v3_llp_s0/prob.tif") as s: P_llp = s.read().argmax(0)
with rasterio.open("runs/IA169_v3_dominant_s0/prob.tif") as s: P_dom = s.read().argmax(0)
cls = json.load(open("runs/IA169_v3_llp_s0/meta.json"))["classes"]
TILL, WET = cls.index("GL_TILL"), cls.index("WET")
assert np.load("runs/IA169_v3_llp_s0/bag_test.npy")[BAG], "example polygon must be held out"

rr, cc = np.nonzero(B == BAG)
h = max(np.ptp(rr), np.ptp(cc)) // 2 + 20
r0, c0 = (rr.min() + rr.max()) // 2, (cc.min() + cc.max()) // 2
win = (slice(r0 - h, r0 + h), slice(c0 - h, c0 + h)); n = 2 * h
m = B[win] == BAG
comp = {k: np.bincount(p[win][m], minlength=len(cls)) / m.sum() for k, p in [("llp", P_llp), ("dom", P_dom)]}
rel = (Z - gaussian_filter(Z, 30))[win]
print("window", n * 10, "m; LLP wet", comp["llp"][WET], "dom wet", comp["dom"][WET],
      "wet-minus-till rel. elev.", rel[m & (P_llp[win] == WET)].mean() - rel[m & (P_llp[win] == TILL)].mean())

zu = zoom(Z[win], UP, order=3); mu = zoom(m.astype(np.uint8), UP, order=0).astype(bool)
gy, gx = np.gradient(zu, 10 / UP); slope = np.arctan(np.hypot(gx, gy) * 6); asp = np.arctan2(-gx, gy)
az, alt = np.radians(315), np.radians(40)
hs = np.clip(np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - asp), 0, 1)

def rgb(hexs): return np.array([int(hexs[i:i + 2], 16) / 255 for i in (1, 3, 5)])
COL = {"GL_TILL": "#b2df8a", "TAB": "#bf812d", "WET": "#01665e"}             # same as the CONUS map (Figure 2)
def png_uri(a):
    b = io.BytesIO(); Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(b, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()
def dim(img, keep, k):                                      # fade what lies outside the polygon
    o = img.copy(); o[~keep] = o[~keep] * (1 - k) + k; return o

ru = zoom(rel, UP, order=1); t = np.empty_like(ru)
for part in (mu, ~mu):                                      # stretch inside and outside the polygon separately
    lo, hi = np.percentile(ru[part], [2, 98]); t[part] = np.clip((ru[part] - lo) / (hi - lo), 0, 1)
base = (0.22 + 0.78 * t)[..., None] * (0.60 + 0.40 * hs[..., None]) * rgb("#f2eee6")
terrain = dim(base, mu, 0.45)
def classes(P):
    pu = zoom(P[win], UP, order=0); c = np.empty(pu.shape + (3,))
    for k in range(len(cls)): c[pu == k] = rgb(COL.get(cls[k], "#d9d9d9"))
    return dim(c * (0.62 + 0.38 * hs[..., None]), mu, 0.72)
img = {"terrain": png_uri(terrain), "dom": png_uri(classes(P_dom)), "llp": png_uri(classes(P_llp))}

# polygon outline as a vector path (pixel units of the window)
rings = []
for geom, v in features.shapes(m.astype(np.uint8), mask=m):
    for ring in geom["coordinates"]:
        rings.append("M" + " L".join(f"{x:.0f},{y:.0f}" for x, y in ring[:-1]) + " Z")
outline = " ".join(rings)

# ---------- CONUS panel ----------
CC = ["COAST", "EOL", "FLU_FP", "FLU_TR", "GL_FLU", "GL_TILL", "KARST", "LAC", "MASS", "MTN", "PIED", "PLAIN", "TAB", "UPL", "VOLC", "WET"]
CH = ["#1f78b4", "#e6c86e", "#33a02c", "#66c2a5", "#a6cee3", "#b2df8a", "#c51b7d", "#6a3d9a", "#e31a1c", "#7f3b08",
      "#fdae61", "#f6e8c3", "#bf812d", "#d9d9d9", "#000000", "#01665e"]
assert CC == json.load(open("results/conus60k_v3w/meta_llp.json"))["classes"]
with rasterio.open(QL) as s: q = s.read(1); qtr = s.transform
ys, xs = np.nonzero(q > 0); q = q[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
lut = np.vstack([[1, 1, 1], [rgb(c) for c in CH]]); conus = lut[q]
conus_uri = png_uri(conus); qh, qw = q.shape
ex, ey = tr * (c0, r0)                                       # example centre in EPSG:5070
qc, qr = ~qtr * (ex, ey); qc -= xs.min(); qr -= ys.min()

# ---------- SVG ----------
W, H, S = 1600, 720, 300
F = "font-family=\"'Helvetica Neue', Helvetica, Arial, sans-serif\""
INK, INK2, RULE = "#1d1d1b", "#5f5d57", "#d6d3cc"
p1x, p2x, p3x, py = 48, 432, 756, 160
mx, my, mw = 1128, 172, 436; mh = mw * qh / qw
sc = S / n

def label(x, y, letter, text):
    return (f'<text x="{x}" y="{y}" {F} font-size="20" font-weight="700" fill="{INK}">{letter}</text>'
            f'<text x="{x + 22}" y="{y}" {F} font-size="20" font-weight="500" fill="{INK}">{text}</text>')
def txt(x, y, s, size=15, fill=INK2, weight=400, anchor="start", style=""):
    return f'<text x="{x}" y="{y}" {F} font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" {style}>{s}</text>'
def bar(x, y, shares, w=S, hgt=22):
    """Stacked composition bar; shares = [(group, fraction), ...] in drawing order; labels where they fit."""
    o, x0, g = "", x, 2
    for grp, f in shares:
        wd = w * f
        if wd <= 0.5: continue
        o += f'<rect x="{x0 + g / 2:.1f}" y="{y}" width="{max(wd - g, 0.5):.1f}" height="{hgt}" fill="{COL[grp]}"/>'
        if wd > 44: o += txt(x0 + 8, y + 16, f"{f * 100:.0f}%", 14, INK if grp == "GL_TILL" else "#ffffff", 600)
        x0 += wd
    return o
def panel(x, y, uri, title):
    return (txt(x, y - 12, title, 15, INK, 600)
            + f'<image x="{x}" y="{y}" width="{S}" height="{S}" href="{uri}" preserveAspectRatio="none"/>'
            + f'<g transform="translate({x},{y}) scale({sc:.4f})"><path d="{outline}" fill="none" stroke="{INK}" '
              f'stroke-width="{1.6 / sc:.3f}" stroke-linejoin="round" fill-rule="evenodd"/></g>'
            + f'<rect x="{x}" y="{y}" width="{S}" height="{S}" fill="none" stroke="{RULE}" stroke-width="1"/>')
def arrow(x1, x2, y, lbl=None):
    o = (f'<line x1="{x1}" y1="{y}" x2="{x2 - 2}" y2="{y}" stroke="{INK2}" stroke-width="1.6"/>'
         f'<path d="M{x2 - 9},{y - 5} L{x2},{y} L{x2 - 9},{y + 5}" fill="none" stroke="{INK2}" stroke-width="1.6" stroke-linejoin="round"/>')
    return o + (txt((x1 + x2) / 2, y - 9, lbl, 12.5, INK2, anchor="middle") if lbl else "")

s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
     f'<rect width="{W}" height="{H}" fill="#ffffff"/>']
# a. the label
s += [label(p1x, 76, "a", "What the soil survey gives"),
      txt(p1x, 104, "One map-unit polygon, Story County, Iowa", 15),
      panel(p1x, py, img["terrain"], "Terrain (3DEP, 10 m)"),
      bar(p1x, py + S + 18, [("GL_TILL", 0.80), ("TAB", 0.05), ("WET", 0.15)]),
      txt(p1x, py + S + 66, "Stated composition: how much of each", 15, INK),
      txt(p1x, py + S + 86, "landform, but not where it is.", 15, INK)]
# terrain key
kx, ky = p1x + 48, py + S + 116
s += [f'<defs><linearGradient id="rel" x1="0" x2="1"><stop offset="0" stop-color="#4f4c47"/><stop offset="1" stop-color="#f2eee6"/></linearGradient></defs>',
      f'<rect x="{kx}" y="{ky - 1}" width="112" height="9" fill="url(#rel)" stroke="{RULE}" stroke-width="0.8"/>',
      txt(kx - 6, ky + 8, "lower", 13.5, anchor="end"), txt(kx + 118, ky + 8, "higher ground", 13.5)]
s += [arrow(p1x + S + 22, p2x - 22, py + S / 2)]
# b. the two supervisions
s += [label(p2x, 76, "b", "Same U-Net, same 3DEP terrain, two ways to read the label"),
      txt(p2x, 104, "Prediction inside the held-out polygon", 15),
      panel(p2x, py, img["dom"], "Dominant label only"),
      panel(p3x, py, img["llp"], "Label proportions (LLP)"),
      bar(p2x, py + S + 18, [(g, comp["dom"][cls.index(g)]) for g in ("GL_TILL", "TAB", "WET")]),
      bar(p3x, py + S + 18, [(g, comp["llp"][cls.index(g)]) for g in ("GL_TILL", "TAB", "WET")]),
      txt(p2x, py + S + 66, f"Depressions shrink to {comp['dom'][WET] * 100:.0f}%:", 15, INK),
      txt(p2x, py + S + 86, "the stated amount is erased.", 15, INK),
      txt(p3x, py + S + 66, f"Depressions cover {comp['llp'][WET] * 100:.0f}%; 15% was stated:", 15, INK),
      txt(p3x, py + S + 86, "the amount is partly recovered.", 15, INK)]
# shared class key
lx, ly = p2x, py + S + 112
s += [f'<rect x="{lx}" y="{ly}" width="14" height="14" fill="{COL["GL_TILL"]}"/>', txt(lx + 20, ly + 12, "Till plain", 13.5),
      f'<rect x="{lx + 104}" y="{ly}" width="14" height="14" fill="{COL["TAB"]}"/>', txt(lx + 124, ly + 12, "Tablelands", 13.5),
      f'<rect x="{lx + 214}" y="{ly}" width="14" height="14" fill="{COL["WET"]}"/>', txt(lx + 234, ly + 12, "Depressions", 13.5)]
s += [arrow(p3x + S + 22, mx - 22, py + S / 2)]
# c. CONUS
s += [label(mx, 76, "c", "Applied to the conterminous US"),
      txt(mx, 104, "Most probable of 16 genetic landform groups, 30 m", 15),
      f'<image x="{mx}" y="{my}" width="{mw}" height="{mh:.1f}" href="{conus_uri}" preserveAspectRatio="none" style="image-rendering:optimizeQuality"/>']
lxp, lyp = mx + qc * mw / qw, my + qr * mh / qh
s += [f'<rect x="{lxp - 6:.1f}" y="{lyp - 6:.1f}" width="12" height="12" fill="none" stroke="{INK}" stroke-width="1.6"/>',
      f'<line x1="{lxp:.1f}" y1="{lyp - 6:.1f}" x2="{lxp:.1f}" y2="{my - 4}" stroke="{INK}" stroke-width="1"/>',
      txt(lxp + 6, my - 8, "Story County (a)", 12.5, INK2)]
sy = my + mh + 44
s += [f'<line x1="{mx}" y1="{sy - 26}" x2="{mx + mw}" y2="{sy - 26}" stroke="{RULE}" stroke-width="1"/>',
      txt(mx, sy + 10, "0.505", 30, INK, 600), txt(mx + 88, sy + 10, "vs 0.540", 18, INK2),
      txt(mx, sy + 34, "composition error on mixed polygons,", 14), txt(mx, sy + 52, "LLP vs dominant (lower is better)", 14),
      txt(mx + 270, sy + 10, "290", 30, INK, 600), txt(mx + 325, sy + 10, "of 343", 18, INK2),
      txt(mx + 270, sy + 34, "held-out tiles where", 14), txt(mx + 270, sy + 52, "LLP is better", 14)]
# finding strip: what proportion labels teach, and what they do not
fy = H - 58
s += [f'<rect x="{p1x}" y="{fy - 30}" width="{p3x + S - p1x}" height="70" fill="#f4f2ed" rx="4"/>',
      txt(p1x + 18, fy - 2, "Amount, not location.", 17, INK, 700),
      txt(p1x + 210, fy - 2, "Label proportions recover how much of each landform a polygon holds (better in every pilot with mixed test polygons).", 14.5, INK),
      txt(p1x + 210, fy + 20, "Checked against the National Wetlands Inventory, they do not place wetlands better than the dominant label.", 14.5, INK)]
s.append("</svg>")
svg = out.with_suffix(".svg"); svg.write_text("\n".join(s))

subprocess.run(["rsvg-convert", "-f", "pdf", "-o", str(out.with_suffix(".pdf")), str(svg)], check=True)
subprocess.run(["rsvg-convert", "-z", "2", "-b", "white", "-o", str(out.with_suffix(".png")), str(svg)], check=True)
Image.open(out.with_suffix(".png")).convert("RGB").save(out.with_suffix(".tiff"), compression="tiff_lzw", dpi=(300, 300))
print("wrote", svg, "and .pdf/.png/.tiff")
