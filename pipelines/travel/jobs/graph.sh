#!/usr/bin/env bash
# The whole road graph in one job: roads of OpenStreetMap through the no-label filter, heights, built-up land, graph.py. Then all small streets (streets.py).
# Hands over roads-*.bin; streets.pmtiles goes into the release `tiles`.
set -euo pipefail
mkdir -p work/osm work/dem work/wc work/out
AGENT="bharat-atlas-travel/0.1"
get() { curl -sS --retry 3 --max-time 600 -A "$AGENT" -w '%{http_code}\n' -o "$2.part" "$1" | tail -1 | { read -r code; case "$code" in 200) mv "$2.part" "$2" ;; 404) rm -f "$2.part" ;; *) echo "failed: $1 $code"; exit 1 ;; esac; }; }
( for la in 12 13 14 15 16 17 18 19; do for lo in 076 077 078 079 080 081 082 083 084 085; do   # 404 = only sea
    n="Copernicus_DSM_COG_10_N${la}_00_E${lo}_00_DEM"; get "https://copernicus-dem-30m.s3.amazonaws.com/$n/$n.tif" "work/dem/$n.tif"
  done; done ) & dem=$!
( for la in 12 15 18; do for lo in 075 078 081 084; do
    get "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N${la}E${lo}_Map.tif" "work/wc/N${la}E${lo}.tif"
  done; done ) & wc=$!
STREETS=1 OUT="$PWD/work/osm" bash pipelines/travel/jobs/osm.sh
wait $dem; wait $wc
ls work/dem | wc -l; ls -la work/wc; rm -rf work/raw
pip install -q rasterio scipy pmtiles zopfli
PYTHONPATH=. python3 -m pipelines.travel.streets work/osm work work/out work/streets.pmtiles
mv work/streets.json work/out/streets-report.json      # numbers only; do not copy it into out/travel
ls -la work/streets.pmtiles   # the workflow puts it into the release `tiles`
