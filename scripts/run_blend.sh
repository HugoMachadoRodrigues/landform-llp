#!/bin/zsh
# Remove tile seams from a finished CONUS run: drainage covariates in the tile buffers -> blended predictions -> evaluation, mask, mosaic.
# usage: [RUNS=runs60k_v3b FROM=runs60k_v3w OUT=results/conus60k_v3b TAG=_60k_v3b NPROC=3] scripts/run_blend.sh   (from the repo root, detached)
export PATH=/opt/homebrew/bin:$PATH OMP_NUM_THREADS=2 GDAL_CACHEMAX=512
PY=${PY:-python}; C=${GEOMORPH_DATA:-$HOME/GeomorphData}/conus; T=$C/tiles; FROM=$C/${FROM:-runs60k_v3w}; R=$C/${RUNS:-runs60k_v3b}; OUT=${OUT:-results/conus60k_v3b}; TAG=${TAG:-_60k_v3b}
mkdir -p $OUT; say() { echo "$(date +%H:%M) $*"; }
for m in llp dominant; do  # the original run is kept; pred is a copy (APFS clone where available)
  [ -d $R/$m/pred ] && continue
  mkdir -p $R/$m; cp $FROM/$m/{model.pt,loss.csv,meta.json} $R/$m/; cp -cR $FROM/$m/pred $R/$m/pred 2>/dev/null || cp -R $FROM/$m/pred $R/$m/pred
done
ids() { grep -L '"empty": true' $T/*/meta.json | awk -F/ '{n=$(NF-1); split(n,a,"_"); print a[3], a[2], n}' | sort -k1,1nr -k2,2n | awk '{print $3}'; }
hydro() { ids | nice xargs -P ${NPROC:-3} -n 1 $PY -W ignore scripts/conus_hydro_buffer.py $T $C/dem30/dem30.vrt; }
blend() { local a=(); [ $1 = dominant ] && a=(--test_only)
  for k in 1 2 3 4 5; do nice $PY -W ignore scripts/blend_conus.py $T $R/$1 $a >> $R/blend_$1.log 2>&1 && return 0; say "blend $1 attempt $k did not finish"; sleep 60; done; return 1; }
say "start: $(ids | wc -l) tiles"
blend llp & P1=$!; blend dominant & P2=$!
hydro >> $C/hydro_buf.log 2>&1; hydro >> $C/hydro_buf.log 2>&1   # second pass retries failures
for t in $(ids); do [ -f $T/$t/hydro_buf.npz ] || { say "STOP: no drainage buffer for $t"; pkill -P $P1; pkill -P $P2; kill $P1 $P2; exit 1; }; done
say "drainage buffers done"
wait $P1 || { say "STOP: blend llp"; exit 1; }; say "llp blended"
wait $P2 || { say "STOP: blend dominant"; exit 1; }; say "dominant blended"
( nice $PY scripts/conus_mask_class.py $T $R/llp 4 > $R/mask.log 2>&1 && gdalbuildvrt -q $R/llp/class_masked.vrt $R/llp/class_masked/*.tif &&
  gdal_translate -q -of COG -co COMPRESS=ZSTD -co NUM_THREADS=4 -co OVERVIEW_RESAMPLING=MODE $R/llp/class_masked.vrt $C/conus_landform_class_30m$TAG.tif &&
  gdal_translate -q -outsize 2% 0 -r mode $C/conus_landform_class_30m$TAG.tif $C/conus_landform_class_quicklook$TAG.tif && say "mosaic done" || say "FAILED mosaic" ) &
nice $PY -W ignore scripts/eval_conus.py $T $R/llp $R/dominant > $R/eval.txt 2>&1 || { say "STOP: eval"; exit 1; }
cp $R/eval.txt $OUT/; for m in llp dominant; do cp $R/$m/eval_conus.json $OUT/eval_conus_$m.json; cp $R/$m/eval_tiles.csv $OUT/eval_tiles_$m.csv; cp $R/$m/meta.json $OUT/meta_$m.json; done
$PY -W ignore scripts/conus_tile_stats.py $OUT > $OUT/tile_stats.txt 2>&1 || say "FAILED tile stats"
wait; say "BLEND RUN DONE"
