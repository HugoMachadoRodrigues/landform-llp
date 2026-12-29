#!/bin/zsh
# Legend v3 re-run, strictly sequential on the GPU (MPS): pilots (LLP + dominant, 3 seeds) -> CA794 full-bag sensitivity
# -> CONUS 60k (train, predict, evaluate, mosaic) -> method comparison. Run from the repo root.
PY=${PY:-python}; PCT=mu_group_pct_v3.csv
for s in 0 1 2; do for A in IA169 NJ037 FL001 CA794; do for m in llp dominant; do
  R=runs/${A}_v3_${m}_s${s}; [ -f $R/prob.tif ] && continue
  echo "$(date +%H:%M) train $R"
  $PY -W ignore scripts/train.py data/pilot/$A $m $R --arch unet_r18 --iters 3000 --seed $s --split_seed 0 --pct $PCT > $R.log 2>&1 || echo "FAILED $R"
done; done; done
for A in IA169 NJ037 FL001 CA794; do $PY -W ignore scripts/evaluate.py data/pilot/$A runs/${A}_v3_llp_s* runs/${A}_v3_dominant_s* > runs/eval_${A}_v3.txt 2>&1; done
echo "$(date +%H:%M) PILOTS V3 DONE"
# sensitivity: accept a window bag only if at least half of the polygon is inside the window (no absolute-size rule)
for s in 0 1 2; do R=runs/CA794_v3_llp-fullbag_s${s}; [ -f $R/prob.tif ] && continue
  echo "$(date +%H:%M) train $R"
  $PY -W ignore scripts/train.py data/pilot/CA794 llp $R --arch unet_r18 --iters 3000 --seed $s --split_seed 0 --pct $PCT --min_pix 1000000000 > $R.log 2>&1 || echo "FAILED $R"
done
$PY -W ignore scripts/evaluate.py data/pilot/CA794 runs/CA794_v3_llp-fullbag_s* runs/CA794_v3_llp_s* runs/CA794_v3_dominant_s* > runs/eval_CA794_v3_fullbag.txt 2>&1
echo "$(date +%H:%M) SENSITIVITY DONE"
ITERS=60000 RUNS=runs60k_v3w OUT=results/conus60k_v3w TAG=_60k_v3w PCT=data/conus/mu_group_pct_v3_conus.csv scripts/run_conus.sh
scripts/run_blend.sh   # runs60k_v3w -> runs60k_v3b, without tile seams
echo "$(date +%H:%M) CONUS V3 DONE"
TAG=v3 PCT=$PCT scripts/run_methods.sh "IA169 NJ037 FL001 CA794" "0 1 2"
echo "$(date +%H:%M) V3 QUEUE DONE"
