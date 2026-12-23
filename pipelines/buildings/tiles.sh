#!/usr/bin/env bash
# tiles.sh IN.geojsonl OUT.pmtiles : zoom 13 to 14, layer b. Below 150 m2 only from zoom 14 (set in lines.py); nothing dropped at zoom 14.
set -euo pipefail
tippecanoe -q -P -f -o "$2" -l b -Z13 -z14 --full-detail=12 --low-detail=11 --no-tile-size-limit --no-feature-limit \
  --no-tiny-polygon-reduction -T h:int -T a:int -T t:int -T y:int -T e:int \
  -N "Buildings" -A "Google Open Buildings (ODbL option), OpenStreetMap contributors (types, names)" "$1"
ls -l "$2"
