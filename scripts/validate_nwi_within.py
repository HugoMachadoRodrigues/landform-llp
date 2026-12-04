"""Within-polygon placement check against the National Wetlands Inventory (NWI), complementing validate_nwi.py.

usage: validate_nwi_within.py TAG OUT_CSV [PILOT ...]
validate_nwi.py pools pixels of all selected polygons, so its AUC mixes two skills: knowing WHICH polygons hold wetlands
(composition) and knowing WHERE inside a polygon they are (placement). This script isolates placement:
  - selection as in validate_nwi.py: held-out polygons whose map unit lists WET as a minor group (0 < q_WET < 0.5),
    pixels with NWI code 0 (upland) or 1-2 (palustrine wetland, pond); only polygons with both kinds of pixel are kept;
  - auc_within : per-polygon AUC of P(WET) for NWI wetland pixels, averaged over polygons weighted by pixel count;
  - topk_hit   : in each polygon, the k = round(q_WET * n) pixels with the highest P(WET), i.e. each model places
                 exactly the wetland area the survey states; the share of those pixels that NWI maps as wetland;
  - topk_enrichment : topk_hit divided by the hit rate of random placement within the same polygons, sum_p k_p f_p / sum_p k_p,
                      where f_p is the NWI wetland share of polygon p (1 = random placement within polygons).
Paired LLP - dominant (and LLP - DSMART) differences get a 95% interval from a bootstrap over held-out 5 km blocks;
LLP with the L1 loss is also compared with LLP without entropy, which shares its lambda = 0 (separate random stream).
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd, rasterio

tag, out = sys.argv[1], Path(sys.argv[2]); pilots = sys.argv[3:] or ["IA169", "NJ037", "FL001"]
rng = np.random.default_rng(0); rng2 = np.random.default_rng(1); rows, boot = [], []


def per_polygon(poly, y, score, qw):
    """Per-polygon AUC (Mann-Whitney) and top-k hits for one score vector; returns a DataFrame indexed by polygon."""
    df = pd.DataFrame({"p": poly, "y": y, "s": score})
    df["r"] = df.groupby("p").s.rank(method="average")                  # ranks within polygon, for the AUC
    df["o"] = df.groupby("p").s.rank(method="first", ascending=False)  # 1 = highest P(WET), for top-k
    g = df.groupby("p"); n = g.size(); n1 = g.y.sum(); n0 = n - n1
    auc = (df[df.y == 1].groupby("p").r.sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
    k = np.maximum(np.round(qw[n.index.values] * n), 1)
    hit = df[df.o <= k.reindex(df.p).values].groupby("p").y.sum()
    return pd.DataFrame({"n": n, "n1": n1, "auc": auc, "k": k, "hit": hit.reindex(n.index).fillna(0), "chance": k * n1 / n})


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
    m = sel[B] & np.isin(N, [0, 1, 2]); poly = B[m]; y = np.isin(N[m], [1, 2]).astype(int)
    # keep polygons that contain both NWI wetland and upland pixels
    n1 = np.bincount(poly, y, nb); nn = np.bincount(poly, minlength=nb); both = (n1 > 0) & (n1 < nn)
    keep = both[poly]; poly, y = poly[keep], y[keep]
    rr, cc = np.nonzero(m); rr, cc = rr[keep], cc[keep]
    bpx = int(5000 / px); nbx = B.shape[1] // bpx + 1
    cr = np.bincount(poly, rr, nb) / np.maximum(np.bincount(poly, minlength=nb), 1)
    ccn = np.bincount(poly, cc, nb) / np.maximum(np.bincount(poly, minlength=nb), 1)
    blk_of = (cr // bpx).astype(int) * nbx + (ccn // bpx).astype(int)
    base = y.mean()
    print(A, f"{len(y)} px in {both.sum()} polygons with NWI wetland and upland; NWI wetland share {base:.3f}", flush=True)
    per = {}
    for meth in ["llp", "dominant", "dsmart", "soft", "llp_noent", "llp_l1"]:
        for s in range(3):
            run = Path(f"runs/{A}_{tag}_{meth}_s{s}")
            if not (run / "prob.tif").exists(): continue
            with rasterio.open(run / "prob.tif") as src: pw = src.read(kw + 1)[m][keep]
            t = per_polygon(poly, y, pw, qw); per[(meth, s)] = t
            hit = t.hit.sum() / t.k.sum(); chance = t.chance.sum() / t.k.sum()
            rows.append(dict(pilot=A, method=meth, seed=s, n_poly=len(t), n_px=int(t.n.sum()), nwi_share=base,
                             auc_within=np.average(t.auc, weights=t.n), topk_hit=hit, topk_chance=chance, topk_enrichment=hit / chance,
                             topk_enrichment_pooled_share=hit / base))
    # block bootstrap of paired differences (seeds averaged within polygon)
    def mean_over_seeds(meth):
        ts = [per[(meth, s)] for s in range(3) if (meth, s) in per]
        return pd.concat(ts).groupby(level=0)[["n", "auc", "k", "hit", "chance"]].mean() if ts else None
    for ref, other in [("llp", o) for o in ["dominant", "dsmart", "soft", "llp_noent", "llp_l1"]] + [("llp_l1", "llp_noent")]:
        L, O = mean_over_seeds(ref), mean_over_seeds(other)
        if L is None or O is None: continue
        rg = rng if ref == "llp" else rng2
        d = pd.DataFrame({"blk": blk_of[L.index.values], "n": L.n, "k": L.k,
                          "dauc": (L.auc - O.auc) * L.n, "dhit": L.hit - O.hit}).groupby("blk").sum()
        stat = lambda x: (x.dauc.sum() / x.n.sum(), x.dhit.sum() / x.k.sum())
        est = stat(d); bs = np.array([stat(d.sample(len(d), replace=True, random_state=int(rg.integers(1 << 30)))) for _ in range(2000)])
        boot.append(dict(pilot=A, comparison=f"{ref}-{other}", n_blocks=len(d),
                         auc_within_diff=est[0], auc_lo=np.quantile(bs[:, 0], 0.025), auc_hi=np.quantile(bs[:, 0], 0.975),
                         topk_hit_diff=est[1], hit_lo=np.quantile(bs[:, 1], 0.025), hit_hi=np.quantile(bs[:, 1], 0.975)))
df = pd.DataFrame(rows); df.to_csv(out, index=False)
print(df.groupby(["pilot", "method"])[["n_poly", "auc_within", "topk_hit", "topk_chance", "topk_enrichment", "topk_enrichment_pooled_share"]].mean().round(3).to_string())
bt = pd.DataFrame(boot); bt.to_csv(out.with_name(out.stem + "_diff.csv"), index=False); print(bt.round(3).to_string(index=False))
