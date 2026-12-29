# Reproducing the paper

All commands run from the repository root. Shell drivers use `zsh` word splitting (`${=1}`); run them with `zsh` or
adapt the loops. `PY` selects the Python interpreter (default `python`), `GEOMORPH_DATA` the large-data directory
(default `~/GeomorphData`).

## 0. Environment

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt        # torch: choose the build for your platform; Apple GPUs use MPS automatically
```

Only one training job should use an Apple MPS GPU at a time; DSMART and the NWI check run on CPU in parallel.

## 1. Labels

| Step | Command | Output |
|---|---|---|
| CONUS component tables | `python scripts/get_conus_components.py data/conus` | `data/conus/components_<ST>.parquet` |
| multi-record components | `python scripts/get_multi_landforms.py data/conus/multi_landform` | `multi_landform_<ST>.parquet` |
| CONUS compositions (v3) | `python scripts/conus_labels_v3.py` | `data/conus/mu_group_pct_v3_conus.csv` |
| CONUS area statistics | `python scripts/conus_stats.py` | group areas, mixed / near-pure shares |
| pilot polygons and labels | `python scripts/get_ssurgo.py IA169 data/pilot/IA169`, then `python scripts/pilot_labels_v3.py IA169 NJ037 FL001 CA794` | `mupolygon.gpkg`, `mu_group_pct_v3.csv` |

The pilot tables used in the paper are in `data/pilots/` (SSURGO as queried in November 2026).

## 2. Pilots

```bash
python scripts/get_dem.py data/pilot/IA169/mupolygon.gpkg data/pilot/IA169/dem10.tif 10   # 3DEP 1/3 arc-second, EPSG:5070
python scripts/features.py data/pilot/IA169           # covariates.tif, bags.tif, bags.csv
zsh scripts/run_v3_queue.sh                           # pilots, CA794 sensitivity, CONUS, method comparison (in order)
TAG=v3 PCT=mu_group_pct_v3.csv zsh scripts/run_dsmart.sh "IA169 NJ037 FL001 CA794" "0 1 2"
TAG=v3 python scripts/review_diagnostics.py results/review_diagnostics_pilots.json   # evaluation sets, bag rule, block bootstrap
```

Each run folder `runs/<AREA>_v3_<method>_s<seed>/` holds `model.pt`, `prob.tif` (K bands of probabilities),
`bag_test.npy` (held-out flag per bag), `meta.json` (classes, bands, arguments, held-out blocks) and `loss.csv`.

## 3. CONUS

```bash
export GEOMORPH_DATA=/path/with/800GB
ITERS=60000 RUNS=runs60k_v3w OUT=results/conus60k_v3w TAG=_60k_v3w PCT=data/conus/mu_group_pct_v3_conus.csv zsh scripts/run_conus.sh
```

`run_conus.sh` builds the 357 tiles (`conus_tile.py`, gNATSGO from Planetary Computer, 3DEP 1 arc-second, 6 km
buffer), trains LLP and dominant models, predicts (`predict_conus.py`, windows of the training size, 256 px, with a 192 px stride), evaluates
(`eval_conus.py`), masks water map units (`conus_mask_class.py`) and builds the COG mosaic and a 2 % quicklook.

`predict_conus.py` classifies each tile alone, which leaves visible steps along tile borders. `run_blend.sh` removes them
without retraining:

```bash
FROM=runs60k_v3w RUNS=runs60k_v3b OUT=results/conus60k_v3b TAG=_60k_v3b zsh scripts/run_blend.sh
```

It copies the run, computes the drainage covariates in the 6 km buffer of every tile (`conus_hydro_buffer.py`), classifies
past the tile borders and blends the probabilities of adjacent tiles (`blend_conus.py`), then repeats the evaluation, the
mask and the mosaic. The original run is kept. A stopped run continues where it left off.

## 4. Placement check

```bash
for A in IA169 NJ037 FL001; do
  python scripts/get_nwi.py data/pilot/$A data/nwi/$A 300 $( [ $A = NJ037 ] && echo 3 )   # NJ037 generalised to 3 m
  python scripts/rasterize_nwi.py data/pilot/$A data/nwi/$A/nwi.geojson data/nwi/$A/nwi_10m.tif
done
python scripts/validate_nwi.py v3 results/nwi_v3.csv IA169 NJ037 FL001
python scripts/validate_nwi_within.py v3 results/nwi_within_v3.csv IA169 NJ037 FL001   # placement inside each polygon
```

## 4b. Statistics

```bash
TAG=v3 python scripts/methods_bootstrap.py results/methods_bootstrap_v3.csv     # every pilot method, block-bootstrap intervals
python scripts/conus_tile_stats.py results/conus60k_v3b > results/conus60k_v3b/tile_stats.txt   # tiles, longitude bands
```

Runs made before the inference window was set to the training window (their `prob.tif` has no `infer_window` tag) can
be re-predicted without retraining: `python scripts/repredict.py runs/*_v3_*`.

## 5. Figures

Figures of the paper. `figstyle.py` holds the shared colors, names and helpers.

| Figure | Script |
|---|---|
| 1, study areas | `python scripts/fig_conus_tiles.py results/fig` (`study_area.*`) |
| 2, two ways of using a survey record | `python scripts/fig_concept.py results/fig/fig_concept` |
| 3, terrain of the groups | `python scripts/terrain_signature.py data/conus/mu_group_pct_v3_conus.csv results/terrain_signature.npz`, then `python scripts/fig_signature.py results/terrain_signature.npz $GEOMORPH_DATA/conus/runs60k_v3b/llp results/fig/fig_signature` |
| 4, CONUS map | `python scripts/fig_conus_map.py $GEOMORPH_DATA/conus/conus_landform_class_30m_60k_v3b.tif $GEOMORPH_DATA/conus/dem30/dem30.vrt results/fig/fig_conus_map` |
| 5, transects | `python scripts/transects.py $GEOMORPH_DATA/conus/conus_landform_class_30m_60k_v3b.tif $GEOMORPH_DATA/conus/dem30/dem30.vrt results/transects.npz`, then `python scripts/fig_transects.py results/transects.npz results/fig/fig_transects` |
| 6, confusion matrix | `python scripts/fig_confusion.py $GEOMORPH_DATA/conus/runs60k_v3b/llp results/fig/fig_confusion` |
| 7, recognition of the groups | `python scripts/fig_recognition.py $GEOMORPH_DATA/conus/runs60k_v3b results/fig/fig_recognition` |
| 8, tiles and longitude bands | `python scripts/fig_regions.py results/conus60k_v3b $GEOMORPH_DATA/conus/conus_landform_class_quicklook_60k_v3b.tif results/fig/fig_regions` |
| 9, pilot maps | `python scripts/fig_pilot_maps.py results/fig/fig_pilot_maps` |
| 10, amount and place of wetlands | `python scripts/fig_wetlands.py results/methods_bootstrap_v3.csv results/nwi_within_v3.csv results/fig/fig_wetlands` |
| S1, landform groups | `python scripts/fig_legend_groups.py results/fig/fig_landform_groups` |
| S2, covariates | `python scripts/fig_covariates.py data/pilot/NJ037 2400 1840 900 results/fig/fig_covariates` |
| graphical abstract | `python scripts/graphical_abstract.py results/fig/graphical_abstract` |

Not in the paper: `fig_f1_per_group.py` (F1 per group, `python scripts/fig_f1_per_group.py results/conus60k_v3b results/fig/fig_f1_per_group`)
and the `tile_gain.*` output of `fig_conus_tiles.py`.
