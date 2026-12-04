"""Evaluate landform models on held-out spatial blocks.

Metrics (test blocks only; the network never sees polygon ids or map-unit labels as input):
  pure_*   : pixel accuracy / macro-F1 on 'pure' polygons (one group >= PURE of the described area)
  tvd_*    : total-variation distance between predicted and SSURGO group proportions per polygon,
             pixel-weighted, over all described test polygons (soft = mean prob, hard = argmax shares)
  constrained_*: same as pure_* but predictions restricted to the groups listed for the polygon's map unit
usage: evaluate.py AOI_DIR RUN_DIR [RUN_DIR ...]
"""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd, rasterio
from sklearn.metrics import f1_score, accuracy_score

PURE = 0.85
aoi = Path(sys.argv[1]); runs = [Path(r) for r in sys.argv[2:] if (Path(r) / "prob.tif").exists()]
with rasterio.open(aoi / "bags.tif") as s: B = s.read(1).astype("int64")
bags = pd.read_csv(aoi / "bags.csv")
rows = []
for run in runs:
    meta = json.load(open(run / "meta.json")); classes = meta["classes"]; K = len(classes)
    pct = pd.read_csv(aoi / meta["args"].get("pct", "mu_group_pct.csv"), index_col="mukey")
    known = pct[classes].sum(axis=1); q_mu = pct[classes].div(known.replace(0, np.nan), axis=0).fillna(0)
    kfrac = (known / pct.sum(axis=1)).fillna(0)
    nb = int(B.max()) + 1
    Q = np.zeros((nb, K)); Q[bags.bag.values] = q_mu.reindex(bags.mukey).fillna(0).values
    KF = np.zeros(nb); KF[bags.bag.values] = kfrac.reindex(bags.mukey).fillna(0).values
    test = np.load(run / "bag_test.npy")
    with rasterio.open(run / "prob.tif") as s: P = s.read()
    m = (B > 0) & test[B] & (KF[B] >= 0.5)
    b = B[m]; p = P[:, m].T                                   # n_pix x K
    hard = p.argmax(1)
    cnt = np.bincount(b, minlength=nb).astype(float)
    soft = np.stack([np.bincount(b, p[:, k], nb) for k in range(K)], 1) / np.maximum(cnt, 1)[:, None]
    hardp = np.stack([np.bincount(b, (hard == k).astype(float), nb) for k in range(K)], 1) / np.maximum(cnt, 1)[:, None]
    tb = np.nonzero(cnt > 0)[0]
    tvd_soft = 0.5 * np.abs(soft[tb] - Q[tb]).sum(1); tvd_hard = 0.5 * np.abs(hardp[tb] - Q[tb]).sum(1)
    w = cnt[tb]
    # prior baseline: area-weighted mean composition of the training polygons (w >= 0.5), predicted for every test polygon
    n_all = np.bincount(B.ravel(), minlength=nb).astype(float); tr = ~test & (KF >= 0.5) & (n_all > 0); tr[0] = False
    prior = (Q[tr] * n_all[tr, None]).sum(0) / n_all[tr].sum(); tvd_prior = 0.5 * np.abs(prior[None] - Q[tb]).sum(1)
    pure = (Q.max(1) >= PURE) & (KF >= PURE)
    pm = pure[b]; y = Q.argmax(1)[b][pm]; yh = hard[pm]
    allowed = (Q[b][pm] > 0); pc = np.where(allowed, p[pm], -1).argmax(1)
    mt = np.sort(Q[tb], 1)[:, -2] >= 0.15                   # test polygons with >= 2 groups each >= 15 %
    rows.append(dict(run=run.name, n_test_polys=len(tb), n_pure_pix=int(pm.sum()),
        pure_acc=accuracy_score(y, yh), pure_f1_macro=f1_score(y, yh, average="macro"),
        # macro F1 over classes present in the pure test polygons only (sklearn default also averages predicted-only classes as 0)
        pure_f1_present=f1_score(y, yh, average="macro", labels=np.unique(y), zero_division=0),
        constrained_acc=accuracy_score(y, pc),
        tvd_soft=np.average(tvd_soft, weights=w), tvd_hard=np.average(tvd_hard, weights=w),
        tvd_prior=np.average(tvd_prior, weights=w),
        tvd_hard_multi=np.average(tvd_hard[mt], weights=w[mt]), tvd_soft_multi=np.average(tvd_soft[mt], weights=w[mt]), tvd_prior_multi=np.average(tvd_prior[mt], weights=w[mt])))
    per = f1_score(y, yh, average=None, labels=range(K), zero_division=0)
    sup = np.bincount(y, minlength=K)
    print(run.name, "per-class F1 on pure test polygons:", {classes[k]: round(per[k], 3) for k in range(K) if sup[k] > 0})
df = pd.DataFrame(rows); print(df.round(4).to_string(index=False))
lab = "_".join(r.name for r in runs)
if all("_v2_" in r.name for r in runs): lab = "v2_runs"
elif len(lab) > 180: lab = f"{len(runs)}runs_{runs[0].name}_to_{runs[-1].name}"  # file names are limited to 255 bytes
df.to_csv(runs[0].parent / f"eval_{aoi.name}_{lab}.csv", index=False)
