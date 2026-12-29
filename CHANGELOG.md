# Changelog

## 1.1.4

Models, predictions, metrics and the CONUS map are unchanged.

- Scripts of the ten figures of the paper: new `fig_concept.py`, `fig_signature.py` (data from `terrain_signature.py`),
  `fig_transects.py` (data from `transects.py`), `fig_recognition.py`, `fig_regions.py` and `fig_wetlands.py`; shared style in
  `figstyle.py`. `fig_conus_map.py` (six insets), `fig_conus_tiles.py`, `fig_confusion.py` and `fig_pilot_maps.py` updated.
- Removed files the paper does not use: `run_all.sh`, `aggregate.py`, `conus_labels.py` (legend v2) and two images that no
  page shows.
- `run_conus.sh` and `train_conus.py` use the legend v3 compositions by default.

## 1.1.3

Removes the visible steps between the 357 CONUS tiles. The models are unchanged.

- `conus_hydro_buffer.py` computes the drainage covariates in the 6 km buffer around each tile; `blend_conus.py` classifies
  past the tile borders and averages the probabilities of adjacent tiles with linear weights over 128 px (3.84 km) on each
  side; `run_blend.sh` runs both and repeats the evaluation, the mask and the mosaic.
- The mapped group now changes between adjacent pixels as often across tile borders as inside the tiles (11 %; before, 26 %
  across east-west borders and 22 % across north-south borders). 0.57 % of the mapped pixels changed.
- CONUS results: composition error on mixed polygons 0.504 (was 0.505) against 0.540, LLP lower in 290 of 343 tiles (was
  291); loss of near-pure accuracy in the westernmost band 7.3 points (was 7.4).
- Drainage is still computed tile by tile: flow from more than 6 km outside a tile is not counted.
- Figures and documentation use the blended run (`results/conus60k_v3b`).

## 1.1.2

Models, predictions, metrics and the CONUS map are unchanged.

- `fig_confusion.py` draws the row-normalized confusion matrix of the CONUS LLP model on near-pure held-out polygons,
  from the `confusion_pure.npy` that `eval_conus.py` already writes.
- The graphical abstract gives the tile count reported since 1.1.1 (291 of 343; it still showed 290).

## 1.1.1

Evaluation fixes from a pre-submission review; models, predictions and the CONUS map are unchanged.

- The prior baseline is the area-weighted mean composition of the training polygons (`evaluate.py`, `eval_conus.py`);
  the held-out mean is still reported for reference.
- `eval_conus.py` reads the most probable group from the published class band (band 17) and reports the soft TVD on
  mixed polygons; `conus_tile_stats.py` gives it a paired tile-bootstrap interval. Across CONUS the mean probabilities
  of LLP do not beat the dominant model on mixed polygons (0.513 against 0.510; difference −0.003, −0.008 to 0.001).
- `methods_bootstrap.py` compares the L1 loss with LLP without entropy, which shares its λ = 0.
- `validate_nwi_within.py` divides the top-k hit rate by random placement within the same polygons,
  Σ k_p f_p / Σ k_p (enrichments 1.3–2.5).
- LLP is lower on mixed polygons in 291 of 343 CONUS tiles (290 when the class was taken from the rounded probabilities).

## 1.1.0

- Inference uses windows of the training size (256 px, 192 px stride) in `train.py` and `predict_conus.py`. With the
  former 512 px windows the networks responded to the position inside the window, which left a block pattern in the
  CONUS map; the CONUS metrics change by less than 0.01. `prob.tif` records the window (`infer_window` tag) and
  `repredict.py` redoes the inference of saved models made with another window.
- Training state is saved every 250 (pilots) or 1000 (CONUS) iterations, so a run stopped by a GPU (MPS) error resumes
  where it stopped; `run_conus.sh` and `run_methods.sh` retry unfinished steps and never evaluate an unfinished model.
- Prediction and probability files are written under a temporary name and renamed when complete.
- New statistics: `methods_bootstrap.py` (every pilot method, block-bootstrap intervals), `conus_tile_stats.py` (tiles
  and longitude bands), `validate_nwi_within.py` (wetland placement inside each polygon).
- Figures and documentation use the final CONUS run (`results/conus60k_v3w`).

## 1.0.0

- Legend v3: components with several representative landform records are resolved through the `existsonfeat`
  hierarchy (`legend.resolve_records`). v2 kept whichever record Soil Data Access returned first, which affected
  9.4 % of CONUS component area with records in different groups (72 % in Alachua County, Florida). v3 reassigns 5.0 %
  of CONUS component area.
- NWI placement check (`get_nwi.py`, `rasterize_nwi.py`, `validate_nwi.py`).
- Bag-window sensitivity run without the absolute-size rule (`run_v3_queue.sh`).
- Synthetic end-to-end example, tests, coverage report and documentation.

## 0.2 (legend v2)

- Landscape-aware resolution of generic landform terms (`legend.resolve`).

## 0.1 (legend v1)

- Term crosswalk (`legend.classify`), pilot and CONUS pipelines.

### Fixes in 1.0.0

- `train.py`: inference windows are now capped at the raster size, so areas smaller than 512 × 512 px no longer fail.
  Areas of at least 512 px per side, including all pilots of the paper, are unaffected.
