"""Train a landform segmentation network from SSURGO map-unit proportions (LLP) or dominant labels (baseline B1).

usage: train.py AOI_DIR {llp,llp_noent,llp_l1,soft,dominant} OUT_DIR [--arch A] [--iters N] [--seed S]
Inputs in AOI_DIR: covariates.tif, bags.tif, bags.csv, mu_group_pct.csv
"""
import argparse, json, time, os
from pathlib import Path
import numpy as np, pandas as pd, rasterio, torch, torch.nn.functional as F
import segmentation_models_pytorch as smp

p = argparse.ArgumentParser()
MODES = ["llp", "llp_noent", "llp_l1", "soft", "dominant"]
p.add_argument("aoi"); p.add_argument("mode", choices=MODES); p.add_argument("out")
# modes: llp (bag KL + entropy, ours), llp_noent (bag KL only = DLLP), llp_l1 (bag TVD/L1 proportion loss),
#        soft (pixel CE against the bag composition as a soft target), dominant (pixel CE on the dominant group)
p.add_argument("--arch", default="unet_r18", choices=["unet_r18", "unet_r34", "deeplabv3p_r18", "segformer_b0"])
p.add_argument("--iters", type=int, default=3000); p.add_argument("--seed", type=int, default=0)
p.add_argument("--split_seed", type=int, default=0)  # fixed across training seeds -> paired comparisons
p.add_argument("--tile", type=int, default=256); p.add_argument("--batch", type=int, default=16)
p.add_argument("--block_km", type=float, default=5.0); p.add_argument("--test_frac", type=float, default=0.2)
p.add_argument("--pct", default="mu_group_pct.csv"); p.add_argument("--lam_ent", type=float, default=0.02); p.add_argument("--min_known", type=float, default=0.5); p.add_argument("--min_pix", type=int, default=4096)
a = p.parse_args()
aoi, out = Path(a.aoi), Path(a.out); out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(a.seed); torch.manual_seed(a.seed)
dev = torch.device("mps" if torch.backends.mps.is_available() and not os.environ.get("FORCE_CPU") else "cpu")

# ---------- data ----------
with rasterio.open(aoi / "covariates.tif") as s:
    X = s.read().astype("float32"); names = list(s.descriptions); res = s.res[0]
with rasterio.open(aoi / "bags.tif") as s:
    B = s.read(1).astype("int64")
valid = np.isfinite(X).all(0) & (B > 0)
med = np.nanmedian(X[:, valid][:, ::50], axis=1); iqr = np.subtract(*np.nanpercentile(X[:, valid][:, ::50], [75, 25], axis=1)) + 1e-6
X = np.nan_to_num((X - med[:, None, None]) / iqr[:, None, None], nan=0.0).clip(-10, 10).astype("float32")

pct = pd.read_csv(aoi / a.pct, index_col="mukey")
classes = [c for c in pct.columns if c != "UNK"]
known = pct[classes].sum(1)
q_mu = pct[classes].div(known.replace(0, np.nan), axis=0).fillna(0)
w_mu = (known / pct.sum(1)).fillna(0)
bags = pd.read_csv(aoi / "bags.csv")
nb = int(B.max()) + 1
Q = np.zeros((nb, len(classes)), "float32"); Wb = np.zeros(nb, "float32")
Q[bags.bag.values] = q_mu.reindex(bags.mukey).fillna(0).values
Wb[bags.bag.values] = w_mu.reindex(bags.mukey).fillna(0).values
Wb[Wb < a.min_known] = 0.0                                   # skip bags that are mostly undescribed

# spatial blocks -> train/test
H, W = B.shape; bpx = int(a.block_km * 1000 / res)
blk = (np.arange(H)[:, None] // bpx) * (W // bpx + 1) + (np.arange(W)[None, :] // bpx)
ub = np.unique(blk); test_blocks = set(np.random.default_rng(a.split_seed).choice(ub, int(len(ub) * a.test_frac), replace=False).tolist())
# assign each bag to the block of its centroid
rr, cc = np.nonzero(B > 0); bb = B[rr, cc]
cnt = np.bincount(bb, minlength=nb); cr = np.bincount(bb, rr, nb) / np.maximum(cnt, 1); ccn = np.bincount(bb, cc, nb) / np.maximum(cnt, 1)
bag_block = blk[cr.astype(int).clip(0, H - 1), ccn.astype(int).clip(0, W - 1)]
bag_test = np.isin(bag_block, list(test_blocks)); bag_test[0] = True
np.save(out / "bag_test.npy", bag_test); np.save(out / "bag_count.npy", cnt)
json.dump({"classes": classes, "bands": names, "med": med.tolist(), "iqr": iqr.tolist(), "args": vars(a),
           "test_blocks": sorted(int(t) for t in test_blocks)}, open(out / "meta.json", "w"), indent=1)
train_bag = (~bag_test) & (Wb > 0)
dom = Q.argmax(1)

Xt = torch.from_numpy(X); Bt = torch.from_numpy(B)
Qt = torch.from_numpy(Q).to(dev); Wt = torch.from_numpy(Wb).to(dev); Ct = torch.from_numpy(cnt.astype("float32")).to(dev)
TRc = torch.from_numpy(train_bag); TRt = TRc.to(dev); Dt = torch.from_numpy(dom).to(dev)

def sample_batch():
    T = a.tile; xs, bs = [], []
    while len(xs) < a.batch:
        i, j = rng.integers(0, H - T), rng.integers(0, W - T)
        b = Bt[i:i + T, j:j + T]
        if (TRc[b.flatten()].float().mean() < 0.3): continue   # need mostly train pixels
        xs.append(Xt[:, i:i + T, j:j + T]); bs.append(b)
    x = torch.stack(xs).to(dev); b = torch.stack(bs).to(dev)
    if rng.random() < 0.5: x, b = x.flip(-1), b.flip(-1)
    if rng.random() < 0.5: x, b = x.flip(-2), b.flip(-2)
    k = int(rng.integers(4)); x, b = torch.rot90(x, k, (-2, -1)), torch.rot90(b, k, (-2, -1))
    return x, b

def llp_loss(logits, b):
    P = logits.softmax(1)                                    # N,K,T,T
    N, K = P.shape[:2]
    pf = P.permute(0, 2, 3, 1).reshape(-1, K); bf = b.reshape(-1)
    keep = TRt[bf]
    pf, bf = pf[keep], bf[keep]
    # bags are tile-local: offset id by sample index so the same polygon in two tiles is two bags
    sid = torch.arange(N, device=dev).repeat_interleave(b.shape[1] * b.shape[2])[keep]
    key = bf * N + sid
    uk, inv = torch.unique(key, return_inverse=True)
    # per-bag sums on CPU: MPS index_add_ serializes when few huge bags collect most pixels (CA794: 2.8 s -> 0.03 s/iter)
    ic = inv.cpu()
    n = torch.zeros(len(uk)).index_add_(0, ic, torch.ones(len(ic)))
    pm = (torch.zeros(len(uk), K).index_add_(0, ic, pf.cpu()) / n[:, None]).to(dev); n = n.to(dev)
    bag = uk // N
    frac = n / Ct[bag]                                       # share of the polygon inside this tile
    # a bag counts if most of the polygon is in the tile, or if the in-tile part is large enough (>= ~41 ha at 10 m)
    # to share the map unit's composition (needed for coarse surveys with very large polygons)
    w = Wt[bag] * ((frac >= 0.5) | (n >= a.min_pix)).float() * torch.sqrt(n)
    q = Qt[bag]
    if a.mode == "llp_l1":
        d = 0.5 * (q - pm).abs().sum(1)                      # TVD between bag composition and mean prediction
    else:
        d = (q * (torch.log(q + 1e-8) - torch.log(pm + 1e-8))).sum(1)
    lam = a.lam_ent if a.mode == "llp" else 0.0
    ent = -(pf * torch.log(pf + 1e-8)).sum(1).mean()
    return (w * d).sum() / (w.sum() + 1e-8) + lam * ent

def dominant_loss(logits, b):
    y = Dt[b]; m = TRt[b] & (Wt[b] > 0)
    y = torch.where(m, y, torch.full_like(y, -100))
    return F.cross_entropy(logits, y, ignore_index=-100)

def soft_loss(logits, b):
    # every pixel of a bag gets the bag composition as a soft target (label smoothing by map-unit composition)
    m = (TRt[b] & (Wt[b] > 0)).float()
    logp = logits.log_softmax(1)                              # N,K,T,T
    q = Qt[b].permute(0, 3, 1, 2)                             # N,K,T,T
    ce = -(q * logp).sum(1)
    return (ce * m).sum() / (m.sum() + 1e-8)

def build(arch, cin, k):
    if arch == "unet_r18": return smp.Unet("resnet18", encoder_weights=None, in_channels=cin, classes=k)
    if arch == "unet_r34": return smp.Unet("resnet34", encoder_weights=None, in_channels=cin, classes=k)
    if arch == "deeplabv3p_r18": return smp.DeepLabV3Plus("resnet18", encoder_weights=None, in_channels=cin, classes=k)
    if arch == "segformer_b0": return smp.Segformer("mit_b0", encoder_weights=None, in_channels=cin, classes=k)

model = build(a.arch, len(names), len(classes)).to(dev)
opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=1e-3, total_steps=a.iters, pct_start=0.1)
lossf = {"dominant": dominant_loss, "soft": soft_loss}.get(a.mode, llp_loss)
t0 = time.time(); log = []; start = 1
ck = out / "ckpt.pt"  # full training state every 250 iterations (with the sampling RNG), so a run killed by a GPU (MPS) error resumes
if ck.exists():
    st = torch.load(ck, map_location="cpu", weights_only=False)
    model.load_state_dict(st["model"]); opt.load_state_dict(st["opt"]); sched.load_state_dict(st["sched"])
    rng.bit_generator.state = st["rng"]; torch.set_rng_state(st["trng"]); start, log = st["it"] + 1, st["log"]; t0 -= st["elapsed"]
    if dev.type == "mps" and st["mrng"] is not None: torch.mps.set_rng_state(st["mrng"])
    print(f"resumed from iteration {st['it']}", flush=True)
for it in range(start, a.iters + 1):
    x, b = sample_batch()
    loss = lossf(model(x), b)
    opt.zero_grad(); loss.backward(); opt.step(); sched.step()
    if it % 100 == 0:
        log.append((it, float(loss))); print(f"[{a.mode}] it {it} loss {float(loss):.4f} {time.time()-t0:.0f}s", flush=True)
    if it % 250 == 0:
        torch.save(dict(model=model.state_dict(), opt=opt.state_dict(), sched=sched.state_dict(), it=it, log=log, rng=rng.bit_generator.state,
                        trng=torch.get_rng_state(), mrng=torch.mps.get_rng_state() if dev.type == "mps" else None, elapsed=time.time() - t0), out / "ckpt.tmp")
        (out / "ckpt.tmp").replace(ck)
torch.save(model.state_dict(), out / "model.pt")
if os.environ.get("SKIP_PRED"): raise SystemExit(0)
pd.DataFrame(log, columns=["iter", "loss"]).to_csv(out / "loss.csv", index=False)

# ---------- inference (sliding window, overlap-averaged) ----------
# same window as training: with a larger window the networks respond to the position inside it (block pattern in the map)
model.eval(); T, S = a.tile, 3 * a.tile // 4; K = len(classes)
acc = np.zeros((K, H, W), "float32"); wsum = np.zeros((H, W), "float32")
win = np.outer(np.hanning(T) + 1e-3, np.hanning(T) + 1e-3).astype("float32")
with torch.no_grad():
    for i in list(range(0, H - T, S)) + [H - T]:
        for j in list(range(0, W - T, S)) + [W - T]:
            pr = model(Xt[None, :, i:i + T, j:j + T].to(dev)).softmax(1)[0].cpu().numpy()
            acc[:, i:i + T, j:j + T] += pr * win; wsum[i:i + T, j:j + T] += win
prob = acc / wsum
with rasterio.open(aoi / "bags.tif") as s: prof = s.profile
prof.update(count=K, dtype="float32", nodata=None, compress="deflate")
with rasterio.open(out / "prob.part", "w", **prof) as d:
    d.write(prob); d.update_tags(infer_window=T, infer_stride=S)  # runs without this tag used 512/384
    for k, c in enumerate(classes, 1): d.set_band_description(k, c)
(out / "prob.part").replace(out / "prob.tif")  # complete files only
ck.unlink(missing_ok=True)
print("done", time.time() - t0)
