#!/usr/bin/env bash
# End-to-end demo on a synthetic survey area: the same scripts as the paper, on CPU, in about 15 minutes.
#
#   bash examples/synthetic/run_demo.sh [OUT_DIR] [ITERS]
#
# 1. make_synthetic.py  -> DEM, map-unit polygons, map-unit composition table, hidden truth
# 2. scripts/features.py -> 14 terrain covariates + polygon raster (bags)
# 3. scripts/train.py    -> U-Net trained on label proportions (llp) and on the dominant group (dominant)
# 4. scripts/dsmart.py   -> pixel-wise disaggregation baseline
# 5. scripts/evaluate.py -> composition error on held-out polygons (what the paper can measure)
# 6. report.py           -> placement against the hidden truth (what the paper cannot measure) + figure
set -euo pipefail
OUT=${1:-demo_out}; ITERS=${2:-300}; PY=${PY:-python}
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd)
export FORCE_CPU=${FORCE_CPU:-1}             # the demo must run anywhere; set FORCE_CPU= to use a GPU / Apple MPS
cd "$ROOT"
echo "[1/6] synthetic survey area -> $OUT"
$PY "$HERE/make_synthetic.py" "$OUT"
echo "[2/6] covariates and polygon raster"
$PY -W ignore scripts/features.py "$OUT"
for m in llp dominant; do
  echo "[3/6] train $m ($ITERS iterations)"
  $PY -W ignore scripts/train.py "$OUT" $m "$OUT/runs/$m" --iters "$ITERS" --tile 128 --batch 8 --block_km 1.5 --pct mu_group_pct_v3.csv
done
echo "[4/6] DSMART baseline"
$PY -W ignore scripts/dsmart.py "$OUT" "$OUT/runs/dsmart" --block_km 1.5 --pct mu_group_pct_v3.csv --n_real 10 --px_per_sample 50
echo "[5/6] evaluate on held-out polygons"
$PY -W ignore scripts/evaluate.py "$OUT" "$OUT/runs/llp" "$OUT/runs/dominant" "$OUT/runs/dsmart" | tee "$OUT/evaluation.txt"
echo "[6/6] placement against the hidden truth + figure"
$PY "$HERE/report.py" "$OUT"
