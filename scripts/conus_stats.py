"""CONUS area per landform group and map-unit purity under legend v1 (landform only) and v2 (landscape-aware)."""
import sys, glob
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from legend import classify, resolve, GROUPS

df = pd.concat(pd.read_parquet(f) for f in sorted(glob.glob("data/conus/components_*.parquet")))
df["muacres"] = pd.to_numeric(df.muacres, errors="coerce"); df["comppct_r"] = pd.to_numeric(df.comppct_r, errors="coerce")
df = df.dropna(subset=["muacres", "comppct_r"])
df["acres"] = df.muacres * df.comppct_r / 100
df["g_v1"] = [classify(t) if isinstance(t, str) and t else "UNK" for t in df.landform]
res = [resolve(lf, ls) for lf, ls in zip(df.landform, df.landscape)]
df["g_v2"] = [r[0] for r in res]; df["rule_v2"] = [r[1] for r in res]
tot = df.acres.sum()
print(f"components {len(df):,}  map units {df.mukey.nunique():,}  area {tot/1e6:,.0f} M acres")
print("v2 rule usage (% area):", (df.groupby("rule_v2").acres.sum() / tot * 100).round(1).to_dict())
tab = pd.DataFrame({v: df.groupby(f"g_{v}").acres.sum() / tot * 100 for v in ("v1", "v2")}).fillna(0).round(2)
tab["description"] = [GROUPS.get(g, "no landform described") for g in tab.index]
print(tab.sort_values("v2", ascending=False).to_string())
for v in ("v1", "v2"):
    known = df[df[f"g_{v}"] != "UNK"]
    g = known.groupby(["mukey", f"g_{v}"]).comppct_r.sum().unstack(fill_value=0)
    share = g.div(g.sum(1), axis=0)
    mu_ac = df.groupby("mukey").muacres.first().reindex(share.index)
    s2 = np.sort(share.values, 1)
    n_ge2 = (s2[:, -2] > 0) if s2.shape[1] > 1 else np.zeros(len(s2), bool)
    n_ge2_15 = (s2[:, -2] >= 0.15) if s2.shape[1] > 1 else n_ge2
    pure = s2[:, -1] >= 0.85
    a = mu_ac.sum()
    print(f"{v}: area in map units with >=2 groups {100*mu_ac[n_ge2].sum()/a:.1f}% | >=2 groups each >=15% {100*mu_ac[n_ge2_15].sum()/a:.1f}% | pure (>=85% one group) {100*mu_ac[pure].sum()/a:.1f}%")
tab.to_csv("data/legend/conus_group_area_v1_v2.csv")
