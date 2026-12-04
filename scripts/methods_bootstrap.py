"""Mixed-polygon TVD of every pilot method and paired differences with 95% block-bootstrap intervals.

usage: [TAG=v3] methods_bootstrap.py OUT_CSV
Mixed polygons and blocks as in review_diagnostics.py (held-out polygons with w >= 0.5 and a second group >= 0.15;
5 km blocks). Per-bag TVD is averaged over the available seeds, then differences are bootstrapped over blocks.
"""
import json, os, sys
from pathlib import Path
import numpy as np, pandas as pd, rasterio

TAG = os.environ.get("TAG", "v3")
METHODS = ["llp", "dominant", "soft", "llp_noent", "llp_l1", "llp-dlv3p", "dominant-dlv3p", "llp-segf", "dominant-segf", "dsmart"]
PAIRS = [("dominant", "llp"), ("soft", "llp"), ("llp_noent", "llp"), ("llp_l1", "llp"), ("dsmart", "llp"),
         ("dominant-dlv3p", "llp-dlv3p"), ("dominant-segf", "llp-segf"), ("llp-dlv3p", "llp"), ("llp-segf", "llp"),
         ("llp_l1", "llp_noent")]  # loss form alone: both without the entropy term (lambda = 0)
out = Path(sys.argv[1]); rng = np.random.default_rng(0); MIX = 0.15
rows = []
for A in ["IA169", "NJ037", "FL001", "CA794"]:
    aoi = Path(f"data/pilot/{A}")
    with rasterio.open(aoi / "bags.tif") as s: B = s.read(1).astype("int64"); px = s.res[0]
    cls = json.load(open(f"runs/{A}_{TAG}_llp_s0/meta.json"))["classes"]; K = len(cls)
    pct = pd.read_csv(aoi / f"mu_group_pct_{TAG}.csv", index_col="mukey"); bags = pd.read_csv(aoi / "bags.csv")
    known = pct[cls].sum(axis=1); q = pct[cls].div(known.replace(0, np.nan), axis=0).fillna(0); w = (known / pct.sum(axis=1)).fillna(0)
    nb = B.max() + 1
    Q = np.zeros((nb, K)); Q[bags.bag.values] = q.reindex(bags.mukey).fillna(0).values
    W = np.zeros(nb); W[bags.bag.values] = w.reindex(bags.mukey).fillna(0).values
    test = np.load(f"runs/{A}_{TAG}_llp_s0/bag_test.npy")
    n = np.bincount(B[B > 0], minlength=nb).astype(float)
    q2 = np.sort(Q, 1)[:, -2]
    ev = test & (W >= 0.5) & (n > 0); ev[0] = False; mixed = ev & (q2 >= MIX)
    idx = np.nonzero(mixed)[0]
    Wd = B.shape[1]; bpx = int(5000 / px); nbx = Wd // bpx + 1
    rr, cc = np.nonzero(B > 0); bb = B[rr, cc]
    cr = np.bincount(bb, rr, nb) / np.maximum(n, 1); ccn = np.bincount(bb, cc, nb) / np.maximum(n, 1)
    blk = (cr // bpx).astype(int) * nbx + (ccn // bpx).astype(int)
    m = B > 0
    def tvd_bags(r):
        with rasterio.open(f"runs/{r}/prob.tif") as s: P = s.read().argmax(0)
        c = np.zeros((nb, K)); np.add.at(c, (B[m], P[m]), 1); return 0.5 * np.abs(Q - c / np.maximum(n, 1)[:, None]).sum(1)
    TV = {}
    for mth in METHODS:
        rs = [f"{A}_{TAG}_{mth}_s{s}" for s in range(3) if Path(f"runs/{A}_{TAG}_{mth}_s{s}/prob.tif").exists()]
        if rs: TV[mth] = np.mean([tvd_bags(r) for r in rs], 0)
    g = pd.DataFrame({"blk": blk[idx], "w": n[idx]})
    for mth, v in TV.items():
        rows.append(dict(area=A, kind="mean", a=mth, b="", estimate=float(np.average(v[idx], weights=n[idx])), lo=np.nan, hi=np.nan,
                         n_mixed=len(idx), n_blocks=g.blk.nunique()))
    # one set of block resamples per area, shared by every pair
    gb = g.assign(**{f"d{i}": (TV[a][idx] - TV[b][idx]) * n[idx] for i, (a, b) in enumerate(PAIRS) if a in TV and b in TV}).groupby("blk").sum()
    draws = [rng.integers(0, len(gb), len(gb)) for _ in range(2000)]
    for i, (a, b) in enumerate(PAIRS):
        if f"d{i}" not in gb: continue
        est = gb[f"d{i}"].sum() / gb.w.sum()
        bs = [gb[f"d{i}"].values[d].sum() / gb.w.values[d].sum() for d in draws]
        rows.append(dict(area=A, kind="diff", a=a, b=b, estimate=float(est), lo=float(np.quantile(bs, 0.025)), hi=float(np.quantile(bs, 0.975)),
                         n_mixed=len(idx), n_blocks=len(gb)))
    print(A, "done", flush=True)
df = pd.DataFrame(rows); df.to_csv(out, index=False)
pd.set_option("display.width", 200); print(df.round(3).to_string())
