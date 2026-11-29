# Changelog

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
