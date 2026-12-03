"""Train one CONUS landform model (LLP or dominant-label baseline) on 30 m gNATSGO tiles.

usage: train_conus.py TILES_ROOT {llp,dominant} OUT_DIR [--iters N] [--seed S]
Tiles come from conus_tile.py (cov.npy, bags.npy, bags.csv, meta.json).  Labels: map-unit group composition
(legend v2) from --pct.  Spatial hold-out: --block_km blocks, --test_frac of them, chosen with --split_seed;
a polygon belongs to the block of its centroid.
"""
import argparse, json, time, threading, queue
from pathlib import Path
import numpy as np, pandas as pd, torch, torch.nn.functional as F
import segmentation_models_pytorch as smp
import sys; sys.path.insert(0, str(Path(__file__).parent))
from conus_common import load_labels, Split, tile_bags

p = argparse.ArgumentParser()
p.add_argument("root"); p.add_argument("mode", choices=["llp", "dominant"]); p.add_argument("out")
p.add_argument("--iters", type=int, default=20000); p.add_argument("--seed", type=int, default=0)
p.add_argument("--split_seed", type=int, default=0); p.add_argument("--block_km", type=float, default=25.0)
p.add_argument("--test_frac", type=float, default=0.2); p.add_argument("--tile", type=int, default=256)
p.add_argument("--batch", type=int, default=16); p.add_argument("--pct", default="data/conus/mu_group_pct_v2_conus.csv")
p.add_argument("--lam_ent", type=float, default=0.02); p.add_argument("--min_known", type=float, default=0.5)
p.add_argument("--min_pix", type=int, default=455)  # ~41 ha at 30 m (same area as 4096 px at 10 m)
p.add_argument("--lr", type=float, default=1e-3); p.add_argument("--workers", type=int, default=6)
a = p.parse_args()
root, out = Path(a.root), Path(a.out); out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(a.seed); torch.manual_seed(a.seed)
dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")

# ---------- labels + spatial split (shared with predict/eval) ----------
classes, mu_index, QM, WM = load_labels(a.pct, a.min_known)
split = Split(a.block_km, a.test_frac, a.split_seed); test_blocks = split.test_blocks

# ---------- tiles ----------
tiles = []
for m in sorted(root.glob("*/meta.json")):
    meta = json.load(open(m))
    if meta.get("empty") or meta.get("mu_valid", 0) < 0.01: continue
    d = m.parent; mu, cnt, test, train = tile_bags(d, mu_index, WM, split)
    lab_px = float(cnt[train].sum())
    if lab_px == 0: continue
    blk = (d / "bags_blk.npy").exists()  # contiguous 128x128 blocks from conus_block.py (~14x less IO per window)
    tiles.append(dict(dir=d, blk=blk, cov=np.load(d / ("cov_blk.npy" if blk else "cov.npy"), mmap_mode="r"),
                      bags=np.load(d / ("bags_blk.npy" if blk else "bags.npy"), mmap_mode="r"),
                      H=meta["height"], W=meta["width"], mu=mu, cnt=cnt, train=train, test=test, lab_px=lab_px))
print(f"{len(tiles)} tiles, classes {classes}", flush=True)
tw = np.array([t["lab_px"] for t in tiles]); tw /= tw.sum()
names = json.load(open(tiles[0]["dir"] / "meta.json"))["bands"]

# robust normalization from a random subsample of tiles
BLK = 128
def window(t, key, i, j, T):
    a = t[key]
    if not t["blk"]: return np.asarray(a[..., i:i + T, j:j + T])
    by, bx, oy, ox = i // BLK, j // BLK, i % BLK, j % BLK; ny, nx = (oy + T - 1) // BLK + 1, (ox + T - 1) // BLK + 1
    w = np.asarray(a[by:by + ny, bx:bx + nx])  # (ny, nx, [C,] B, B)
    w = np.moveaxis(w, [0, 1], [-4, -2]).reshape(*w.shape[2:-2], w.shape[0] * BLK, w.shape[1] * BLK)
    return w[..., oy:oy + T, ox:ox + T]

smp_ = []
for t in rng.choice(tiles, min(40, len(tiles)), replace=False):
    c = window(t, "cov", 0, 0, min(t["H"], t["W"]))[:, ::23, ::23].astype("float32").reshape(len(names), -1)
    smp_.append(c[:, np.isfinite(c).all(0)])
smp_ = np.concatenate(smp_, 1)
med = np.median(smp_, 1); iqr = np.subtract(*np.percentile(smp_, [75, 25], axis=1)) + 1e-6
json.dump({"classes": classes, "bands": names, "med": med.tolist(), "iqr": iqr.tolist(), "args": vars(a),
           "tiles": [t["dir"].name for t in tiles], "test_blocks": sorted(int(x) for x in test_blocks)},
          open(out / "meta.json", "w"), indent=1)
MED = torch.tensor(med, dtype=torch.float32)[:, None, None]; IQR = torch.tensor(iqr, dtype=torch.float32)[:, None, None]

def sample_batch(r):
    T = a.tile; xs_, bs_, Q_, W_, C_, TR_ = [], [], [], [], [], []; off = 0
    while len(xs_) < a.batch:
        t = tiles[r.choice(len(tiles), p=tw)]; H, W = t["H"], t["W"]
        i, j = r.integers(0, H - T), r.integers(0, W - T)
        b = window(t, "bags", i, j, T)
        if t["train"][b].mean() < 0.3: continue
        x = torch.from_numpy(window(t, "cov", i, j, T).astype("float32"))
        x = torch.nan_to_num((x - MED) / IQR, nan=0.0).clamp(-10, 10)
        u, inv = np.unique(b, return_inverse=True)
        bs_.append(torch.from_numpy((inv.reshape(T, T) + off).astype("int64"))); xs_.append(x)
        Q_.append(QM[t["mu"][u]]); W_.append(WM[t["mu"][u]]); C_.append(t["cnt"][u]); TR_.append(t["train"][u]); off += len(u)
    x = torch.stack(xs_); b = torch.stack(bs_)
    if r.random() < 0.5: x, b = x.flip(-1), b.flip(-1)
    if r.random() < 0.5: x, b = x.flip(-2), b.flip(-2)
    k = int(r.integers(4)); x, b = torch.rot90(x, k, (-2, -1)), torch.rot90(b, k, (-2, -1))
    cat = lambda L, dt: torch.from_numpy(np.concatenate(L).astype(dt))
    return x, b, cat(Q_, "float32"), cat(W_, "float32"), cat(C_, "float32"), cat(TR_, "bool")

# background prefetch (data reading is CPU/IO; training is on the GPU)
qq = queue.Queue(maxsize=6)
def producer(seed):
    r = np.random.default_rng(seed)
    while True: qq.put(sample_batch(r))
ck = out / "ckpt.pt"  # full training state every 1000 iterations, so a run killed by a GPU (MPS) error resumes
st = torch.load(ck, map_location="cpu", weights_only=False) if ck.exists() else None
ss = st["it"] * 1000 if st else 0  # a resumed run draws new batches instead of replaying the first ones
for k in range(a.workers): threading.Thread(target=producer, args=(a.seed * 100 + k + ss,), daemon=True).start()

def llp_loss(logits, b, Q, Wt, Ct, TR):
    P = logits.softmax(1); N, K = P.shape[:2]
    pf = P.permute(0, 2, 3, 1).reshape(-1, K); bf = b.reshape(-1)
    keep = TR[bf]; pf, bf = pf[keep], bf[keep]
    nb = Q.shape[0]; bc = bf.cpu()
    n = torch.zeros(nb).index_add_(0, bc, torch.ones(len(bc)))
    pm = (torch.zeros(nb, K).index_add_(0, bc, pf.cpu()) / n.clamp(min=1)[:, None]).to(dev); n = n.to(dev)
    frac = n / Ct.clamp(min=1)
    w = Wt * TR.float() * ((frac >= 0.5) | (n >= a.min_pix)).float() * torch.sqrt(n)
    kl = (Q * (torch.log(Q + 1e-8) - torch.log(pm + 1e-8))).sum(1)
    ent = -(pf * torch.log(pf + 1e-8)).sum(1).mean()
    return (w * kl).sum() / (w.sum() + 1e-8) + a.lam_ent * ent

def dominant_loss(logits, b, Q, Wt, Ct, TR):
    y = Q.argmax(1)[b]; m = (TR & (Wt > 0))[b]
    return F.cross_entropy(logits, torch.where(m, y, torch.full_like(y, -100)), ignore_index=-100)

model = smp.Unet("resnet18", encoder_weights=None, in_channels=len(names), classes=len(classes)).to(dev)
opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=1e-4)
sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=a.lr, total_steps=a.iters, pct_start=0.05)
lossf = llp_loss if a.mode == "llp" else dominant_loss
t0 = time.time(); log = []; start = 1
if st:
    model.load_state_dict(st["model"]); opt.load_state_dict(st["opt"]); sched.load_state_dict(st["sched"])
    start, log = st["it"] + 1, st["log"]; t0 -= st["elapsed"]
    print(f"resumed from iteration {st['it']}", flush=True)
for it in range(start, a.iters + 1):
    x, b, Q, Wt, Ct, TR = qq.get()
    x, b, Q, Wt, Ct, TR = x.to(dev), b.to(dev), Q.to(dev), Wt.to(dev), Ct.to(dev), TR.to(dev)
    loss = lossf(model(x), b, Q, Wt, Ct, TR)
    opt.zero_grad(); loss.backward(); opt.step(); sched.step()
    if it % 100 == 0:
        log.append((it, float(loss))); print(f"[{a.mode}] it {it} loss {float(loss):.4f} {time.time()-t0:.0f}s", flush=True)
    if it % 1000 == 0:
        torch.save(dict(model=model.state_dict(), opt=opt.state_dict(), sched=sched.state_dict(), it=it, log=log,
                        elapsed=time.time() - t0), out / "ckpt.tmp"); (out / "ckpt.tmp").replace(ck)
    if it % 5000 == 0: torch.save(model.state_dict(), out / "model.pt")
torch.save(model.state_dict(), out / "model.pt"); pd.DataFrame(log, columns=["iter", "loss"]).to_csv(out / "loss.csv", index=False)
print("done", time.time() - t0)
