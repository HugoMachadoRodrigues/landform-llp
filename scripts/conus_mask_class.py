"""Mask the predicted class band to land: drop pixels outside gNATSGO (mukey 0) and water map units (>=50% 'Water' components).

usage: conus_mask_class.py TILES_ROOT RUN_DIR [N_PROC]
Writes RUN_DIR/class_masked/TILE.tif (uint8, 1..K, 0 = nodata/water).
"""
import sys, glob, json
from pathlib import Path
from multiprocessing import Pool
import numpy as np, pandas as pd, rasterio

root, run = Path(sys.argv[1]), Path(sys.argv[2]); nproc = int(sys.argv[3]) if len(sys.argv) > 3 else 6
od = run / "class_masked"; od.mkdir(exist_ok=True)
comp = pd.concat([pd.read_parquet(f, columns=["mukey", "compname", "comppct_r"]) for f in glob.glob("data/conus/components_*.parquet")])
comp["water"] = comp["compname"].str.match(r"^\s*water\b(?!\s+table)", case=False, na=False)
comp["comppct_r"] = pd.to_numeric(comp.comppct_r, errors="coerce").fillna(0)
wp = comp[comp.water].groupby("mukey").comppct_r.sum()
WATER = set(int(m) for m in wp[wp >= 50].index)
print(len(WATER), "water map units", flush=True)

def one(f):
    t = f.stem; o = od / f"{t}.tif"
    if o.exists(): return t
    bags = np.load(root / t / "bags.npy"); mk = pd.read_csv(root / t / "bags.csv", usecols=["bag", "mukey"])
    lut = np.zeros(bags.max() + 1, bool)
    ok = mk.mukey.astype("int64").map(lambda m: m != 0 and m not in WATER).to_numpy()
    lut[mk.bag.to_numpy()[ok]] = True
    with rasterio.open(f) as s:
        prof = s.profile; c = s.read(s.count)
    c[~lut[bags]] = 0
    prof.update(count=1, nodata=0, compress="zstd", zstd_level=1, num_threads=2)
    with rasterio.open(o, "w", **prof) as d: d.write(c, 1); d.set_band_description(1, "class")
    return t

if __name__ == "__main__":
    fs = sorted((run / "pred").glob("*.tif"))
    with Pool(nproc) as p:
        for k, t in enumerate(p.imap_unordered(one, fs), 1):
            if k % 25 == 0: print(k, "/", len(fs), flush=True)
    print("done")
