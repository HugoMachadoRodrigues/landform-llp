"""Re-layout tile arrays into contiguous 128x128 blocks for fast random-window reads during training.

usage: conus_block.py TILES_ROOT [N_PROC]
Writes TILE/cov_blk.npy (nby, nbx, C, 128, 128) float16 (NaN padding) and TILE/bags_blk.npy (nby, nbx, 128, 128) int32 (0 padding).
A strided (C,H,W) memmap pulls ~57 MB of pages per 256x256x14 window; the blocked layout reads ~4 MB.
"""
import sys, json
from pathlib import Path
from multiprocessing import Pool
import numpy as np

B = 128

def block(a, fill):
    *lead, H, W = a.shape; nby, nbx = -(-H // B), -(-W // B)
    out = np.full((*lead, nby * B, nbx * B), fill, a.dtype); out[..., :H, :W] = a
    out = out.reshape(*lead, nby, B, nbx, B)
    return np.ascontiguousarray(np.moveaxis(out, [-4, -2], [0, 1]))  # (nby, nbx, *lead, B, B)

def one(d):
    if (d / "bags_blk.npy").exists(): return d.name
    cov = np.load(d / "cov.npy"); np.save(d / "cov_blk.tmp.npy", block(cov, np.float16(np.nan))); del cov
    (d / "cov_blk.tmp.npy").rename(d / "cov_blk.npy")
    np.save(d / "bags_blk.tmp.npy", block(np.load(d / "bags.npy"), 0)); (d / "bags_blk.tmp.npy").rename(d / "bags_blk.npy")
    return d.name

if __name__ == "__main__":
    root = Path(sys.argv[1]); nproc = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    ds = [m.parent for m in sorted(root.glob("*/meta.json")) if not json.load(open(m)).get("empty")]
    with Pool(nproc) as p:
        for k, n in enumerate(p.imap_unordered(one, ds), 1):
            if k % 25 == 0: print(k, "/", len(ds), flush=True)
    print("done", flush=True)
