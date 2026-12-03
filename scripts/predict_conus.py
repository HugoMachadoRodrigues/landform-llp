"""Predict landform-group probabilities for every CONUS tile with a trained model.

usage: predict_conus.py TILES_ROOT RUN_DIR [--test_only]
Writes RUN_DIR/pred/TILE.tif: uint8 probabilities x 250 (one band per class) + band K+1 = argmax class (1..K, 0 = no data).
--test_only skips windows without held-out polygons (enough for evaluation of the baseline).
"""
import sys, json, time
from pathlib import Path
import numpy as np, rasterio, torch
from rasterio.transform import Affine
import segmentation_models_pytorch as smp
sys.path.insert(0, str(Path(__file__).parent))
from conus_common import load_labels, Split, tile_bags

root, run = Path(sys.argv[1]), Path(sys.argv[2]); test_only = "--test_only" in sys.argv
meta = json.load(open(run / "meta.json")); A = meta["args"]; classes = meta["classes"]; K = len(classes)
dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
model = smp.Unet("resnet18", encoder_weights=None, in_channels=len(meta["bands"]), classes=K).to(dev)
model.load_state_dict(torch.load(run / "model.pt", map_location=dev)); model.eval()
MED = torch.tensor(meta["med"], dtype=torch.float32)[:, None, None]; IQR = torch.tensor(meta["iqr"], dtype=torch.float32)[:, None, None]
_, mu_index, QM, WM = load_labels(A["pct"], A["min_known"]); split = Split(A["block_km"], A["test_frac"], A["split_seed"])
od = run / "pred"; od.mkdir(exist_ok=True)
T = A["tile"]; S = 3 * T // 4  # same window as training: with 512 px the networks responded to the position inside the window
win = torch.from_numpy(np.outer(np.hanning(T) + 1e-3, np.hanning(T) + 1e-3).astype("float32"))
t0 = time.time()
for n_t, m in enumerate(sorted(root.glob("*/meta.json"))):
    tm = json.load(open(m))
    if tm.get("empty"): continue
    d = m.parent; f = od / f"{d.name}.tif"
    if f.exists(): continue
    cov = np.load(d / "cov.npy", mmap_mode="r"); bags = np.load(d / "bags.npy", mmap_mode="r"); H, W = bags.shape
    if test_only: _, _, test, _ = tile_bags(d, mu_index, WM, split); test[0] = False
    acc = torch.zeros(K, H, W); ws = torch.zeros(H, W)
    with torch.no_grad():
        for i in list(range(0, H - T, S)) + [H - T]:
            for j in list(range(0, W - T, S)) + [W - T]:
                if test_only and not test[np.asarray(bags[i:i + T, j:j + T])].any(): continue
                x = torch.from_numpy(np.asarray(cov[:, i:i + T, j:j + T], dtype="float32"))
                valid = torch.isfinite(x).all(0)
                if not valid.any(): continue
                x = torch.nan_to_num((x - MED) / IQR, nan=0.0).clamp(-10, 10)
                pr = model(x[None].to(dev)).softmax(1)[0].cpu()
                acc[:, i:i + T, j:j + T] += pr * win; ws[i:i + T, j:j + T] += win
    prob = acc / ws.clamp(min=1e-6)
    nodata = (ws == 0) | ~torch.from_numpy(np.isfinite(np.asarray(cov[0], dtype="float32")))
    cls = (prob.argmax(0) + 1).to(torch.uint8); cls[nodata] = 0
    pu8 = (prob * 250).round().clamp(0, 250).to(torch.uint8); pu8[:, nodata] = 255
    prof = dict(driver="GTiff", width=W, height=H, count=K + 1, dtype="uint8", crs="EPSG:5070",
                transform=Affine(*tm["transform"]), compress="zstd", zstd_level=1, num_threads="all_cpus", tiled=True, blockxsize=512, blockysize=512, BIGTIFF="IF_SAFER")
    tmp = f.with_suffix(".part")  # renamed when complete, so a crash never leaves a partial tile that a retry would skip
    with rasterio.open(tmp, "w", **prof) as dst:
        dst.write(pu8.numpy(), list(range(1, K + 1))); dst.write(cls.numpy(), K + 1)
        for k, c in enumerate(classes, 1): dst.set_band_description(k, c)
        dst.set_band_description(K + 1, "class")
    tmp.replace(f)
    print(f"{n_t} {d.name} {time.time()-t0:.0f}s", flush=True)
print("done", time.time() - t0)
