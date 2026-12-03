"""Redo the inference of saved pilot models whose prob.tif was made with another window than the training one.

usage: repredict.py RUN_DIR [RUN_DIR ...]   (runs with the infer_window tag equal to the training window are skipped)
"""
import sys, json
from pathlib import Path
import numpy as np, rasterio, torch
import segmentation_models_pytorch as smp
BUILD = {"unet_r18": lambda c, k: smp.Unet("resnet18", encoder_weights=None, in_channels=c, classes=k),
         "unet_r34": lambda c, k: smp.Unet("resnet34", encoder_weights=None, in_channels=c, classes=k),
         "deeplabv3p_r18": lambda c, k: smp.DeepLabV3Plus("resnet18", encoder_weights=None, in_channels=c, classes=k),
         "segformer_b0": lambda c, k: smp.Segformer("mit_b0", encoder_weights=None, in_channels=c, classes=k)}
dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu"); fail = 0
last = (None, None)
for run in map(Path, sys.argv[1:]):
    if not (run / "model.pt").exists() or not (run / "loss.csv").exists(): print("skip (unfinished)", run.name); continue
    meta = json.load(open(run / "meta.json")); A = meta["args"]; K = len(meta["classes"]); T = A["tile"]; S = 3 * T // 4
    if (run / "prob.tif").exists():
        with rasterio.open(run / "prob.tif") as s:
            if s.tags().get("infer_window") == str(T): continue
    key = (A["aoi"], tuple(meta["med"]), tuple(meta["iqr"]))
    if last[0] != key:
        with rasterio.open(Path(A["aoi"]) / "covariates.tif") as s: X = s.read().astype("float32")
        med, iqr = (np.array(meta[k], "float32")[:, None, None] for k in ("med", "iqr"))
        last = (key, torch.from_numpy(np.nan_to_num((X - med) / iqr, nan=0.0).clip(-10, 10).astype("float32"))); del X
    Xt = last[1]; C, H, W = Xt.shape
    model = BUILD[A.get("arch", "unet_r18")](C, K).to(dev); model.load_state_dict(torch.load(run / "model.pt", map_location=dev)); model.eval()
    acc = np.zeros((K, H, W), "float32"); ws = np.zeros((H, W), "float32")
    win = np.outer(np.hanning(T) + 1e-3, np.hanning(T) + 1e-3).astype("float32")
    with torch.no_grad():
        for i in list(range(0, H - T, S)) + [H - T]:
            for j in list(range(0, W - T, S)) + [W - T]:
                acc[:, i:i + T, j:j + T] += model(Xt[None, :, i:i + T, j:j + T].to(dev)).softmax(1)[0].cpu().numpy() * win
                ws[i:i + T, j:j + T] += win
    with rasterio.open(Path(A["aoi"]) / "bags.tif") as s: prof = s.profile
    prof.update(count=K, dtype="float32", nodata=None, compress="deflate")
    with rasterio.open(run / "prob.part", "w", **prof) as d:
        d.write(acc / ws); d.update_tags(infer_window=T, infer_stride=S)
        for k, c in enumerate(meta["classes"], 1): d.set_band_description(k, c)
    (run / "prob.part").replace(run / "prob.tif"); print("done", run.name, flush=True)
