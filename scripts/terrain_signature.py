"""Terrain signature of each genetic group: distribution of the 14 covariates on near-pure map units across CONUS.

usage: terrain_signature.py PCT_CSV OUT_NPZ [BLOCKS_PER_TILE]
A random sample of 128 x 128 pixel blocks is read from every CONUS tile. Pixels are kept if the stated composition of
their map unit has one group >= 85% and at least half of the unit is described (the near-pure rule of eval_conus.py).
Writes quantiles (5, 25, 50, 75, 95%) per group and covariate, the pooled quantiles, histograms and pixel counts.
"""
import json, os, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from conus_common import load_labels

T = Path(os.environ.get("GEOMORPH_DATA", Path.home() / "GeomorphData")) / "conus/tiles"
classes, mu_index, QM, WM = load_labels(sys.argv[1])
nb = int(sys.argv[3]) if len(sys.argv) > 3 else 16
rng = np.random.default_rng(0)
lab = np.where((QM.max(1) >= 0.85) & (WM > 0), QM.argmax(1), -1)
X, Y, used = [], [], 0
for d in sorted(T.iterdir()):
    if not (d / "cov_blk.npy").exists(): continue
    bands = json.load(open(d / "meta.json"))["bands"]
    C = np.load(d / "cov_blk.npy", mmap_mode="r"); B = np.load(d / "bags_blk.npy", mmap_mode="r")
    bc = pd.read_csv(d / "bags.csv")
    if not len(bc): continue
    mu = np.zeros(int(bc.bag.max()) + 1, "int64"); mu[bc.bag] = mu_index.reindex(bc.mukey).fillna(0).astype("int64").values
    n0, n1 = B.shape[:2]
    for k in rng.choice(n0 * n1, nb, replace=False):
        i, j = divmod(int(k), n1); b = np.asarray(B[i, j])
        y = np.where(b > 0, lab[mu[np.clip(b, 0, len(mu) - 1)]], -1)
        r, c = np.nonzero(y >= 0)
        if not len(r): continue
        s = rng.random(len(r)) < 0.2                       # thin: neighbouring pixels are redundant; keeps area proportions
        if not s.any(): continue
        X.append(np.asarray(C[i, j])[:, r[s], c[s]].T.astype("float32")); Y.append(y[r[s], c[s]]); used += 1
X, Y = np.concatenate(X), np.concatenate(Y)
ok = np.isfinite(X).all(1); X, Y = X[ok], Y[ok]
print(X.shape, used, "blocks"); q = [.05, .25, .5, .75, .95]
Q = np.full((len(classes), len(bands), 5), np.nan); H = np.zeros((len(classes), len(bands), 80))
LOG = [b in ("slope", "relief_250m", "relief_1000m", "hand") for b in bands]   # histograms of these are of log10(x + 0.1)
XT = np.where(LOG, np.log10(np.clip(X, 0, None) + 0.1), X); lo, hi = np.quantile(XT, .005, 0), np.quantile(XT, .995, 0)
for g in range(len(classes)):
    m = Y == g
    if m.sum() < 200: continue
    Q[g] = np.quantile(X[m], q, 0).T
    for v in range(len(bands)): H[g, v] = np.histogram(np.clip(XT[m, v], lo[v], hi[v]), 80, (lo[v], hi[v]))[0]
np.savez(sys.argv[2], classes=classes, bands=bands, Q=Q, H=H, lo=lo, hi=hi, log=LOG, n=np.bincount(Y, minlength=len(classes)),
         pooled=np.quantile(X, q, 0).T, sd=X.std(0))
for g, c in enumerate(classes): print(f"{c:8s}{(Y == g).sum():9d}", np.round(Q[g, :, 2], 2))
print(bands)
