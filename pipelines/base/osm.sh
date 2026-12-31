#!/usr/bin/env bash
# Raw OpenStreetMap extract of the state plus rim, cleaned with the no-label rules: work/ap.osm.pbf
set -euo pipefail
mkdir -p work && cd work
for z in southern eastern central; do
  curl -sSfL --retry 8 --retry-delay 60 --retry-connrefused --retry-all-errors -m 900 -A "bharat-atlas-build/0.1" -o "$z.osm.pbf" "https://download.geofabrik.de/asia/india/$z-zone-latest.osm.pbf"
  sleep 2
done
osmium tags-filter southern.osm.pbf r/ISO3166-2=IN-AP -o state.osm.pbf --overwrite
(cd .. && python -m pipelines.base.area work/state.osm.pbf work/area.geojson 30)
for z in southern eastern central; do osmium extract -s smart -p area.geojson "$z.osm.pbf" -o "part-$z.osm.pbf" --overwrite & done; wait
osmium merge part-*.osm.pbf -o raw.osm.pbf --overwrite
osmium fileinfo southern.osm.pbf | grep -i timestamp || true
rm -f southern.osm.pbf eastern.osm.pbf central.osm.pbf part-*.osm.pbf
[ -n "${RAW_ONLY:-}" ] && exit 0      # another build needs only the areas to clear and has the cleaned extract already
(cd .. && time python -m pipelines.common.osm_filter work/raw.osm.pbf work/ap-unsorted.osm.pbf)
osmium sort ap-unsorted.osm.pbf -o plain.osm.pbf --overwrite
# Telugu names stand in the tiles, so that none comes late; then the no-label rules look at every name once more
(cd .. && time python -m pipelines.base.osm_telugu work/plain.osm.pbf work/ap.osm.pbf && python -c 'import sys; from pipelines.common.osm_filter import leaks; n = sum(leaks("work/ap.osm.pbf").values()); print("left over with Telugu names:", n); sys.exit(n > 0)')
rm -f raw.osm.pbf ap-unsorted.osm.pbf plain.osm.pbf
ls -la
