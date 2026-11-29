#!/bin/zsh
# one tile, skipping finished ones (called by run_conus.sh through xargs)
C=${GEOMORPH_DATA:-$HOME/GeomorphData}/conus
[ -f $C/tiles/$1/meta.json ] && exit 0
${PY:-python} -W ignore scripts/conus_tile.py $1 $C/dem30/dem30.vrt $C/tiles > $C/logs/$1.log 2>&1 || echo "FAILED $1"
