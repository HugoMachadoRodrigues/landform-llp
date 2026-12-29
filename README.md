# landform-llp

**Genetic landform mapping from soil-survey map-unit composition, with learning from label proportions.**

![Python 3.12](https://img.shields.io/badge/python-3.12-3776ab)
![PyTorch](https://img.shields.io/badge/PyTorch-2.x-ee4c2c)
![License: MIT](https://img.shields.io/badge/code-MIT-green)
![Data: CC BY 4.0](https://img.shields.io/badge/data-CC%20BY%204.0-lightgrey)
![Tests](https://img.shields.io/badge/tests-unittest%20%7C%20pytest-blue)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24788860.svg)](https://doi.org/10.5281/zenodo.24788860)

Soil surveys describe landforms almost everywhere in the conterminous United States (CONUS), but only as **mixtures**: a
SSURGO map unit says that a polygon is, for example, *75 % till plain and 25 % depressions*, never *where* the
depressions are. This repository trains a segmentation network on 3DEP terrain covariates using those percentages as the
only supervision (learning from label proportions, LLP), compares it with the usual dominant-label shortcut and with
DSMART, and produces a 30 m genetic landform map of CONUS with per-group probabilities.

It contains the exact code used for the paper, a synthetic example that runs the whole pipeline on a laptop CPU, the
landform crosswalk, the label tables of the pilot areas and the spatial splits.

![Graphical abstract](docs/img/graphical_abstract.png)

---

## Contents

- [The idea in one picture](#the-idea-in-one-picture)
- [How the pipeline works](#how-the-pipeline-works)
- [Quick start: the synthetic demo](#quick-start-the-synthetic-demo)
- [Usage examples](#usage-examples)
- [The landform legend](#the-landform-legend)
- [Terrain covariates](#terrain-covariates)
- [Main results](#main-results)
- [Reproducing the paper](#reproducing-the-paper)
- [The CONUS map product](#the-conus-map-product)
- [Tests and coverage](#tests-and-coverage)
- [Repository layout](#repository-layout)
- [Data sources, licences and citation](#data-sources-licences-and-citation)

---

## The idea in one picture

![LLP concept](docs/img/llp_concept.png)

A model trained on the dominant label paints the whole polygon *till plain* (b), because that is all it is ever told.
The LLP model is only asked that the **average** of its predictions over the polygon match the survey's composition (d).
To satisfy that average it has to put 25 % *depressions* somewhere, and the terrain tells it where: in the closed lows (c).
The dashed outlines are the true depressions, which exist only in the synthetic example; real surveys never record them,
which is why the paper adds an independent check against the National Wetlands Inventory.

The loss, for every polygon (*bag*) $b$ seen in a training window:

$$\bar p_b=\frac1{n_b}\sum_{i\in b}p_i,\qquad
\mathcal L_{\mathrm{LLP}}=\frac{\sum_b\omega_b\,\mathrm{KL}(q_b\,\|\,\bar p_b)}{\sum_b\omega_b}+\lambda\frac1N\sum_i H(p_i)$$

with $q_b$ the map-unit composition, $\omega_b$ a weight for label completeness and bag size, and a small entropy
term ($\lambda = 0.02$) that pushes individual pixels towards confident predictions. Details: [docs/method.md](docs/method.md).

## How the pipeline works

```mermaid
flowchart LR
  subgraph L["Labels (what the survey says)"]
    SDA[("Soil Data Access<br/>SSURGO tables")] --> LEG["legend.py<br/>394 landform terms<br/>→ 16 groups"]
    LEG --> Q["map-unit composition q<br/>known fraction w"]
  end
  subgraph G["Geometry and terrain"]
    POLY[("SSURGO polygons<br/>gNATSGO raster")] --> BAG["bags<br/>one id per polygon"]
    DEM[("3DEP DEM<br/>10 m / 30 m")] --> COV["features.py<br/>14 covariates"]
  end
  Q --> TR["train.py · train_conus.py<br/>U-Net + LLP loss<br/>(or dominant · soft · DSMART)"]
  BAG --> TR
  COV --> TR
  TR --> PRED["probabilities<br/>16 groups per pixel"]
  PRED --> EV["evaluate.py · eval_conus.py<br/>held-out 5 km / 25 km blocks"]
  PRED --> MAP[("30 m CONUS map<br/>COG + probabilities")]
  NWI[("National Wetlands<br/>Inventory")] --> VAL["validate_nwi.py<br/>placement check"]
  PRED --> VAL
```

| Step | Script | Input | Output |
|---|---|---|---|
| Landform terms → groups | [`legend.py`](scripts/legend.py) | landform and landscape terms | group per component |
| Map-unit composition | [`get_ssurgo.py`](scripts/get_ssurgo.py), [`conus_labels_v3.py`](scripts/conus_labels_v3.py) | SDA component tables | `mu_group_pct_v3.csv` (% per group per map unit) |
| DEM | [`get_dem.py`](scripts/get_dem.py) | 3DEP on Planetary Computer | `dem10.tif` |
| Covariates + bags (pilot) | [`features.py`](scripts/features.py) | `dem10.tif`, `mupolygon.gpkg` | `covariates.tif`, `bags.tif`, `bags.csv` |
| Covariates + bags (CONUS) | [`conus_tile.py`](scripts/conus_tile.py) | gNATSGO tile, 3DEP 30 m | `cov.npy`, `bags.npy`, `bags.csv` per tile |
| Training (pilot) | [`train.py`](scripts/train.py) | AOI folder | `model.pt`, `prob.tif`, `bag_test.npy`, `meta.json` |
| Training (CONUS) | [`train_conus.py`](scripts/train_conus.py), [`predict_conus.py`](scripts/predict_conus.py) | tiles | model, per-tile predictions |
| Tile borders (CONUS) | [`conus_hydro_buffer.py`](scripts/conus_hydro_buffer.py), [`blend_conus.py`](scripts/blend_conus.py) | tiles, model, predictions | predictions without steps at tile borders |
| DSMART baseline | [`dsmart.py`](scripts/dsmart.py) | AOI folder | same outputs as `train.py` |
| Evaluation | [`evaluate.py`](scripts/evaluate.py), [`eval_conus.py`](scripts/eval_conus.py) | runs | metric tables |
| Placement check | [`get_nwi.py`](scripts/get_nwi.py), [`rasterize_nwi.py`](scripts/rasterize_nwi.py), [`validate_nwi.py`](scripts/validate_nwi.py), [`validate_nwi_within.py`](scripts/validate_nwi_within.py) | NWI, runs | AUC per method |
| Statistics | [`methods_bootstrap.py`](scripts/methods_bootstrap.py), [`conus_tile_stats.py`](scripts/conus_tile_stats.py) | runs, CONUS tile tables | paired differences with bootstrap intervals |

## Quick start: the synthetic demo

The demo builds a 6 × 6 km survey area whose true landforms are known (a till plain with closed depressions, a
meandering valley with floodplain and terraces, rolling hills), writes it in the same format as a real pilot, and runs
**the same scripts as the paper** on it.

```bash
git clone <this repository> && cd landform-llp
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt            # PyTorch: pick the build for your platform from pytorch.org
make demo                                  # ≈ 15 min on a laptop CPU
```

Expected output (`demo_out/placement.csv`; numbers vary slightly with hardware and library versions):

| Method | Composition error, mixed polygons ↓ | Accuracy vs. truth ↑ | Depression placement, AUC ↑ | Terrace placement, AUC ↑ |
|---|---:|---:|---:|---:|
| Dominant-label U-Net | 0.369 | 0.614 | 0.635 | 0.683 |
| DSMART (pixel-wise) | 0.291 | 0.606 | 0.644 | 0.710 |
| **LLP U-Net** | **0.293** | **0.669** | **0.812** | **0.830** |

![Synthetic demo](docs/img/synthetic_demo.png)

The table makes the central point of the paper concrete. DSMART and LLP reach the same composition error, yet only LLP
places the depressions and terraces where they are: composition error measures *how much*, not *where*. A real survey
cannot tell these two apart, which is why the paper checks placement against an independent wetland inventory.

## Usage examples

**Classify landform terms and resolve a component** (no data needed):

```python
import sys; sys.path.insert(0, "scripts")
from legend import classify, resolve, resolve_records

classify("ground moraines")                     # 'GL_TILL'
classify("fan terraces")                        # 'PIED'   (exact override beats the 'terrace' keyword)
resolve("flats", "till plains")                 # ('GL_TILL', 'landscape')  generic landform, genetic landscape
# several representative records, nested through cogeomordesc.existsonfeat (geomfeatid, existsonfeat, term):
resolve_records([("1", "2", "rises"), ("2", "3", "marine terraces")], None)    # ('COAST', 'hierarchy')
resolve_records([("1", "2", "marshes"), ("2", "3", "marine terraces")], None)  # ('WET', 'landform')
```

**Build the labels of one survey area** (queries Soil Data Access):

```python
from get_ssurgo import components_v3, proportions_v3
comp = components_v3("IA169")          # one row per representative landform record of every component
pct = proportions_v3(comp)             # % of each landform group per map unit (rows sum to 100)
```

**Train and evaluate on a pilot area** (folder with `dem10.tif`, `mupolygon.gpkg`, `mu_group_pct_v3.csv`):

```bash
python scripts/features.py data/pilot/IA169                                   # covariates.tif, bags.tif, bags.csv
python scripts/train.py data/pilot/IA169 llp      runs/IA169_llp_s0      --seed 0 --pct mu_group_pct_v3.csv
python scripts/train.py data/pilot/IA169 dominant runs/IA169_dominant_s0 --seed 0 --pct mu_group_pct_v3.csv
python scripts/dsmart.py data/pilot/IA169 runs/IA169_dsmart_s0 --seed 0 --pct mu_group_pct_v3.csv
python scripts/evaluate.py data/pilot/IA169 runs/IA169_llp_s0 runs/IA169_dominant_s0 runs/IA169_dsmart_s0
```

Other supervision and networks: `train.py AOI {llp,llp_noent,llp_l1,soft,dominant} OUT --arch {unet_r18,unet_r34,deeplabv3p_r18,segformer_b0}`.

**Read the CONUS map** (Zenodo, [10.5281/zenodo.24797143](https://doi.org/10.5281/zenodo.24797143)):

```python
import rasterio, numpy as np
with rasterio.open("conus_landform_class_30m.tif") as src:          # uint8, 1-16 = group, 0 = no data / water
    window = rasterio.windows.from_bounds(200_000, 2_100_000, 230_000, 2_130_000, src.transform)   # EPSG:5070
    cls = src.read(1, window=window)
groups = ["COAST", "EOL", "FLU_FP", "FLU_TR", "GL_FLU", "GL_TILL", "KARST", "LAC",
          "MASS", "MTN", "PIED", "PLAIN", "TAB", "UPL", "VOLC", "WET"]           # code k -> groups[k - 1]
print({groups[k - 1]: round(float((cls == k).mean()), 3) for k in np.unique(cls) if k > 0})
```

More in [docs/data_products.md](docs/data_products.md).

## The landform legend

Sixteen modelled groups (plus OTHER and UNK, not modelled). Area shares: % of CONUS SSURGO component area, legend v3.

| Code | Group | Description | Area (%) | | Code | Group | Description | Area (%) |
|---:|---|---|---:|---|---:|---|---|---:|
| 14 | ![](docs/img/swatch/UPL.png) `UPL` | Erosional uplands | 26.62 | | 13 | ![](docs/img/swatch/TAB.png) `TAB` | Tablelands, scarps | 4.99 |
| 10 | ![](docs/img/swatch/MTN.png) `MTN` | Mountains | 10.11 | | 16 | ![](docs/img/swatch/WET.png) `WET` | Depressions, wetlands | 3.97 |
| 6 | ![](docs/img/swatch/GL_TILL.png) `GL_TILL` | Till, moraines | 8.94 | | 1 | ![](docs/img/swatch/COAST.png) `COAST` | Coastal, marine | 3.64 |
| 3 | ![](docs/img/swatch/FLU_FP.png) `FLU_FP` | Floodplains, drainageways | 8.92 | | 2 | ![](docs/img/swatch/EOL.png) `EOL` | Eolian | 3.09 |
| 11 | ![](docs/img/swatch/PIED.png) `PIED` | Fans, pediments | 6.88 | | 8 | ![](docs/img/swatch/LAC.png) `LAC` | Lacustrine, playa | 2.46 |
| 4 | ![](docs/img/swatch/FLU_TR.png) `FLU_TR` | Stream terraces | 5.47 | | 5 | ![](docs/img/swatch/GL_FLU.png) `GL_FLU` | Outwash, ice-contact | 1.98 |
| 12 | ![](docs/img/swatch/PLAIN.png) `PLAIN` | Plains (undifferentiated) | 1.28 | | 15 | ![](docs/img/swatch/VOLC.png) `VOLC` | Volcanic | 0.59 |
| 9 | ![](docs/img/swatch/MASS.png) `MASS` | Mass movement | 0.19 | | 7 | ![](docs/img/swatch/KARST.png) `KARST` | Karst | 0.06 |

No landform term (UNK): 10.70 %. Unmatched and anthropogenic (OTHER): 0.10 %. Groups are defined mainly by formative
process; UPL, MTN and TAB are physiographic and PLAIN is undifferentiated. Rules, all 394 terms and the three legend
versions: [docs/legend.md](docs/legend.md).

```mermaid
flowchart TD
  R["component with several representative<br/>landform records"] --> H{"linked through<br/>existsonfeat?"}
  H -->|yes| D["take the most specific record<br/>(deepest in the hierarchy)"]
  H -->|no| F["take the lowest geomfeatid"]
  D --> GQ{"generic group?<br/>UPL / PLAIN"}
  F --> GQ
  GQ -->|yes| P["inherit the group of the nearest<br/>genetic parent record"]
  GQ -->|no| K["keep its group"]
  P --> LS["landscape rule (v2)"]
  K --> LS
```

## Terrain covariates

![Covariates](docs/img/covariates.png)

| Group | Bands |
|---|---|
| Local form and relief | slope; profile and plan curvature; relief in 250 m and 1000 m windows |
| Relative position | elevation minus the 5 km mean; topographic position index at 50, 250, 1000, 3000 m |
| Hydrology | topographic wetness index; height above nearest drainage; log flow accumulation; depression depth |

Definitions, windows and flow routing: [docs/method.md#3-covariates](docs/method.md#3-covariates).

## Main results

Composition error (total variation distance, TVD; lower is better) on held-out **mixed** polygons, LLP against the
dominant-label U-Net. Intervals: 95 % bootstrap over held-out 5 km blocks (pilots) or 164 km tiles (CONUS).

| Area | LLP | Dominant | Difference (95 % interval) |
|---|---:|---:|---|
| IA169, Iowa (10 m) | 0.296 | 0.485 | 0.188 (0.050–0.427) |
| NJ037, New Jersey (10 m) | 0.158 | 0.225 | 0.067 (0.028–0.150) |
| FL001, Florida (10 m) | 0.507 | 0.575 | 0.068 (one held-out block, no interval) |
| CA794, California (10 m) | 0.326 | 0.388 | 0.062 (0.035–0.129) |
| CONUS (30 m) | 0.504 | 0.540 | 0.035 (0.028–0.043); LLP lower in 290 of 343 tiles |

The price is accuracy on near-pure polygons: across CONUS 0.597 for LLP against 0.643 for the dominant model, 4.6
points lower. The gain is smallest and the cost largest in the West: in the westernmost longitude band the difference
is 0.015 (−0.002 to 0.030) and the loss 7.3 points. The paper reads this as better composition, not proven placement: placement was checked only for
wetlands, against the National Wetlands Inventory.

## Reproducing the paper

![Study design](docs/img/study_area.png)

| Stage (Apple M-series laptop, one GPU job at a time) | Run time |
|---|---:|
| Pilots: LLP and dominant U-Nets, 4 areas × 3 seeds (24 runs) | ≈ 5 h |
| DSMART, 12 runs on CPU (in parallel with the GPU) | ≈ 4 h |
| CONUS: LLP training, 60 000 iterations | ≈ 6 h |
| CONUS: dominant training, 60 000 iterations | ≈ 5 h |
| CONUS: prediction, evaluation, mosaic | ≈ 3 h |
| Method comparison: 7 more configurations × 4 areas × 3 seeds (84 runs) | ≈ 18 h |

| Stage | Command | Notes |
|---|---|---|
| Legend and CONUS labels | `python scripts/conus_labels_v3.py` | needs `data/conus/components_*.parquet` (`get_conus_components.py`) and `data/conus/multi_landform/` (`get_multi_landforms.py`) |
| Pilots | `bash scripts/run_v3_queue.sh` (first block) | 4 areas × 3 seeds × {LLP, dominant} |
| DSMART | `TAG=v3 PCT=mu_group_pct_v3.csv bash scripts/run_dsmart.sh "IA169 NJ037 FL001 CA794" "0 1 2"` | CPU |
| CONUS | `ITERS=60000 RUNS=runs60k_v3w OUT=results/conus60k_v3w PCT=data/conus/mu_group_pct_v3_conus.csv bash scripts/run_conus.sh` | set `GEOMORPH_DATA` to a disk with ≈ 800 GB free (tiles 640 GB, DEM 50 GB, runs 90 GB) |
| Tile borders | `RUNS=runs60k_v3b FROM=runs60k_v3w OUT=results/conus60k_v3b zsh scripts/run_blend.sh` | after CONUS; blends the predictions of adjacent tiles, no retraining |
| Method comparison | `TAG=v3 PCT=mu_group_pct_v3.csv bash scripts/run_methods.sh "IA169 NJ037 FL001 CA794" "0 1 2"` | |
| Placement check | `get_nwi.py` → `rasterize_nwi.py` → `validate_nwi.py v3 results/nwi_v3.csv` | NWI through the USFWS map service |
| Statistics | `methods_bootstrap.py`, `conus_tile_stats.py`, `validate_nwi_within.py` | block and tile bootstraps, placement inside polygons |
| Figures | `fig_*.py`, `graphical_abstract.py` | one script per figure; `terrain_signature.py` and `transects.py` prepare the data of two of them |

Step-by-step instructions, expected files and run times: [docs/reproduce.md](docs/reproduce.md).

## The CONUS map product

Archived on Zenodo as a dataset of its own: [10.5281/zenodo.24797143](https://doi.org/10.5281/zenodo.24797143)
(version 1.1.0, CC BY 4.0; all versions: [10.5281/zenodo.24791166](https://doi.org/10.5281/zenodo.24791166)).
Version 1.1.0 was made before the tile borders were blended and shows steps along them. The map without them, on which the
CONUS results above are based, differs in 0.57 % of the mapped pixels and is planned as version 1.2.0.

![CONUS map](docs/img/conus_map.png)

| File | Content |
|---|---|
| `conus_landform_class_30m.tif` | Cloud-optimised GeoTIFF, EPSG:5070, 30 m, uint8: most probable group (codes above), 0 = no data or water map unit |
| `probabilities/<tile>.tif` | per gNATSGO tile (357), 17 bands uint8: 16 group probabilities × 250 in code order (255 = no data), then the most probable code (1–16, 0 = no data). In four zip archives by region (`probabilities_{east,interior,midsouth,west}.zip`, 66 GB in all), located by `probability_tile_index.geojson` |
| `legend.csv` | code, group, description, colour, area shares, held-out F1 |
| `style_*.qml`, `style_*.clr` | QGIS and ArcGIS colour styles |
| `accuracy_*` | held-out evaluation tables and the training configuration |

Four groups (KARST, MASS, PLAIN, VOLC) were essentially not learned (F1 ≤ 0.006 on held-out near-pure polygons); their
bands are released for completeness but should not be used as maps. Details: [docs/data_products.md](docs/data_products.md).

## Tests and coverage

```bash
make test-fast        # unit tests, seconds
make test             # + end-to-end pipeline on a synthetic area (CPU, ~2 min)
make coverage         # line coverage report -> docs/coverage.md
```

| Test file | What it checks |
|---|---|
| [`test_legend.py`](tests/test_legend.py) | crosswalk rules, override order, marsh/swale disambiguation, v2 landscape rule, v3 hierarchy rule, the released crosswalk file matches the code |
| [`test_labels.py`](tests/test_labels.py) | each component counted once, v3 compositions, normalisation over known groups, label weights, the CONUS block split |
| [`test_features.py`](tests/test_features.py) | slope, curvature, TPI and relief on surfaces with known answers |
| [`test_pipeline.py`](tests/test_pipeline.py) | covariates → LLP / dominant / DSMART → evaluation on a synthetic area: shapes, probability sums, identical splits, metric ranges |

Line coverage of the core modules (unit tests + synthetic pipeline): **89 %** — `features.py` 98 %, `train.py` 91 %, `dsmart.py` 99 %, `evaluate.py` 98 %, `legend.py` 89 %; the uncovered lines are mostly the network queries to Soil Data Access. Full table: [docs/coverage.md](docs/coverage.md). GitHub Actions runs the same tests with `pytest` and the same coverage report on every push
([`.github/workflows/tests.yml`](.github/workflows/tests.yml)).

## Repository layout

```text
landform-llp/
├── scripts/              pipeline code, exactly as used for the paper (one script per step)
│   ├── legend.py           landform crosswalk and the v1, v2, v3 resolution rules
│   ├── get_ssurgo.py       SDA queries and map-unit compositions (pilots)
│   ├── features.py         14 terrain covariates and the polygon raster
│   ├── train.py            pilot training: llp, llp_noent, llp_l1, soft, dominant; four architectures
│   ├── dsmart.py           DSMART baseline
│   ├── evaluate.py         held-out metrics
│   ├── conus_*.py, train_conus.py, predict_conus.py, blend_conus.py, eval_conus.py    CONUS pipeline
│   ├── get_nwi.py, rasterize_nwi.py, validate_nwi.py(_within)          NWI placement check
│   ├── methods_bootstrap.py, conus_tile_stats.py, review_diagnostics.py  statistics, bootstrap intervals
│   ├── fig_*.py, graphical_abstract.py                                 paper figures
│   └── run_*.sh            batch drivers
├── examples/synthetic/   synthetic survey area, end-to-end demo, report and concept figure
├── tests/                unit and end-to-end tests
├── tools/                coverage report, documentation tables
├── data/
│   ├── legend/             landform_crosswalk.csv (394 terms), conus_group_area.csv
│   ├── pilots/<area>/      components_v3.csv, mu_group_pct_v3.csv
│   └── splits/             splits.json (held-out blocks)
└── docs/                 method.md, legend.md, data_products.md, reproduce.md, coverage.md, img/
```

## Data sources, licences and citation

| Source | Provider | Use |
|---|---|---|
| SSURGO, gNATSGO (Soil Data Access) | USDA-NRCS | landform terms, compositions, polygons |
| 3DEP seamless DEM (Microsoft Planetary Computer) | USGS | covariates |
| National Wetlands Inventory | USFWS | placement check |

Code: MIT ([LICENSE](LICENSE)). Derived data and map: CC BY 4.0 ([DATA_LICENSE.md](DATA_LICENSE.md)).
Please cite the paper and this software ([CITATION.cff](CITATION.cff)):

> Rodrigues, H. (2026). *landform-llp: genetic landform mapping from soil-survey map-unit composition with learning
> from label proportions* (version 1.1.3) [software]. Zenodo. https://doi.org/10.5281/zenodo.25758212

The concept DOI [10.5281/zenodo.24788860](https://doi.org/10.5281/zenodo.24788860) always resolves to the latest version.
