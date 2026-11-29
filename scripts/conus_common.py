"""Shared CONUS helpers: map-unit labels and the global spatial block split (used by train/predict/eval)."""
import numpy as np, pandas as pd

def load_labels(pct_csv, min_known=0.5):
    pct = pd.read_csv(pct_csv, index_col="mukey")
    classes = [c for c in pct.columns if c not in ("UNK", "OTHER")]
    known = pct[classes].sum(1); tot = pct.sum(1)
    q = pct[classes].div(known.replace(0, np.nan), axis=0).fillna(0).astype("float32")
    w = (known / tot).fillna(0).astype("float32"); w[w < min_known] = 0
    mu_index = pd.Series(np.arange(1, len(pct) + 1), index=pct.index)  # 0 = unknown map unit
    QM = np.vstack([np.zeros((1, len(classes)), "float32"), q.values]); WM = np.concatenate([[0], w.values]).astype("float32")
    return classes, mu_index, QM, WM

class Split:
    """Global square blocks over CONUS (EPSG:5070); a fixed random share is held out."""
    def __init__(self, block_km=25.0, test_frac=0.2, split_seed=0):
        self.bk = block_km * 1000
        self.nx = len(np.arange(-2.4e6, 2.3e6, self.bk)); self.ny = len(np.arange(0.2e6, 3.2e6, self.bk))
        nb = self.nx * self.ny
        self.test_blocks = np.random.default_rng(split_seed).choice(np.arange(nb), int(nb * test_frac), replace=False)
        self.is_test = np.zeros(nb, bool); self.is_test[self.test_blocks] = True
    def block(self, cx, cy):
        bx = np.floor((np.asarray(cx) + 2.4e6) / self.bk).astype(int).clip(0, self.nx - 1)
        by = np.floor((np.asarray(cy) - 0.2e6) / self.bk).astype(int).clip(0, self.ny - 1)
        return by * self.nx + bx
    def test(self, cx, cy): return self.is_test[self.block(cx, cy)]

def tile_bags(d, mu_index, WM, split):
    """Per-bag arrays for one tile: mu (row in QM), cnt, test flag, train flag."""
    bc = pd.read_csv(d / "bags.csv")
    nmax = int(bc.bag.max()) + 1 if len(bc) else 1
    mu = np.zeros(nmax, "int64"); mu[bc.bag] = mu_index.reindex(bc.mukey).fillna(0).astype("int64").values
    cnt = np.zeros(nmax, "float32"); cnt[bc.bag] = bc.n
    test = np.ones(nmax, bool); test[bc.bag] = split.test(bc.cx.values, bc.cy.values)
    train = (~test) & (WM[mu] > 0)
    return mu, cnt, test, train
