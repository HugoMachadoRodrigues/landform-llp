"""Map-unit landform-group composition (legend v2) for every CONUS SSURGO map unit -> data/conus/mu_group_pct_v2_conus.csv"""
import sys, glob
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from get_ssurgo import proportions
comp = pd.concat(pd.read_parquet(f) for f in sorted(glob.glob("data/conus/components_*.parquet")))
comp["mukey"] = pd.to_numeric(comp.mukey).astype("int64")
p = proportions(comp, "v2"); p.to_csv("data/conus/mu_group_pct_v2_conus.csv")
print(p.shape, (p.sum() / p.values.sum() * 100).round(1).sort_values(ascending=False).to_dict())
