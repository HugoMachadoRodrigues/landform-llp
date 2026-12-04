"""Per-tile and block-bootstrap statistics of the CONUS comparison (LLP vs dominant).

usage: conus_tile_stats.py RESULTS_DIR          (eval_tiles_{llp,dominant}.csv from eval_conus.py)
Bootstrap: 346 tiles (164 x 164 km) resampled with replacement, 5000 draws; statistics are pooled (ratio of sums).
Mixed-polygon composition error is given for the hard map (share of pixels per published class) and for the soft one
(mean probability per group), each with its paired LLP-dominant gain; the prior uses the training-polygon composition.
Regions: longitude bands of the tile center (EPSG:5070 x) cut at -1200, -200 and 1000 km (Table 4).
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import spearmanr
R = Path(sys.argv[1])
L, D = (pd.read_csv(R / f"eval_tiles_{m}.csv").set_index("tile") for m in ("llp", "dominant"))
assert (L.index == D.index).all() and np.allclose(L.w_multi, D.w_multi) and (L.n_pure == D.n_pure).all()
t = pd.DataFrame({"lm": L.tvd_hard_multi, "dm": D.tvd_hard_multi, "wm": L.w_multi, "w": L.w, "lt": L.tvd_hard, "dt": D.tvd_hard, "ls": L.tvd_soft, "ds": D.tvd_soft,
                  "lp": L.pure_correct, "dp": D.pure_correct, "npx": L.n_pure, "lc": L.constrained_correct, "dc": D.constrained_correct,
                  "lsm": L.tvd_soft_multi, "dsm": D.tvd_soft_multi, "pm": L.tvd_prior_multi, "pa": L.tvd_prior})
t["x0"] = [(float(s.replace("conus_", "").split("_")[0]) + float(s.replace("conus_", "").split("_")[2])) / 2 for s in t.index]
def stats(s):
    a = s.sum(numeric_only=True).to_dict(); a = __import__("types").SimpleNamespace(**a)
    return dict(mixed_llp=a.lm / a.wm, mixed_dom=a.dm / a.wm, mixed_gain=(a.dm - a.lm) / a.wm, hard_llp=a.lt / a.w, hard_dom=a.dt / a.w, soft_llp=a.ls / a.w,
                soft_dom=a.ds / a.w, pure_llp=a.lp / a.npx, pure_dom=a.dp / a.npx, pure_diff=(a.lp - a.dp) / a.npx, con_llp=a.lc / a.npx, con_dom=a.dc / a.npx, mixed_share=a.wm / a.w,
                mixed_soft_llp=a.lsm / a.wm, mixed_soft_dom=a.dsm / a.wm, mixed_soft_gain=(a.dsm - a.lsm) / a.wm, soft_gain=(a.ds - a.ls) / a.w,
                prior_mixed=a.pm / a.wm, prior_all=a.pa / a.w)
est = stats(t); rng = np.random.default_rng(0); n = len(t); V = t.drop(columns="x0")
bs = pd.DataFrame([stats(V.iloc[rng.integers(0, n, n)]) for _ in range(5000)])
out = {k: dict(est=v, lo=float(bs[k].quantile(.025)), hi=float(bs[k].quantile(.975))) for k, v in est.items()}
g = (t.dm - t.lm) / t.wm; ok = t.wm > 0; a = (t.lp - t.dp) / t.npx; okp = t.npx > 0
print(json.dumps(out, indent=0))
print("tiles", n, "with mixed", int(ok.sum()), "LLP better mixed", int((g[ok] > 0).sum()), "median gain", float(g[ok].median()), "q10/q90", g[ok].quantile([.1, .9]).tolist())
print("pure: tiles", int(okp.sum()), "LLP better", int((a[okp] > 0).sum()), "median", float(a[okp].median()))
share = t.wm / t.w
for nm, v, m in (("gain", g, ok), ("acc_diff", a, okp)):
    print(nm, "spearman with x0", spearmanr(t.x0[m], v[m]), "with mixed share", spearmanr(share[m], v[m]))
out["tiles"] = dict(n=n, n_mixed=int(ok.sum()), llp_better_mixed=int((g[ok] > 0).sum()), llp_better_pure=int((a[okp] > 0).sum()), n_pure=int(okp.sum()), median_gain=float(g[ok].median()))
CUT = float(sys.argv[2]) if len(sys.argv) > 2 else -200e3
t["reg"] = pd.cut(t.x0, [-np.inf, -1200e3, CUT, 1000e3, np.inf], labels=["West", "Interior", "MidSouth", "East"])
r = t.groupby("reg", observed=True).apply(lambda s: pd.Series({**{k: stats(s)[k] for k in ("mixed_llp", "mixed_dom", "pure_llp", "pure_dom", "mixed_share")}, "tiles": len(s), "win": int(((s.dm - s.lm) / s.wm > 0).sum())}))
print(r.round(3)); r.to_csv(R / "eval_regions_bands.csv"); json.dump(out, open(R / "conus_stats.json", "w"), indent=1)
# tile bootstrap of the mixed gain and pure-accuracy difference within each band
rows = []
for k, s in t.groupby("reg", observed=True):
    s = s.drop(columns=["reg", "x0"]); m = len(s)
    b = pd.DataFrame([stats(s.iloc[rng.integers(0, m, m)]) for _ in range(5000)])[["mixed_gain", "pure_diff", "mixed_soft_gain"]]
    e = stats(s); rows.append(dict(reg=k, gain=e["mixed_gain"], g_lo=b.mixed_gain.quantile(.025), g_hi=b.mixed_gain.quantile(.975), pdiff=e["pure_diff"], p_lo=b.pure_diff.quantile(.025), p_hi=b.pure_diff.quantile(.975),
                                   soft_gain=e["mixed_soft_gain"], s_lo=b.mixed_soft_gain.quantile(.025), s_hi=b.mixed_soft_gain.quantile(.975),
                                   pure_better=int((s.lp > s.dp).sum()), n_mixed=int((s.wm > 0).sum())))
rb = pd.DataFrame(rows); rb.to_csv(R / "eval_regions_ci.csv", index=False); print(rb.round(3).to_string())
