#!/bin/zsh
# CONUS pipeline: tiles (covariates + bags) -> train LLP and dominant -> predict -> evaluate -> mosaic.
# usage: [ITERS=N RUNS=runs OUT=results/conus TAG=] scripts/run_conus.sh   (run from repo root; detached: nohup ... >> LOG 2>&1 &)
export PATH=/opt/homebrew/bin:$PATH; PY=${PY:-python}; C=${GEOMORPH_DATA:-$HOME/GeomorphData}/conus; T=$C/tiles; R=$C/${RUNS:-runs}; ITERS=${ITERS:-20000}; OUT=${OUT:-results/conus}; TAG=${TAG:-}
mkdir -p $T $R $C/logs $OUT
until grep -q "vrt with" $C/dem30.log; do sleep 60; done
echo "$(date +%H:%M) tiles start"
for pass in 1 2; do  # second pass retries failures
  grep -v '^$' $C/tile_ids.txt | xargs -P ${NPROC:-6} -n 1 scripts/conus_tile_one.sh
done
NT=$(find $T -name meta.json | wc -l); echo "$(date +%H:%M) tiles done: $NT / $(grep -c . $C/tile_ids.txt)"
[ $NT -lt 340 ] && { echo "too many tile failures, stopping"; exit 1; }
for m in llp dominant; do
  [ -f $R/$m/model.pt ] && [ -f $R/$m/loss.csv ] || for try in 1 2 3 4 5; do  # retries resume from ckpt.pt after GPU (MPS) errors
    echo "$(date +%H:%M) train $m (attempt $try)"
    $PY -W ignore scripts/train_conus.py $T $m $R/$m --iters $ITERS --pct ${PCT:-data/conus/mu_group_pct_v2_conus.csv} >> $R/$m.log 2>&1 && break
    echo "$(date +%H:%M) FAILED train $m (attempt $try)"; sleep 60
  done
  # never evaluate an unfinished model (loss.csv is written only at the last iteration)
  [ -f $R/$m/loss.csv ] || { echo "$(date +%H:%M) STOP: $m did not finish training"; exit 1; }
done
retry() { for k in 1 2 3 4 5; do "${@:2}" && return 0; echo "$(date +%H:%M) $1 attempt $k did not finish"; sleep 60; done; echo "STOP: $1"; return 1; }
echo "$(date +%H:%M) predict"
pred_llp() { $PY -W ignore scripts/predict_conus.py $T $R/llp >> $R/predict_llp.log 2>&1; }
pred_dom() { $PY -W ignore scripts/predict_conus.py $T $R/dominant --test_only >> $R/predict_dominant.log 2>&1; }
retry "predict llp" pred_llp || exit 1
retry "predict dominant" pred_dom || exit 1
echo "$(date +%H:%M) evaluate"
$PY -W ignore scripts/eval_conus.py $T $R/llp $R/dominant > $R/eval.txt 2>&1 || { echo "STOP: eval"; exit 1; }
cp $R/eval.txt $OUT/; for m in llp dominant; do cp $R/$m/eval_conus.json $OUT/eval_conus_$m.json; cp $R/$m/eval_tiles.csv $OUT/eval_tiles_$m.csv; cp $R/$m/meta.json $OUT/meta_$m.json; done
echo "$(date +%H:%M) mosaic"
$PY scripts/conus_mask_class.py $T $R/llp 6 > $R/mask.log 2>&1 || echo "FAILED mask"  # land only: drop mukey 0 and water map units
gdalbuildvrt -q $R/llp/class_masked.vrt $R/llp/class_masked/*.tif
gdal_translate -q -of COG -co COMPRESS=ZSTD -co NUM_THREADS=ALL_CPUS -co OVERVIEW_RESAMPLING=MODE $R/llp/class_masked.vrt $C/conus_landform_class_30m$TAG.tif
gdal_translate -q -outsize 2% 0 -r mode $C/conus_landform_class_30m$TAG.tif $C/conus_landform_class_quicklook$TAG.tif
echo "$(date +%H:%M) ALL DONE"
