"""Evaluate CONUS runs on held-out polygons (same metrics as evaluate.py, aggregated over tiles).

usage: eval_conus.py TILES_ROOT RUN_DIR [RUN_DIR ...]
Writes RUN_DIR/eval_tiles.csv (per-tile sums, for any regional grouping) and prints/writes CONUS totals
to RUN_DIR/eval_conus.json.  Only tiles predicted by every run are used, so runs are compared on the same pixels.
"""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd, rasterio
sys.path.insert(0, str(Path(__file__).parent))
from conus_common import load_labels, Split, tile_bags

PURE = 0.85
root = Path(sys.argv[1]); runs = [Path(r) for r in sys.argv[2:]]
meta = json.load(open(runs[0] / "meta.json")); A = meta["args"]; classes = meta["classes"]; K = len(classes)
_, mu_index, QM, WM = load_labels(A["pct"], A["min_known"]); split = Split(A["block_km"], A["test_frac"], A["split_seed"])
common = set.intersection(*[{f.stem for f in (r / "pred").glob("*.tif")} for r in runs])
tiles = sorted(t for t in common if (root / t / "bags.npy").exists())
print(len(tiles), "tiles predicted by all runs", flush=True)

# pass 1: area-weighted mean composition of the training polygons (prior baseline, as defined in the paper);
# the held-out mean composition is kept as a second, optimistic reference (tvd_prior_test*)
num = np.zeros(K); den = 0.0; num_t = np.zeros(K); den_t = 0.0
info = {}
for t in tiles:
    mu, cnt, test, train = tile_bags(root / t, mu_index, WM, split)
    sel = test & (WM[mu] >= 0.5); sel[0] = False; train = train.copy(); train[0] = False
    num += (QM[mu[train]] * cnt[train, None]).sum(0); den += cnt[train].sum()
    num_t += (QM[mu[sel]] * cnt[sel, None]).sum(0); den_t += cnt[sel].sum(); info[t] = (mu, cnt, sel)
prior = num / den; prior_test = num_t / den_t
print("prior from", int(den), "training pixels;", int(den_t), "held-out pixels", flush=True)

for r in runs:
    rows = []; conf = np.zeros((K, K), "int64"); conf_c = np.zeros((K, K), "int64")
    for t in tiles:
        mu, cnt, sel = info[t]
        B = np.load(root / t / "bags.npy")
        with rasterio.open(r / "pred" / f"{t}.tif") as s: P = s.read(list(range(1, K + 1))); C = s.read(K + 1)
        m = sel[B] & (P[0] != 255) & (C > 0)
        # the published class (band K+1, argmax of the unrounded probabilities), not the argmax of the 0-250 bands, which can tie
        b = B[m]; p = P[:, m].T.astype("float32") / 250.0; hard = C[m].astype("int64") - 1
        nb = len(mu); c = np.bincount(b, minlength=nb).astype(float)
        soft = np.stack([np.bincount(b, p[:, k], nb) for k in range(K)], 1) / np.maximum(c, 1)[:, None]
        hp = np.stack([np.bincount(b, (hard == k).astype(float), nb) for k in range(K)], 1) / np.maximum(c, 1)[:, None]
        tb = np.nonzero(c > 0)[0]
        if len(tb) == 0: continue
        Q = QM[mu[tb]]; w = c[tb]
        tvs = 0.5 * np.abs(soft[tb] - Q).sum(1); tvh = 0.5 * np.abs(hp[tb] - Q).sum(1); tvp = 0.5 * np.abs(prior[None] - Q).sum(1); tvpt = 0.5 * np.abs(prior_test[None] - Q).sum(1)
        multi = np.sort(Q, 1)[:, -2] >= 0.15
        pure_bag = np.zeros(nb, bool); pure_bag[tb] = (Q.max(1) >= PURE) & (WM[mu[tb]] >= PURE)
        pm = pure_bag[b]; y = QM[mu[b[pm]]].argmax(1); yh = hard[pm]
        allowed = QM[mu[b[pm]]] > 0; pc = np.where(allowed, p[pm], -1).argmax(1)
        np.add.at(conf, (y, yh), 1); np.add.at(conf_c, (y, pc), 1)
        rows.append(dict(tile=t, n_polys=len(tb), w=w.sum(), tvd_soft=(tvs * w).sum(), tvd_hard=(tvh * w).sum(), tvd_prior=(tvp * w).sum(),
                         tvd_prior_test=(tvpt * w).sum(),
                         w_multi=w[multi].sum(), tvd_hard_multi=(tvh * w)[multi].sum(), tvd_soft_multi=(tvs * w)[multi].sum(),
                         tvd_prior_multi=(tvp * w)[multi].sum(), tvd_prior_test_multi=(tvpt * w)[multi].sum(),
                         n_pure=int(pm.sum()), pure_correct=int((y == yh).sum()), constrained_correct=int((y == pc).sum())))
    df = pd.DataFrame(rows); df.to_csv(r / "eval_tiles.csv", index=False)
    tp = np.diag(conf).astype(float); prec = tp / np.maximum(conf.sum(0), 1); rec = tp / np.maximum(conf.sum(1), 1)
    f1 = np.where(prec + rec > 0, 2 * prec * rec / np.maximum(prec + rec, 1e-12), 0); present = conf.sum(1) > 0
    S = df.sum(numeric_only=True)
    res = dict(run=r.name, tiles=len(df), n_test_polys=int(S.n_polys), n_pure_pix=int(S.n_pure),
               pure_acc=S.pure_correct / S.n_pure, pure_f1_present=float(f1[present].mean()), constrained_acc=S.constrained_correct / S.n_pure,
               tvd_soft=S.tvd_soft / S.w, tvd_hard=S.tvd_hard / S.w, tvd_prior=S.tvd_prior / S.w,
               tvd_prior_test=S.tvd_prior_test / S.w, tvd_hard_multi=S.tvd_hard_multi / S.w_multi, tvd_soft_multi=S.tvd_soft_multi / S.w_multi,
               tvd_prior_multi=S.tvd_prior_multi / S.w_multi, tvd_prior_test_multi=S.tvd_prior_test_multi / S.w_multi,
               share_multi=S.w_multi / S.w, f1_per_class={classes[k]: round(float(f1[k]), 3) for k in range(K) if present[k]})
    json.dump(res, open(r / "eval_conus.json", "w"), indent=1); np.save(r / "confusion_pure.npy", conf)
    print(json.dumps(res, indent=1), flush=True)
