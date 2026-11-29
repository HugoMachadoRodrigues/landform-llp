#!/bin/zsh
# Multi-seed, multi-region batch: train LLP and dominant-label models, then evaluate per region.
# usage: scripts/run_all.sh "IA169 FL001 NJ037 CA794" "0 1 2"
PY=${PY:-python}
REGIONS=(${=1}); SEEDS=(${=2})
for A in $REGIONS; do
  for s in $SEEDS; do
    for m in llp dominant; do
      R=runs/${A}_v2_${m}_s${s}
      [ -f $R/prob.tif ] && continue
      echo "$(date +%H:%M) train $R"
      $PY -W ignore scripts/train.py data/pilot/$A $m $R --iters 3000 --seed $s --split_seed 0 --pct mu_group_pct_v2.csv > $R.log 2>&1 || echo "FAILED $R"
    done
  done
  $PY -W ignore scripts/evaluate.py data/pilot/$A runs/${A}_v2_*_s* > runs/eval_${A}.txt 2>&1
  echo "$(date +%H:%M) evaluated $A"; mkdir -p results; cp runs/eval_${A}* results/ 2>/dev/null
done
$PY -W ignore scripts/aggregate.py runs
mkdir -p results && cp runs/eval_* runs/summary_by_region.csv runs/paired_diff_by_region.csv results/ 2>/dev/null
