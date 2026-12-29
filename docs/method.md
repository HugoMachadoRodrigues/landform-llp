# Method

This page explains, with the code that implements each step, how soil-survey map-unit composition becomes a pixel-level
training signal, how the models are compared, and what each metric does and does not measure.

- [1. Labels: from soil components to map-unit composition](#1-labels-from-soil-components-to-map-unit-composition)
- [2. Bags: polygons as groups of pixels](#2-bags-polygons-as-groups-of-pixels)
- [3. Covariates](#3-covariates)
- [4. Networks and losses](#4-networks-and-losses)
- [5. Spatial hold-out](#5-spatial-hold-out)
- [6. Metrics and evaluation sets](#6-metrics-and-evaluation-sets)
- [7. Independent placement check (NWI)](#7-independent-placement-check-nwi)

---

## 1. Labels: from soil components to map-unit composition

A SSURGO **map unit** is a mixture of soil **components**, each with a representative percentage (`comppct_r`) and
geomorphic descriptions (`cogeomordesc`). We keep the representative (`rvindicator = 'Yes'`) *Landform* and
*Landscape* records of every component.

```mermaid
flowchart LR
  A[component<br/>comppct_r = 20] --> B{representative<br/>landform records}
  B -->|none| U[UNK]
  B -->|one| C[classify term<br/>legend.py]
  B -->|several| H[hierarchy rule<br/>resolve_records]
  C --> L{generic term<br/>and genetic landscape?}
  H --> L
  L -->|yes| G1[landscape group]
  L -->|no| G2[landform group]
  G1 --> S[sum comppct_r<br/>per group and map unit]
  G2 --> S
  U --> S
  S --> Q["q = shares over known groups<br/>w = known fraction"]
```

**Crosswalk.** The 394 landform terms in use are mapped to groups by ordered rules in
[`scripts/legend.py`](../scripts/legend.py): exact-term overrides first, then keyword rules, first match wins. The full
table is [`data/legend/landform_crosswalk.csv`](../data/legend/landform_crosswalk.csv) and is listed in
[legend.md](legend.md).

**Legend versions.**

| Version | Rule | Function |
|---|---|---|
| v1 | landform term only | `classify(term)` |
| v2 | a generic landform (*flats*, *hillslopes* ...) inherits the group of a genetic landscape (*till plains*, *fan piedmonts* ...) | `resolve(landform, landscape)` |
| v3 | a component with several representative landform records uses the most specific one in the `existsonfeat` hierarchy; a generic one inherits the group of its nearest genetic parent feature | `resolve_records(records, landscape)` |

Why v3 exists: about 12.5% of CONUS component area carries more than one representative landform record, often nested
(*rises* that exist on *marine terraces*). v2 kept whichever record the database returned first; in 9.4% of the area the
records fall in different groups. v3 resolves them deterministically:

| Records (`geomfeatid`, `existsonfeat`, term) | v3 group | Why |
|---|---|---|
| (1, 2, *rises*), (2, 3, *marine terraces*) | COAST | generic child inherits from its genetic parent |
| (1, 2, *marshes*), (2, 3, *marine terraces*) | WET | the most specific genetic record is kept |
| (1, 2, *hills*), (2, –, *mountains*) | MTN | generic child inherits |
| (1, –, *outwash plains*), (2, –, *terraces*) | GL_FLU | no hierarchy link: lowest `geomfeatid` |

**Composition and weight.** For map unit $m$ with components $c$, groups $k$ and known groups $\mathcal K$:

$$q_{mk}=\frac{\sum_{c\in m,\,g(c)=k}\mathrm{pct}_c}{\sum_{c\in m,\,g(c)\in\mathcal K}\mathrm{pct}_c},\qquad
w_m=\frac{\sum_{c\in m,\,g(c)\in\mathcal K}\mathrm{pct}_c}{\sum_{c\in m}\mathrm{pct}_c}.$$

UNK (no landform term) and OTHER (unmatched and anthropogenic terms) are excluded from $\mathcal K$, which leaves 16
modelled groups. Map units with $w_m<0.5$ are not used for training. Each component is counted once
(`drop_duplicates("cokey")` / one record per component in v3), so `comppct_r` is never repeated by a join.

> Normalising $q$ over the described components assumes the undescribed part has the same composition. The weight
> $w$ lowers the influence of poorly described units but does not remove that assumption.

## 2. Bags: polygons as groups of pixels

Each connected map-unit polygon (pilots) or connected region of one map unit inside a gNATSGO tile (CONUS) is a
**bag** $b$ with composition $q_b=q_{m(b)}$. The same $q$ is applied to every delineation of a map unit, although
the survey allows delineations to differ; this is an approximation of the method, not of the code.

Training windows (256 × 256 px) cut bags. A bag enters the loss of a window only if

$$\frac{n_b}{N_b}\ge 0.5 \quad\text{or}\quad n_b\ge n_{\min}\;(\approx 41\ \text{ha}),$$

where $n_b$ is its pixel count inside the window and $N_b$ its full size. The first condition drops slivers clipped
by the window edge; the second keeps large parts of very large polygons, which otherwise would never be seen whole.

```text
 window (256 x 256 px)                 bag A: 90 % inside      -> accepted (n/N >= 0.5)
 +----------------------------+         bag B:  8 % inside, 3 ha -> rejected
 |   AAAAAAAAAAAA       BB    |         bag C: 12 % inside, 60 ha -> accepted (n >= 41 ha)
 |   AAAAAAAAAAAAA      BB    |
 | CCCCCCCCCCCCCCCCCCCCCCCCCCC|  ...C continues far outside the window
 +----------------------------+
```

The second rule assumes that a large part of a large polygon shares the map-unit composition. In landscapes with very
large polygons (the Mojave pilot, CA794) most accepted bags enter through it; the repository therefore includes a
sensitivity run without it (`--min_pix 1000000000`, see `scripts/run_v3_queue.sh`).

## 3. Covariates

Fourteen covariates from the 3DEP DEM ([`scripts/features.py`](../scripts/features.py); CONUS tiles
[`scripts/conus_tile.py`](../scripts/conus_tile.py) on a 6 km buffer):

| Band | Definition | Window |
|---|---|---|
| `elev_rel` | elevation minus the 5 km mean | square, 5 km half-width |
| `slope` | slope (°) after a 1-pixel Gaussian smoothing | 3 × 3 |
| `curv_prof`, `curv_plan` | profile and plan curvature (× 100, clipped to ±0.05 m⁻¹) | 3 × 3 |
| `tpi_50m`, `tpi_250m`, `tpi_1000m`, `tpi_3000m` | elevation minus the mean in the window | circular for radii ≤ 15 px, square above |
| `relief_250m`, `relief_1000m` | max − min elevation | square |
| `twi` | ln((A + 1)·res / tan β) | flow routing |
| `hand` | height above nearest drainage, streams at 1 km² | flow routing |
| `log_acc` | ln(1 + flow accumulation in cells) | flow routing |
| `depr_depth` | filled DEM minus DEM (clipped to 20 m) | flow routing |

Flow routing uses pysheds (`fill_pits`, `fill_depressions`, `resolve_flats`, D8 `flowdir`, `accumulation`,
`compute_hand`). Covariates are standardised with the median and interquartile range of a 1-in-50 pixel sample of all
mapped pixels of the area (training and held-out alike; no labels are used) and clipped to ±10. CONUS uses the same
statistics computed from a random subsample of tiles.

## 4. Networks and losses

All networks are randomly initialised and take the 14 covariates as input channels
([`scripts/train.py`](../scripts/train.py), [`scripts/train_conus.py`](../scripts/train_conus.py)).

| Mode | Supervision | Loss |
|---|---|---|
| `llp` (ours) | bag composition | weighted KL between $q_b$ and the bag's mean prediction, plus entropy (λ = 0.02) |
| `llp_noent` | bag composition | same KL, λ = 0 (DLLP) |
| `llp_l1` | bag composition | total variation distance between $q_b$ and the mean prediction |
| `soft` | bag composition, per pixel | cross-entropy with $q_b$ as a soft target for every pixel |
| `dominant` | dominant group of the map unit, per pixel | cross-entropy with $\arg\max_k q_{bk}$ |

$$\bar p_b=\frac1{n_b}\sum_{i\in b}p_i,\qquad
\mathcal L_{\mathrm{LLP}}=\frac{\sum_b\omega_b\,\mathrm{KL}(q_b\,\|\,\bar p_b)}{\sum_b\omega_b}+\lambda\frac1N\sum_i H(p_i),\qquad
\omega_b=w_b\,\delta_b\,\sqrt{n_b}$$

with $\delta_b$ the window acceptance rule of section 2. **Only training pixels enter either term**: pixels of
held-out polygons are masked before the KL and before the entropy (`keep = TRt[bf]` in `llp_loss`).

Note that `llp` and `dominant` differ in more than the target: `llp` also weights bags by $w_b\sqrt{n_b}$, applies the
window rule and adds the entropy term. `llp_noent` and `soft` isolate part of these differences.

Architectures: U-Net with ResNet-18 (main), DeepLabV3+ with ResNet-18, SegFormer-B0
(`--arch unet_r18 | deeplabv3p_r18 | segformer_b0`). DSMART ([`scripts/dsmart.py`](../scripts/dsmart.py)) is a
pixel-wise re-implementation of Odgers et al. (2014): 25 realisations of samples drawn inside training polygons, each
labelled by a group drawn from the map-unit composition, one classification tree per realisation.

Inference uses windows of the training size (256 × 256 px) with a 192 px stride, blended with a Hann window. An earlier
version used 512 × 512 windows with a 384 px stride; the networks then responded to the position inside the window,
which left a block pattern in the CONUS map. With the training window the pattern disappears, and the CONUS metrics
change by less than 0.01. `prob.tif` files record the window in their `infer_window` tag; `repredict.py` redoes the
inference of saved models made with another window.

CONUS tiles are classified one at a time, which leaves steps along their borders: the network has no context there, and the
drainage covariates of adjacent tiles come from different 6 km buffered windows. [`scripts/blend_conus.py`](../scripts/blend_conus.py)
classifies each tile past its borders, with its own drainage covariates in the buffer
([`scripts/conus_hydro_buffer.py`](../scripts/conus_hydro_buffer.py)) and the other covariates of the neighbouring tiles, and
averages the probabilities of adjacent tiles with linear weights over 128 px (3.84 km) on each side of the border. The models
are not retrained. Flow arriving from beyond the 6 km buffer is still not counted.

## 5. Spatial hold-out

Space is cut into square blocks; a random 20% of blocks is held out with `split_seed = 0`, the same for every method.
Each bag belongs to the block of its centroid. Pilots use 5 km blocks, CONUS 25 km blocks
([`scripts/conus_common.py`](../scripts/conus_common.py) `Split`; block lists in
[`data/splits/splits.json`](../data/splits/splits.json)).

This is **one** spatial hold-out, not cross-validation: three training seeds on the same split measure training
variability, not the variability of the split. Uncertainty from the choice of blocks is estimated by resampling held-out
blocks (pilots) or tiles (CONUS). Held-out areas can still appear as *unlabelled* input context at the edge of training
windows; their labels never enter a loss. Different delineations of the same map unit can fall on both sides of the
split, so the test measures generalisation to new places, not to new map units.

## 6. Metrics and evaluation sets

All metrics use held-out bags with $w\ge 0.5$ and are pixel-weighted ([`scripts/evaluate.py`](../scripts/evaluate.py),
[`scripts/eval_conus.py`](../scripts/eval_conus.py)).

| Set | Definition (on the normalised composition $q$) |
|---|---|
| near-pure | $\max_k q_k \ge 0.85$ and $w\ge 0.85$ |
| mixed | second-largest $q_k \ge 0.15$ |

The two sets are **not complementary**: a unit with $q=(0.85, 0.15)$ is in both, and one with $q=(0.80, 0.10, 0.10)$
is in neither.

| Metric | Measures | Does **not** measure |
|---|---|---|
| composition error (TVD) $\tfrac12\sum_k\lvert q_{bk}-\hat q_{bk}\rvert$ | how far the predicted shares in a polygon are from the survey's shares | where the landforms are inside the polygon: any permutation of pixels gives the same TVD |
| near-pure accuracy and macro F1 | agreement with the dominant group of near-pure polygons | correctness of minor inclusions inside those polygons |
| constrained accuracy | accuracy after restricting each pixel's prediction to the groups its map unit lists | the free map: when a unit lists one group it is correct by construction |
| prior baseline | TVD of predicting one mean composition everywhere | — (area-weighted mean composition of the training polygons; the held-out mean is also reported for reference) |

## 7. Independent placement check (NWI)

Because TVD cannot see placement, [`scripts/validate_nwi.py`](../scripts/validate_nwi.py) compares the predicted
probability of *depressions and wetlands* with National Wetlands Inventory polygons (independent of SSURGO, mapped from
imagery) inside held-out polygons whose map unit lists that group as a minor component. The score is the AUC of
$P(\mathrm{WET})$ for NWI wetland pixels; 0.5 means no placement skill, whatever the predicted amount. The synthetic
demo ([`examples/synthetic`](../examples/synthetic)) shows the same check against a known truth.
