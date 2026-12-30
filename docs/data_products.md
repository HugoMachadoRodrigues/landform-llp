# Data products

## CONUS landform map (Zenodo)

Dataset DOI: [10.5281/zenodo.25759083](https://doi.org/10.5281/zenodo.25759083) (version 1.2.0, CC BY 4.0; all versions:
[10.5281/zenodo.24791166](https://doi.org/10.5281/zenodo.24791166)). Version 1.2.0 blends the predictions of adjacent tiles
([method.md](method.md)); 0.57 % of the mapped pixels changed, all within 3.84 km of a tile border. The earlier versions show
steps along the tile borders: 1.1.0 ([10.5281/zenodo.24797143](https://doi.org/10.5281/zenodo.24797143)) added the probability
tiles to the map of 1.0.0 ([10.5281/zenodo.24791167](https://doi.org/10.5281/zenodo.24791167)). `SHA256SUMS.txt` lists the
SHA-256 of every file. The GeoTIFF carries an embedded colour table; QGIS and ArcGIS styles are included.

| Item | Value |
|---|---|
| Extent | conterminous United States, gNATSGO coverage |
| CRS | NAD83 / Conus Albers (EPSG:5070) |
| Resolution | 30 m |
| Model | U-Net (ResNet-18), LLP loss, 60 000 iterations, legend v3 |

### `conus_landform_class_30m.tif`

Cloud-optimised GeoTIFF (ZSTD, internal overviews resampled by **mode**), one band, `uint8`:

| Value | Meaning |
|---|---|
| 0 | no data: outside gNATSGO, or a water map unit (≥ 50 % *Water* components) |
| 1–16 | most probable landform group, codes in alphabetical order of the group names (table below) |

| Code | Group | Code | Group | Code | Group | Code | Group |
|---:|---|---:|---|---:|---|---:|---|
| 1 | COAST | 5 | GL_FLU | 9 | MASS | 13 | TAB |
| 2 | EOL | 6 | GL_TILL | 10 | MTN | 14 | UPL |
| 3 | FLU_FP | 7 | KARST | 11 | PIED | 15 | VOLC |
| 4 | FLU_TR | 8 | LAC | 12 | PLAIN | 16 | WET |

Colours used in the paper: [legend.md](legend.md).

### `probabilities/<tile>.tif`

Since version 1.1.0, in four uncompressed zip archives by region: `probabilities_east.zip` (81 tiles, 12.1 GB),
`probabilities_interior.zip` (90, 18.9 GB), `probabilities_midsouth.zip` (101, 18.1 GB) and `probabilities_west.zip`
(85, 15.5 GB). `probability_tile_index.geojson` gives the footprint of every tile and the archive that holds it, so a
single region can be downloaded; each archive includes `probability_checksums.txt` (SHA-256 per tile).

One file per gNATSGO tile (357 tiles of about 164 × 164 km), 17 bands, `uint8`:

| Band | Content |
|---|---|
| 1–16 | probability of each group × 250, in code order; 255 = no data. Divide by 250 to get probabilities (they sum to 1 ± rounding). |
| 17 | most probable code (1–16), 0 = no data. Not water-masked; the mosaic above is. |

```python
import rasterio, numpy as np
with rasterio.open("probabilities/conus_-1045435_1089185_-881595_925345.tif") as src:
    p = src.read(list(range(1, 17))).astype("float32")
valid = p[0] != 255
p = np.where(valid, p / 250.0, np.nan)
entropy = -(p * np.log(np.clip(p, 1e-6, 1))).sum(0)        # per-pixel uncertainty, 0 = certain
p_wet = p[15]                                               # probability of depressions and wetlands (code 16)
```

### Known limitations

- KARST, MASS, PLAIN and VOLC were essentially not learned (F1 ≤ 0.006 on held-out near-pure polygons).
- Agreement is measured against SSURGO compositions, not field truth; placement inside polygons was checked only for
  wetlands, in three pilot areas, against the National Wetlands Inventory.
- Calibration of the probabilities was not assessed; use them to rank and compare, not as observed frequencies.
- 30 m elevation cannot resolve inclusions smaller than a few pixels (narrow drainageways, small depressions).

## Released tables (this repository)

| File | Content |
|---|---|
| `data/legend/landform_crosswalk.csv` | the 394 SSURGO landform terms in use, their group, the number of components and acres using each |
| `data/legend/conus_group_area.csv` | share of CONUS component area per group under legend v1, v2 and v3, number of terms |
| `data/pilots/<area>/components_v3.csv` | SDA component records (map unit, component, `comppct_r`, `geomfeatid`, `existsonfeat`, landform, landscape) |
| `data/pilots/<area>/mu_group_pct_v3.csv` | % of each group per map unit (legend v3); columns UNK and OTHER are not modelled |
| `data/splits/splits.json` | held-out 5 km blocks of each pilot and the CONUS block-split definition |
