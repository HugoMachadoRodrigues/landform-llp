"""Aggregate per-region evaluation CSVs across seeds: mean +- sd per region x model, and paired LLP - dominant differences."""
import sys, glob, re
from pathlib import Path
import pandas as pd
runs = Path(sys.argv[1] if len(sys.argv) > 1 else "runs")
frames = []
for f in glob.glob(str(runs / "eval_*_v2_runs.csv")):
    frames.append(pd.read_csv(f))
df = pd.concat(frames).drop_duplicates("run")
m = df.run.str.extract(r"^(?P<region>[A-Z]{2}\d{3})_v2_(?P<model>llp|dominant)_s(?P<seed>\d+)$")
df = pd.concat([m, df], axis=1).dropna(subset=["region"])
metrics = ["pure_acc", "pure_f1_macro", "pure_f1_present", "constrained_acc", "tvd_hard", "tvd_hard_multi", "tvd_prior_multi"]
summ = df.groupby(["region", "model"])[metrics].agg(["mean", "std"]).round(4)
print(summ.to_string())
w = df.pivot_table(index=["region", "seed"], columns="model", values=metrics)
diff = pd.DataFrame({k: w[(k, "llp")] - w[(k, "dominant")] for k in metrics})
d = diff.groupby("region").agg(["mean", "std"]).round(4)
print("\nPaired difference LLP - dominant (negative TVD = LLP better):"); print(d.to_string())
summ.to_csv(runs / "summary_by_region.csv"); d.to_csv(runs / "paired_diff_by_region.csv")
