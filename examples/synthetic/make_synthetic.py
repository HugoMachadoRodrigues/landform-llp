"""Build a small synthetic survey area whose true landforms are known, in the same format as a real pilot.

usage: python examples/synthetic/make_synthetic.py OUT_DIR [--size 600] [--seed 0]

The landscape (10 m pixels, EPSG:5070) has three settings:
  * a till plain (GL_TILL) dotted with closed depressions (WET) west of a meandering valley,
  * the valley itself: a floodplain (FLU_FP) flanked by a stream-terrace step (FLU_TR),
  * rolling hills (UPL) east of the valley.

Like a soil survey, the map knows only *map units*: Voronoi polygons grouped by setting, each map unit carrying the
share of every landform inside it (rounded to 5 %, as surveyors do). Where each landform is inside a polygon is
never written to the labels. It is kept in truth.tif so that the example can check placement, which the real
survey cannot.

Writes OUT_DIR/{dem10.tif, mupolygon.gpkg, mu_group_pct_v3.csv, truth.tif, truth_classes.json}.
"""
import argparse, json
from pathlib import Path
import numpy as np, pandas as pd, geopandas as gpd, rasterio
from rasterio import features
from rasterio.transform import from_origin
from scipy import ndimage as ndi
from shapely.geometry import shape

p = argparse.ArgumentParser(); p.add_argument("out"); p.add_argument("--size", type=int, default=600)
p.add_argument("--seed", type=int, default=0); a = p.parse_args()
out = Path(a.out); out.mkdir(parents=True, exist_ok=True); rng = np.random.default_rng(a.seed)
N, RES = a.size, 10.0
yy, xx = np.mgrid[0:N, 0:N].astype("float32")

# --- landscape geometry -------------------------------------------------------------------------------------------
cx = N / 2 + 0.13 * N * np.sin(2 * np.pi * yy / N * 1.5)          # valley axis (meanders north-south)
d = xx - cx                                                       # signed distance to the axis (px)
FP, TR = 0.065 * N, 0.115 * N                                     # floodplain and terrace half-widths
west, east = d < -TR, d > TR

z = 300.0 - 0.004 * yy * RES / 10                                 # gentle regional slope to the south
z += np.where(np.abs(d) < FP, 0.0, np.where(np.abs(d) < TR, 3.0, 3.0 + 0.04 * (np.abs(d) - TR)))  # valley floor, terrace, walls
hills = 12 * (np.sin(xx / N * 9) * np.cos(yy / N * 7) + 1) * np.clip((d - TR) / (0.1 * N), 0, 1)
z += np.where(east, hills, 0)
z += np.where(west, 0.8 * np.sin(xx / N * 13 + 1) * np.sin(yy / N * 11), 0)    # low swells of the till plain
pits = np.zeros_like(z)                                           # closed depressions on the till plain
for _ in range(int(0.0009 * N * N)):
    px, py = rng.uniform(0, N), rng.uniform(0, N)
    if px - (N / 2 + 0.13 * N * np.sin(2 * np.pi * py / N * 1.5)) > -TR - 15: continue
    r = rng.uniform(8, 16); dep = rng.uniform(1.5, 3.0)
    pits = np.minimum(pits, -dep * np.exp(-((xx - px) ** 2 + (yy - py) ** 2) / (2 * (r / 2) ** 2)))
z += pits
z += ndi.gaussian_filter(rng.normal(0, 0.15, z.shape), 2)          # survey-grade roughness

# --- true landforms -----------------------------------------------------------------------------------------------
CLASSES = ["GL_TILL", "WET", "FLU_FP", "FLU_TR", "UPL"]
truth = np.where(np.abs(d) < FP, 2, np.where(np.abs(d) < TR, 3, np.where(east, 4, np.where(pits < -0.5, 1, 0)))).astype("uint8")

# --- map-unit polygons: Voronoi cells grouped by setting ----------------------------------------------------------
seeds = rng.uniform(0, N, (int(N * N / 2500), 2))                # about one delineation per 25 ha
cell = np.argmin(((yy[..., None] - seeds[:, 0]) ** 2 + (xx[..., None] - seeds[:, 1]) ** 2), axis=-1).astype("int32") + 1
setting = np.where(np.abs(d) < TR, 2, np.where(east, 3, 1))       # 1 plain, 2 valley, 3 hills
MUKEY = {1: 9001, 2: 9002, 3: 9003}
cell_setting = {c: int(np.bincount(setting[cell == c]).argmax()) for c in np.unique(cell)}
mu = np.vectorize(lambda c: MUKEY[cell_setting[c]])(cell)
poly_id = cell                                                    # every Voronoi cell is one delineation
tr = from_origin(200000.0, 2100000.0, RES, RES)
geoms = [(shape(g), int(v)) for g, v in features.shapes(poly_id, transform=tr)]
gdf = gpd.GeoDataFrame({"poly": [v for _, v in geoms]}, geometry=[g for g, _ in geoms], crs="EPSG:5070")
first = {int(pid): int(mu[poly_id == pid][0]) for pid in np.unique(poly_id)}
gdf["mukey"] = gdf.poly.map(first)
gdf[["mukey", "geometry"]].to_file(out / "mupolygon.gpkg", driver="GPKG")

# --- map-unit composition, rounded to 5 % (what a survey would publish) -------------------------------------------
rows = []
for m in MUKEY.values():
    frac = np.bincount(truth[mu == m], minlength=len(CLASSES)) / (mu == m).sum()
    pct = np.round(frac * 20) * 5; pct[np.argmax(pct)] += 100 - pct.sum()
    rows.append([m] + pct.astype(int).tolist() + [0])
pd.DataFrame(rows, columns=["mukey"] + CLASSES + ["UNK"]).to_csv(out / "mu_group_pct_v3.csv", index=False)

prof = dict(driver="GTiff", width=N, height=N, count=1, crs="EPSG:5070", transform=tr, compress="deflate")
with rasterio.open(out / "dem10.tif", "w", dtype="float32", nodata=-9999.0, **prof) as s: s.write(z.astype("float32"), 1)
with rasterio.open(out / "truth.tif", "w", dtype="uint8", **prof) as s: s.write(truth, 1)
json.dump({"classes": CLASSES}, open(out / "truth_classes.json", "w"))
print(pd.read_csv(out / "mu_group_pct_v3.csv").to_string(index=False))
print(f"{len(gdf)} polygons in {len(MUKEY)} map units; truth shares:",
      {c: round(float((truth == i).mean()), 3) for i, c in enumerate(CLASSES)})
