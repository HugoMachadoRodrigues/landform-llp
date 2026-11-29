"""Legend v3 compositions for every CONUS map unit -> data/conus/mu_group_pct_v3_conus.csv.
Components with one representative landform use it; components with several use the hierarchy-aware rule
(legend.resolve_records) on the records in data/conus/multi_landform."""
import sys, glob
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from legend import resolve, resolve_records
comp = pd.concat(pd.read_parquet(f) for f in sorted(glob.glob("data/conus/components_*.parquet"))).drop_duplicates("cokey")
comp["mukey"] = pd.to_numeric(comp.mukey).astype("int64"); comp["comppct_r"] = pd.to_numeric(comp.comppct_r, errors="coerce").fillna(0)
multi = pd.concat(pd.read_parquet(f) for f in sorted(glob.glob("data/conus/multi_landform/*.parquet"))).drop_duplicates()
recs = {ck: list(zip(x.geomfeatid, x.existsonfeat, x.landform)) for ck, x in multi.groupby("cokey")}
g, rule = [], []
for ck, lf, ls in zip(comp.cokey, comp.landform, comp.landscape):
    r = resolve_records(recs[ck], ls) if ck in recs else resolve(lf, ls)
    g.append(r[0]); rule.append(r[1])
comp["group"] = g; comp["rule"] = rule; comp.loc[comp.group == "ANTH", "group"] = "OTHER"
p = comp.pivot_table(index="mukey", columns="group", values="comppct_r", aggfunc="sum", fill_value=0)
p.to_csv("data/conus/mu_group_pct_v3_conus.csv")
comp["acres"] = pd.to_numeric(comp.muacres, errors="coerce") * comp.comppct_r / 100
print("rule use (% area):", (comp.groupby("rule").acres.sum() / comp.acres.sum() * 100).round(2).to_dict())
print("group area (%):", (comp.groupby("group").acres.sum() / comp.acres.sum() * 100).round(2).sort_values(ascending=False).to_dict())
