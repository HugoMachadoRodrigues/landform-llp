"""DSMART-style disaggregation baseline (Odgers et al., 2014): pixel-wise classification trees, no spatial context.

usage: dsmart.py AOI_DIR OUT_DIR [--seed S] [--n_real R]
For each of R realizations: draw random sample pixels inside every training polygon, give each sample a group drawn
from the polygon's map-unit composition, fit a classification tree on the 14 covariates, predict every pixel.
Group probabilities = share of realizations that predicted each group. Same spatial split and outputs as train.py
(prob.tif, bag_test.npy, bag_count.npy, meta.json), so evaluate.py scores it the same way.
"""
import argparse, json, time
from pathlib import Path
import numpy as np, pandas as pd, rasterio
from sklearn.tree import DecisionTreeClassifier

p = argparse.ArgumentParser()
p.add_argument("aoi"); p.add_argument("out")
p.add_argument("--seed", type=int, default=0); p.add_argument("--split_seed", type=int, default=0)
p.add_argument("--block_km", type=float, default=5.0); p.add_argument("--test_frac", type=float, default=0.2)
p.add_argument("--pct", default="mu_group_pct_v2.csv"); p.add_argument("--min_known", type=float, default=0.5)
p.add_argument("--n_real", type=int, default=25); p.add_argument("--px_per_sample", type=int, default=200)  # 1 sample / 2 ha at 10 m
p.add_argument("--min_samples", type=int, default=5); p.add_argument("--max_samples", type=int, default=200)
p.add_argument("--min_leaf", type=int, default=10)
a = p.parse_args()
aoi, out = Path(a.aoi), Path(a.out); out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(a.seed); t0 = time.time()

with rasterio.open(aoi / "covariates.tif") as s:
    X = s.read().astype("float32"); names = list(s.descriptions); res = s.res[0]; prof = s.profile
with rasterio.open(aoi / "bags.tif") as s:
    B = s.read(1).astype("int64")
C, H, W = X.shape
valid = np.isfinite(X).all(0) & (B > 0)

pct = pd.read_csv(aoi / a.pct, index_col="mukey")
classes = [c for c in pct.columns if c != "UNK"]; K = len(classes)
known = pct[classes].sum(1)
q_mu = pct[classes].div(known.replace(0, np.nan), axis=0).fillna(0); w_mu = (known / pct.sum(1)).fillna(0)
bags = pd.read_csv(aoi / "bags.csv"); nb = int(B.max()) + 1
Q = np.zeros((nb, K), "float64"); Wb = np.zeros(nb, "float32")
Q[bags.bag.values] = q_mu.reindex(bags.mukey).fillna(0).values
Wb[bags.bag.values] = w_mu.reindex(bags.mukey).fillna(0).values
Wb[Wb < a.min_known] = 0.0

# identical spatial split to train.py
bpx = int(a.block_km * 1000 / res)
blk = (np.arange(H)[:, None] // bpx) * (W // bpx + 1) + (np.arange(W)[None, :] // bpx)
ub = np.unique(blk); test_blocks = set(np.random.default_rng(a.split_seed).choice(ub, int(len(ub) * a.test_frac), replace=False).tolist())
rr, cc = np.nonzero(B > 0); bb = B[rr, cc]
cnt = np.bincount(bb, minlength=nb); cr = np.bincount(bb, rr, nb) / np.maximum(cnt, 1); ccn = np.bincount(bb, cc, nb) / np.maximum(cnt, 1)
bag_block = blk[cr.astype(int).clip(0, H - 1), ccn.astype(int).clip(0, W - 1)]
bag_test = np.isin(bag_block, list(test_blocks)); bag_test[0] = True
np.save(out / "bag_test.npy", bag_test); np.save(out / "bag_count.npy", cnt)
json.dump({"classes": classes, "bands": names, "args": vars(a), "test_blocks": sorted(int(t) for t in test_blocks), "method": "dsmart"},
          open(out / "meta.json", "w"), indent=1)
train_bag = (~bag_test) & (Wb > 0) & (Q.sum(1) > 0)

# pixel index per training bag (valid pixels only)
flat = np.flatnonzero(valid.ravel()); fb = B.ravel()[flat]
keep = train_bag[fb]; flat, fb = flat[keep], fb[keep]
o = np.argsort(fb, kind="stable"); flat, fb = flat[o], fb[o]
ub_, start, n_in = np.unique(fb, return_index=True, return_counts=True)
ns = np.clip(n_in // a.px_per_sample, a.min_samples, a.max_samples)
ns = np.minimum(ns, n_in)
print(f"{len(ub_)} training polygons, {ns.sum()} samples per realization", flush=True)
Xf = X.reshape(C, -1)
cum = np.cumsum(Q[ub_], 1)

vflat = np.flatnonzero(valid.ravel())
votes = np.zeros((K, len(vflat)), "uint8")
for r in range(a.n_real):
    rep = np.repeat(np.arange(len(ub_)), ns)
    pix = flat[start[rep] + (rng.random(len(rep)) * n_in[rep]).astype(int)]
    y = (rng.random(len(rep))[:, None] > cum[rep]).sum(1).clip(0, K - 1)   # group drawn from map-unit composition
    tree = DecisionTreeClassifier(min_samples_leaf=a.min_leaf, random_state=int(rng.integers(1 << 30)))
    tree.fit(Xf[:, pix].T, y)
    for i in range(0, len(vflat), 5_000_000):
        idx = vflat[i:i + 5_000_000]
        yh = tree.predict(Xf[:, idx].T).astype(int)
        votes[yh, np.arange(i, i + len(idx))] += 1
    print(f"realization {r + 1}/{a.n_real} {time.time() - t0:.0f}s", flush=True)

prob = np.zeros((K, H * W), "float32"); prob[:, vflat] = votes / a.n_real
prof.update(count=K, dtype="float32", nodata=None, compress="deflate")
with rasterio.open(out / "prob.tif", "w", **prof) as d:
    d.write(prob.reshape(K, H, W))
    for k, c in enumerate(classes, 1): d.set_band_description(k, c)
print("done", time.time() - t0)
