#!/bin/zsh
# DSMART baseline on the pilots (CPU only; can run alongside GPU training).
# usage: scripts/run_dsmart.sh "IA169 NJ037 FL001 CA794" "0 1 2"
PY=${PY:-python}
REGIONS=(${=1}); SEEDS=(${=2})
for s in $SEEDS; do
  for A in $REGIONS; do
    R=runs/${A}_${TAG:-v2}_dsmart_s${s}
    [ -f $R/prob.tif ] && continue
    echo "$(date +%H:%M) dsmart $R"
    $PY -W ignore scripts/dsmart.py data/pilot/$A $R --seed $s --pct ${PCT:-mu_group_pct_v2.csv} > $R.log 2>&1 || echo "FAILED $R"
  done
done
echo "$(date +%H:%M) DSMART DONE"
