#!/usr/bin/env bash
# Collects lists and small samples of the sources, so that the pipelines can be written on a machine without open internet.
set -uo pipefail
mkdir -p look && cd look
for r in indian_admin_boundaries opendata; do
  gh api "repos/ramSeraph/$r/releases?per_page=100" --jq '.[] | .tag_name as $t | .assets[] | [$t, .name, .size] | @tsv' > "$r.tsv"
done
wc -l ./*.tsv
gh release download lgd-latest -R ramSeraph/opendata -p '*' -D lgd --clobber 2>&1 | tail -3 || true
du -sh lgd; ls -la lgd | head -80
git clone -q --depth 1 https://github.com/protomaps/basemaps basemaps && ls basemaps/tiles && git -C basemaps log -1 --format=%cd
cp basemaps/tiles/src/main/java/com/protomaps/basemap/Basemap.java . && rm -rf basemaps/.git basemaps/app basemaps/sprites
for z in southern eastern central; do curl -sIL -m 30 "https://download.geofabrik.de/asia/india/$z-zone-latest.osm.pbf" | grep -iE 'content-length|last-modified'; done
