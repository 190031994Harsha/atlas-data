#!/usr/bin/env bash
# Raw OpenStreetMap extract of the state plus rim, cleaned with the no-label rules: work/ap.osm.pbf
set -euo pipefail
mkdir -p work && cd work
get() { curl -sSfL --connect-timeout 20 --retry "$1" --retry-delay 20 --retry-connrefused --retry-all-errors -m 900 -A "bharat-atlas-build/0.1" -o "$2.osm.pbf" "$3"; }

# First source: three zones of one snapshot. Second, when that server does not answer: the states of OpenStreetMap France, each a few minutes apart.
geofabrik() {
  for z in southern eastern central; do get 2 "$z" "https://download.geofabrik.de/asia/india/$z-zone-latest.osm.pbf" || return 1; sleep 2; done
  parts="southern eastern central"; home=southern
}
france() {
  parts="andhra_pradesh telangana karnataka tamil_nadu odisha chhattisgarh"; home=andhra_pradesh       # all states within 30 km; one missing file stops the build
  for z in $parts; do get 6 "$z" "https://download.openstreetmap.fr/extracts/asia/india/$z-latest.osm.pbf" || return 1; sleep 2; done
}
if geofabrik; then echo "source: Geofabrik"; else rm -f southern.osm.pbf eastern.osm.pbf central.osm.pbf; france; echo "source: OpenStreetMap France"; fi

osmium tags-filter "$home.osm.pbf" r/ISO3166-2=IN-AP -o state.osm.pbf --overwrite
(cd .. && python -m pipelines.base.area work/state.osm.pbf work/area.geojson 30)
for z in $parts; do osmium extract -s smart -p area.geojson "$z.osm.pbf" -o "part-$z.osm.pbf" --overwrite & done; wait
osmium merge part-*.osm.pbf -o merged.osm.pbf --overwrite
# files that are a few minutes apart can hold two versions of one object: only the newest stays
osmium time-filter -F osh.pbf merged.osm.pbf -f osm.pbf -o raw.osm.pbf --overwrite
osmium fileinfo "$home.osm.pbf" | grep -i timestamp || true
for z in $parts; do rm -f "$z.osm.pbf" "part-$z.osm.pbf"; done; rm -f merged.osm.pbf
[ -n "${RAW_ONLY:-}" ] && exit 0      # another build needs only the areas to clear and has the cleaned extract already
(cd .. && time python -m pipelines.common.osm_filter work/raw.osm.pbf work/ap-unsorted.osm.pbf)
osmium sort ap-unsorted.osm.pbf -o plain.osm.pbf --overwrite
# Telugu names stand in the tiles, so that none comes late; then the no-label rules look at every name once more
(cd .. && time python -m pipelines.base.osm_telugu work/plain.osm.pbf work/ap.osm.pbf && python -c 'import sys; from pipelines.common.osm_filter import leaks; n = sum(leaks("work/ap.osm.pbf").values()); print("left over with Telugu names:", n); sys.exit(n > 0)')
rm -f raw.osm.pbf ap-unsorted.osm.pbf plain.osm.pbf
ls -la
