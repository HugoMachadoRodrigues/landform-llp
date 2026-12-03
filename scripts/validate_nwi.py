"""Independent check of inclusion placement against the National Wetlands Inventory (NWI).

usage: validate_nwi.py TAG OUT_CSV [PILOT ...]
For held-out polygons whose map unit lists depressions and wetlands (WET) as a minor group (0 < q_WET < 0.5), compare
each model's WET probability with NWI palustrine wetlands and ponds (codes 1-2) against NWI-free pixels (code 0); lake,
riverine and other NWI pixels are left out. Per run:
  auc        : ranking quality of P(WET) for NWI wetland pixels (0.5 = no placement skill; composition-independent)
  precision  : share of pixels predicted WET (argmax) that NWI maps as wetland
  enrichment : precision divided by the NWI wetland share of the same polygons
Paired LLP - dominant AUC differences get a 95% interval from a bootstrap over held-out 5 km blocks.
Runs: runs/{PILOT}_{TAG}_{llp,dominant,dsmart}_s{0,1,2}.
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd, rasterio
from sklearn.metrics import roc_auc_score

tag, out = sys.argv[1], Path(sys.argv[2]); pilots = sys.argv[3:] or ["IA169", "NJ037", "FL001"]
rng = np.random.default_rng(0); rows, boot = [], []
for A in pilots:
    aoi = Path(f"data/pilot/{A}")
    with rasterio.open(aoi / "bags.tif") as s: B = s.read(1).astype("int64"); px = s.res[0]
    with rasterio.open(f"data/nwi/{A}/nwi_10m.tif") as s: N = s.read(1)
    ref = Path(f"runs/{A}_{tag}_llp_s0"); meta = json.load(open(ref / "meta.json")); cls = meta["classes"]
    if "WET" not in cls: continue
    kw = cls.index("WET")
    pct = pd.read_csv(aoi / meta["args"]["pct"], index_col="mukey"); bags = pd.read_csv(aoi / "bags.csv")
    known = pct[cls].sum(axis=1); q = pct[cls].div(known.replace(0, np.nan), axis=0).fillna(0); w = (known / pct.sum(axis=1)).fillna(0)
    nb = B.max() + 1
    qw = np.zeros(nb); qw[bags.bag.values] = q.reindex(bags.mukey)["WET"].fillna(0).values
    W = np.zeros(nb); W[bags.bag.values] = w.reindex(bags.mukey).fillna(0).values
    test = np.load(ref / "bag_test.npy")
    sel = test & (W >= 0.5) & (qw > 0) & (qw < 0.5); sel[0] = False
    m = sel[B] & np.isin(N, [0, 1, 2])
    y = np.isin(N[m], [1, 2]).astype(int)
    bpx = int(5000 / px); rr, cc = np.nonzero(m); blk = (rr // bpx) * (B.shape[1] // bpx + 1) + (cc // bpx)
    base = y.mean()
    print(A, f"{m.sum()} px in {sel.sum()} held-out polygons listing WET as minor group; NWI wetland share {base:.3f}", flush=True)
    scores = {}
    for meth in ["llp", "dominant", "dsmart", "soft", "llp_noent", "llp_l1"]:
        for s in range(3):
            run = Path(f"runs/{A}_{tag}_{meth}_s{s}")
            if not (run / "prob.tif").exists(): continue
            with rasterio.open(run / "prob.tif") as src: P = src.read()
            pw = P[kw][m]; hard = P.argmax(0)[m] == kw
            prec = y[hard].mean() if hard.any() else np.nan
            rows.append(dict(pilot=A, method=meth, seed=s, n_px=int(m.sum()), nwi_share=base, pred_wet_share=hard.mean(),
                             auc=roc_auc_score(y, pw), precision=prec, enrichment=prec / base if base > 0 else np.nan))
            scores[(meth, s)] = pw
    # block bootstrap of the paired AUC difference (LLP - dominant), seeds pooled by averaging scores per seed
    seeds = [s for s in range(3) if ("llp", s) in scores and ("dominant", s) in scores]
    if seeds:
        # blocks are resampled; within a block at most 2000 pixels are kept so that large blocks do not dominate the cost
        ub = np.unique(blk); idx = {b: rng.permutation(np.nonzero(blk == b)[0])[:2000] for b in ub}; diffs = []
        for _ in range(300):
            take = np.concatenate([idx[b] for b in rng.choice(ub, len(ub), replace=True)])
            if y[take].min() == y[take].max(): continue
            diffs.append(np.mean([roc_auc_score(y[take], scores[("llp", s)][take]) - roc_auc_score(y[take], scores[("dominant", s)][take]) for s in seeds]))
        est = np.mean([roc_auc_score(y, scores[("llp", s)]) - roc_auc_score(y, scores[("dominant", s)]) for s in seeds])
        boot.append(dict(pilot=A, auc_diff_llp_minus_dominant=est, ci_low=np.quantile(diffs, 0.025), ci_high=np.quantile(diffs, 0.975), n_blocks=len(ub)))
df = pd.DataFrame(rows); df.to_csv(out, index=False)
print(df.groupby(["pilot", "method"])[["pred_wet_share", "auc", "precision", "enrichment"]].mean().round(3).to_string())
bt = pd.DataFrame(boot); bt.to_csv(out.with_name(out.stem + "_auc_diff.csv"), index=False); print(bt.round(3).to_string(index=False))
