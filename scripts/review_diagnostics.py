"""Diagnostics requested in review (pilots, seed-paired LLP vs dominant; U-Net R18, legend v2).

usage: review_diagnostics.py OUT_JSON
For each pilot:
  - evaluation sets: test polygons with w >= 0.5; near-pure (q_max >= 0.85 and w >= 0.85), mixed (2nd q >= 0.15),
    their overlap and the remainder (counts and pixel area);
  - constrained accuracy: share of near-pure test pixels whose map unit lists a single group;
  - training-bag acceptance in random 256 x 256 windows: n_b / N_b distribution and the share (by count and by
    loss weight) of bags accepted only by the absolute size rule (n_b >= 4096 px, 41 ha);
  - prior baselines on mixed polygons from the training area and from the test area;
  - mixed-polygon TVD gain (dominant - LLP) with a 95% interval from a bootstrap over held-out 5 km blocks
    (block-level paired differences, seeds averaged within block).
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd, rasterio

out = Path(sys.argv[1]); rng = np.random.default_rng(0)
PURE, MIX, MIN_PIX, T = 0.85, 0.15, 4096, 256
res = {}
for A in ["IA169", "NJ037", "FL001", "CA794"]:
    aoi = Path(f"data/pilot/{A}")
    with rasterio.open(aoi / "bags.tif") as s: B = s.read(1).astype("int64"); px = s.res[0]
    meta = json.load(open(f"runs/{A}_v2_llp_s0/meta.json")); cls = meta["classes"]; K = len(cls)
    pct = pd.read_csv(aoi / "mu_group_pct_v2.csv", index_col="mukey"); bags = pd.read_csv(aoi / "bags.csv")
    known = pct[cls].sum(axis=1); q = pct[cls].div(known.replace(0, np.nan), axis=0).fillna(0); w = (known / pct.sum(axis=1)).fillna(0)
    nb = B.max() + 1
    Q = np.zeros((nb, K)); Q[bags.bag.values] = q.reindex(bags.mukey).fillna(0).values
    W = np.zeros(nb); W[bags.bag.values] = w.reindex(bags.mukey).fillna(0).values
    test = np.load(f"runs/{A}_v2_llp_s0/bag_test.npy")
    n = np.bincount(B[B > 0], minlength=nb).astype(float)
    srt = np.sort(Q, 1); qmax, q2 = srt[:, -1], srt[:, -2]
    ev = test & (W >= 0.5) & (n > 0); ev[0] = False
    pure = ev & (qmax >= PURE) & (W >= PURE); mixed = ev & (q2 >= MIX)
    sets = {}
    for nm, m in [("evaluated", ev), ("near_pure", pure), ("mixed", mixed), ("both", pure & mixed), ("neither", ev & ~pure & ~mixed)]:
        sets[nm] = dict(polygons=int(m.sum()), area_share=float(n[m].sum() / n[ev].sum()))
    single = (Q > 0).sum(1) == 1
    cons_single = float(n[pure & single].sum() / n[pure].sum())
    # bag acceptance in random training windows
    train = (~test) & (W >= 0.5)
    H, Wd = B.shape; acc_n, only_abs_n, frac_acc, wt_all, wt_abs = 0, 0, [], 0.0, 0.0
    for _ in range(1500):
        i, j = rng.integers(0, H - T), rng.integers(0, Wd - T)
        b = B[i:i + T, j:j + T].ravel(); b = b[train[b]]
        if len(b) < 0.3 * T * T: continue
        ub, cnt = np.unique(b, return_counts=True); fr = cnt / n[ub]
        ok = (fr >= 0.5) | (cnt >= MIN_PIX); absonly = (fr < 0.5) & (cnt >= MIN_PIX)
        wt = W[ub] * np.sqrt(cnt)
        acc_n += ok.sum(); only_abs_n += absonly.sum(); frac_acc += list(fr[ok]); wt_all += wt[ok].sum(); wt_abs += wt[absonly].sum()
    frac_acc = np.array(frac_acc)
    bag_rule = dict(accepted=int(acc_n), only_absolute_rule_share=float(only_abs_n / acc_n), only_absolute_rule_weight_share=float(wt_abs / wt_all),
                    frac_quantiles={str(p): float(np.quantile(frac_acc, p)) for p in (0.05, 0.25, 0.5, 0.75)},
                    share_frac_lt_0_1=float((frac_acc < 0.1).mean()))
    # priors on mixed test polygons
    trm = train & (n > 0); pr_train = (Q[trm] * n[trm, None]).sum(0) / n[trm].sum(); pr_test = (Q[ev] * n[ev, None]).sum(0) / n[ev].sum()
    tvd = lambda pr: float(np.average(0.5 * np.abs(Q[mixed] - pr).sum(1), weights=n[mixed]))
    # block bootstrap of the mixed-TVD gain
    bpx = int(5000 / px); nbx = Wd // bpx + 1
    rr, cc = np.nonzero(B > 0); bb = B[rr, cc]
    cr = np.bincount(bb, rr, nb) / np.maximum(n, 1); ccn = np.bincount(bb, cc, nb) / np.maximum(n, 1)
    blk = (cr // bpx).astype(int) * nbx + (ccn // bpx).astype(int)
    m = B > 0
    def tvd_bags(run):
        with rasterio.open(f"runs/{run}/prob.tif") as s: P = s.read().argmax(0)
        c = np.zeros((nb, K)); np.add.at(c, (B[m], P[m]), 1); return 0.5 * np.abs(Q - c / np.maximum(n, 1)[:, None]).sum(1)
    seeds = [s for s in range(3) if Path(f"runs/{A}_v2_llp_s{s}/prob.tif").exists() and Path(f"runs/{A}_v2_dominant_s{s}/prob.tif").exists()]
    d = np.mean([tvd_bags(f"{A}_v2_dominant_s{s}") - tvd_bags(f"{A}_v2_llp_s{s}") for s in seeds], 0)
    idx = np.nonzero(mixed)[0]; df = pd.DataFrame({"blk": blk[idx], "wd": d[idx] * n[idx], "w": n[idx]}).groupby("blk").sum()
    est = df.wd.sum() / df.w.sum(); bs = []
    for _ in range(2000):
        sm = df.sample(len(df), replace=True, random_state=int(rng.integers(1 << 30))); bs.append(sm.wd.sum() / sm.w.sum())
    res[A] = dict(sets=sets, constrained_single_group_share=cons_single, bag_rule=bag_rule,
                  prior_mixed_tvd_train=tvd(pr_train), prior_mixed_tvd_test=tvd(pr_test),
                  gain_mixed=dict(estimate=float(est), ci95=[float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))],
                                  n_blocks=int(len(df)), seeds=seeds, block_positive_share=float((df.wd > 0).mean())))
    print(A, json.dumps(res[A], indent=1), flush=True)
json.dump(res, open(out, "w"), indent=1)
