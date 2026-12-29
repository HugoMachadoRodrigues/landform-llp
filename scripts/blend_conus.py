"""Remove tile seams from predict_conus.py output: classify across tile borders and blend the neighbouring predictions.

usage: blend_conus.py TILES_ROOT RUN_DIR [--test_only] [--tiles FILE]
predict_conus.py classifies each tile alone, so at a border the network has no context and the drainage covariates change
with the tile they were computed in. Here each tile is also classified R px beyond its border, with its own drainage
covariates (conus_hydro_buffer.py) and the terrain covariates of its neighbours. Within R px of a border the final
probability is the weighted mean of the overlapping tile predictions, with weights that change linearly from 1 (R px inside
the own tile) through 0.5 (border) to 0 (R px beyond it). Farther inside, RUN_DIR/pred is not changed.
RUN_DIR/pred must hold a copy of the predict_conus.py output; its tiles are updated in place. RUN_DIR/ring holds the border
predictions until all neighbours have used them; RUN_DIR/blended/TILE marks finished tiles, so a rerun continues.
--test_only computes only windows with held-out polygons (as in predict_conus.py). --tiles limits the run to listed tiles.
"""
import sys, json, time
from pathlib import Path
import numpy as np, rasterio, torch
from rasterio.windows import Window
import segmentation_models_pytorch as smp
sys.path.insert(0, str(Path(__file__).parent))
from conus_common import load_labels, Split, tile_bags

root, run = Path(sys.argv[1]), Path(sys.argv[2]); test_only = "--test_only" in sys.argv
only = set(open(sys.argv[sys.argv.index("--tiles") + 1]).read().split()) if "--tiles" in sys.argv else None
BUF, R, BATCH = 200, 128, 8   # 6 km buffer, 3.84 km blending half-width
HYD = ["twi", "hand", "log_acc", "depr_depth"]
meta = json.load(open(run / "meta.json")); A = meta["args"]; K = len(meta["classes"]); bands = meta["bands"]
hyd_i = [bands.index(n) for n in HYD]; ter_i = [i for i in range(len(bands)) if i not in hyd_i]
dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
model = smp.Unet("resnet18", encoder_weights=None, in_channels=len(bands), classes=K).to(dev)
model.load_state_dict(torch.load(run / "model.pt", map_location=dev)); model.eval()
MED = torch.tensor(meta["med"], dtype=torch.float32)[:, None, None]; IQR = torch.tensor(meta["iqr"], dtype=torch.float32)[:, None, None]
_, mu_index, QM, WM = load_labels(A["pct"], A["min_known"]); split = Split(A["block_km"], A["test_frac"], A["split_seed"])
T = A["tile"]; S = 3 * T // 4; h = np.hanning(T) + 1e-3; win = np.outer(h, h).astype("float32")

info = {}
for m in root.glob("*/meta.json"):
    j = json.load(open(m))
    if j.get("empty"): continue
    b = [int(v) for v in m.parent.name.split("_")[1:]]
    info[(b[0], b[1])] = dict(id=m.parent.name, W=j["width"], H=j["height"], c0=round(j["transform"][2] / 30), r0=round(-j["transform"][5] / 30))  # national 30 m grid
if only: info = {k: v for k, v in info.items() if v["id"] in only}
key = {v["id"]: k for k, v in info.items()}
def touch(a, b): return (a["r0"] <= b["r0"] + b["H"] and b["r0"] <= a["r0"] + a["H"] and a["c0"] <= b["c0"] + b["W"] and b["c0"] <= a["c0"] + a["W"])
NB = {k: [q for q in info if q != k and touch(info[k], info[q])] for k in info}   # tiles that share a border or a corner (tile sizes vary)
def neigh(k): return NB[k]

def overlap(a, pa, b, pb):
    """Slices of the common area of tile a (padded by pa) and tile b (padded by pb), in the arrays of a and of b."""
    r0, r1 = max(a["r0"] - pa, b["r0"] - pb), min(a["r0"] + a["H"] + pa, b["r0"] + b["H"] + pb)
    c0, c1 = max(a["c0"] - pa, b["c0"] - pb), min(a["c0"] + a["W"] + pa, b["c0"] + b["W"] + pb)
    if r0 >= r1 or c0 >= c1: return None
    f = lambda t, p: (slice(r0 - t["r0"] + p, r1 - t["r0"] + p), slice(c0 - t["c0"] + p, c1 - t["c0"] + p))
    return f(a, pa), f(b, pb)

def starts(n):  # padded coordinates: the windows of predict_conus.py near each border plus two that reach beyond it
    reg = list(range(0, n - T, S)) + [n - T]
    s = [-BUF, -R] + reg + [n - T + R, n - T + BUF]
    return [(v + BUF, v < R or v + T > n - R) for v in s]

def ramp(n):    # weight of a tile at pixel centres from -R to n+R: 0 -> 1 across the border
    x = np.arange(-R, n + R) + 0.5
    return np.clip(np.minimum(x + R, n + R - x) / (2 * R), 0, 1).astype("float32")

def ring(k):
    """Probabilities of tile k within R px of its border, on both sides: four strips (north, south, west, east)."""
    a = info[k]; d = root / a["id"]; H, W = a["H"], a["W"]
    X = np.full((len(bands), H + 2 * BUF, W + 2 * BUF), np.nan, "float16")
    tst = np.zeros(X.shape[1:], bool)
    for q in neigh(k) + [k]:
        b = info[q]; db = root / b["id"]; o = overlap(a, BUF, b, 0)
        if o is None: continue
        c = np.load(db / "cov.npy", mmap_mode="r"); sa, sb = o
        if q == k: X[(slice(None),) + sa] = c[(slice(None),) + sb]
        else:
            sub = np.asarray(c[(slice(None),) + sb]); X[np.ix_(ter_i, range(sa[0].start, sa[0].stop), range(sa[1].start, sa[1].stop))] = sub[ter_i]
        if test_only:
            _, _, t, _ = tile_bags(db, mu_index, WM, split); t[0] = False
            tst[sa] = t[np.asarray(np.load(db / "bags.npy", mmap_mode="r")[sb])]
    z = np.load(d / "hydro_buf.npz"); out = np.zeros(X.shape[1:], bool)
    for n, sl in dict(north=np.s_[:BUF, :], south=np.s_[-BUF:, :], west=np.s_[BUF:BUF + H, :BUF], east=np.s_[BUF:BUF + H, -BUF:]).items():
        for i, f in zip(hyd_i, z[n]): X[(i,) + sl] = f
    nod = ~np.isfinite(X[0]); X[:, nod] = np.nan
    Hp, Wp = H + 2 * R, W + 2 * R; B2 = 2 * R; o = BUF - R
    boxes = dict(north=(0, 0, B2, Wp), south=(Hp - B2, 0, Hp, Wp), west=(0, 0, Hp, B2), east=(0, Wp - B2, Hp, Wp))
    acc = {n: np.zeros((K, y1 - y0, x1 - x0), "float32") for n, (y0, x0, y1, x1) in boxes.items()}
    ws = {n: np.zeros(v.shape[1:], "float32") for n, v in acc.items()}
    # windows that leave the tile must be mostly on data, so the outer limit of the country is not classified from empty windows
    inside = lambda i, j: BUF <= i <= BUF + H - T and BUF <= j <= BUF + W - T
    jobs = [(i, j) for i, bi in starts(H) for j, bj in starts(W) if (bi or bj) and np.isfinite(X[0, i:i + T, j:j + T]).mean() > (0 if inside(i, j) else 0.5)
            and (not test_only or tst[i:i + T, j:j + T].any())]
    with torch.no_grad():
        for s in range(0, len(jobs), BATCH):
            jb = jobs[s:s + BATCH]
            x = torch.from_numpy(np.stack([X[:, i:i + T, j:j + T] for i, j in jb]).astype("float32"))
            x = torch.nan_to_num((x - MED) / IQR, nan=0.0).clamp(-10, 10)
            P = model(x.to(dev)).softmax(1).cpu().numpy()
            for (i, j), p in zip(jb, P):
                i -= o; j -= o
                for n, (y0, x0, y1, x1) in boxes.items():
                    a0, a1, b0, b1 = max(i, y0), min(i + T, y1), max(j, x0), min(j + T, x1)
                    if a0 >= a1 or b0 >= b1: continue
                    w = win[a0 - i:a1 - i, b0 - j:b1 - j]
                    acc[n][:, a0 - y0:a1 - y0, b0 - x0:b1 - x0] += p[:, a0 - i:a1 - i, b0 - j:b1 - j] * w; ws[n][a0 - y0:a1 - y0, b0 - x0:b1 - x0] += w
    res = {n: (acc[n] / np.maximum(ws[n], 1e-6)).astype("float16") for n in acc}
    for n in res: res[n][:, ws[n] == 0] = np.nan
    return res, len(jobs)

def finish(k):
    """Blend the rings of tile k and its neighbours and update the prediction of tile k."""
    a = info[k]; H, W = a["H"], a["W"]
    fr = dict(north=(0, 0, R, W), south=(H - R, 0, H, W), west=(R, 0, H - R, R), east=(R, W - R, H - R, W))
    num = {n: np.zeros((K, y1 - y0, x1 - x0), "float32") for n, (y0, x0, y1, x1) in fr.items()}; den = {n: np.zeros(v.shape[1:], "float32") for n, v in num.items()}
    for q in neigh(k) + [k]:
        b = info[q]; wy, wx = ramp(b["H"]), ramp(b["W"]); Hp, Wp = len(wy), len(wx); oy, ox = b["r0"] - a["r0"] - R, b["c0"] - a["c0"] - R  # ring origin in tile a
        B2 = 2 * R; box = dict(north=(0, 0, B2, Wp), south=(Hp - B2, 0, Hp, Wp), west=(B2, 0, Hp - B2, B2), east=(B2, Wp - B2, Hp - B2, Wp))
        Z = {n: np.load(run / "ring" / f"{b['id']}_{n}.npy", mmap_mode="r") for n in box}
        for n, (y0, x0, y1, x1) in fr.items():
            for m, (v0, u0, v1, u1) in box.items():   # disjoint parts of the neighbour's ring
                a0, a1, b0, b1 = max(y0, v0 + oy), min(y1, v1 + oy), max(x0, u0 + ox), min(x1, u1 + ox)
                if a0 >= a1 or b0 >= b1: continue
                base = 0 if m in ("west", "east") else v0
                p = np.asarray(Z[m][:, a0 - oy - base:a1 - oy - base, b0 - ox - u0:b1 - ox - u0], dtype="float32")
                w = np.outer(wy[a0 - oy:a1 - oy], wx[b0 - ox:b1 - ox]); w = np.where(np.isfinite(p[0]), w, 0)
                sl = np.s_[a0 - y0:a1 - y0, b0 - x0:b1 - x0]; num[n][(slice(None),) + sl] += np.nan_to_num(p) * w; den[n][sl] += w
    with rasterio.open(run / "pred" / f"{a['id']}.tif", "r+") as ds:
        for n, (y0, x0, y1, x1) in fr.items():
            wd = Window(x0, y0, x1 - x0, y1 - y0); old = ds.read(window=wd)
            ok = (den[n] > 0) & (old[K] > 0)      # no-data mask as in predict_conus.py
            pr = num[n] / np.maximum(den[n], 1e-6)
            old[:K, ok] = np.clip(np.round(pr[:, ok] * 250), 0, 250).astype("uint8"); old[K][ok] = pr[:, ok].argmax(0) + 1
            ds.write(old, window=wd)
    (run / "blended" / a["id"]).touch()

if __name__ == "__main__":
    for n in ("ring", "blended"): (run / n).mkdir(exist_ok=True)
    t0 = time.time(); order = sorted(info, key=lambda k: (-k[1], k[0]))
    done = {k for k in order if (run / "blended" / info[k]["id"]).exists()}
    rf = lambda k: [run / "ring" / f"{info[k]['id']}_{n}.npy" for n in ("north", "south", "west", "east")]
    have = {k for k in order if all(f.exists() for f in rf(k))}
    for i, k in enumerate(order):
        need = [q for q in neigh(k) + [k] if q not in done]
        if need and k not in have:
            while not (root / info[k]["id"] / "hydro_buf.npz").exists(): time.sleep(20)   # may still be computed in parallel
            res, nj = ring(k)
            for f, n in zip(rf(k), ("north", "south", "west", "east")): np.save(f.with_suffix(".tmp.npy"), res[n]); f.with_suffix(".tmp.npy").replace(f)
            have.add(k); print(f"{i} {info[k]['id']} {nj} windows {time.time()-t0:.0f}s", flush=True)
        for q in neigh(k) + [k]:
            if q not in done and all(v in have for v in neigh(q) + [q]): finish(q); done.add(q)
        for q in list(have):   # rings that no unfinished tile needs
            if all(v in done for v in neigh(q) + [q]): [f.unlink(missing_ok=True) for f in rf(q)]
    print("done", len(done), "of", len(info), f"{time.time()-t0:.0f}s")
