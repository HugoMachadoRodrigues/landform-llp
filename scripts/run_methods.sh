#!/bin/zsh
# Method comparison on the pilots: extra losses (U-Net R18) and extra architectures (LLP and dominant), 3 seeds.
# usage: scripts/run_methods.sh "IA169 NJ037 FL001 CA794" "0 1 2" [WAIT_LOG]
# Seeds are the outer loop so every configuration has seed 0 results first. GPU (MPS) runs are strictly sequential.
# If WAIT_LOG is given, waits until it reports ALL DONE / FAILED / stopping (MPS cannot share two trainings).
PY=${PY:-python}
REGIONS=(${=1}); SEEDS=(${=2})
if [ -n "$3" ]; then until grep -qE "ALL DONE|FAILED|stopping" $3 2>/dev/null; do sleep 120; done; fi
CFGS=("soft unet_r18 soft" "llp_noent unet_r18 llp_noent" "llp_l1 unet_r18 llp_l1"
      "llp deeplabv3p_r18 llp-dlv3p" "dominant deeplabv3p_r18 dominant-dlv3p"
      "llp segformer_b0 llp-segf" "dominant segformer_b0 dominant-segf")
for pass in 1 2 3; do  # passes 2 and 3 only rerun what did not finish (same seed, same settings)
for s in $SEEDS; do
  for A in $REGIONS; do
    for c in $CFGS; do
      set -- ${=c}; R=runs/${A}_${TAG:-v2}_$3_s${s}
      [ -f $R/prob.tif ] && continue
      echo "$(date +%H:%M) train $R"
      $PY -W ignore scripts/train.py data/pilot/$A $1 $R --arch $2 --iters 3000 --seed $s --split_seed 0 --pct ${PCT:-mu_group_pct_v2.csv} > $R.log 2>&1 || echo "FAILED $R"
    done
  done
done
done
miss=0; for s in $SEEDS; do for A in $REGIONS; do for c in $CFGS; do set -- ${=c}; [ -f runs/${A}_${TAG:-v2}_$3_s${s}/prob.tif ] || { echo "MISSING ${A} $3 s$s"; miss=$((miss+1)); }; done; done; done
echo "$(date +%H:%M) grid: $miss runs missing"
for A in $REGIONS; do
  $PY -W ignore scripts/evaluate.py data/pilot/$A runs/${A}_${TAG:-v2}_*_s* > runs/eval_${A}_${TAG:-v2}_methods.txt 2>&1
done
echo "$(date +%H:%M) METHODS DONE"
