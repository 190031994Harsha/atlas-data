#!/usr/bin/env bash
# Main roads, travel places and outlines from OpenStreetMap: Andhra Pradesh and the neighbours, so that routes may cross the state line.
set -euo pipefail
sudo apt-get install -y -qq osmium-tool >/dev/null
mkdir -p work/raw work/out && cd work/raw
OUT="${OUT:-../out}" # graph.sh sets another folder, so that only its own files are handed over
AGENT="bharat-atlas-travel/0.1"
for s in andhra_pradesh telangana odisha chhattisgarh karnataka tamil_nadu; do
  curl -fsSL --retry 3 --max-time 900 -A "$AGENT" -o $s.osm.pbf "https://download.openstreetmap.fr/extracts/asia/india/$s-latest.osm.pbf"
  ls -la $s.osm.pbf; osmium fileinfo $s.osm.pbf | grep -i -E "timestamp|bounds" || true
  osmium extract -s complete_ways -b 76.4,12.3,85.2,19.7 $s.osm.pbf -o cut-$s.osm.pbf
  sleep 3
done
osmium merge cut-*.osm.pbf -o all.osm.pbf
R=motorway,trunk,primary,secondary,tertiary,motorway_link,trunk_link,primary_link,secondary_link,tertiary_link
# The no-label filter runs here, in the job, before anything is kept: the artifact of a public repository can be read by others.
# Every named way and area goes in, because the rules also look at names.
osmium tags-filter all.osm.pbf nwr/highway=$R,construction,proposed,rest_area,services,toll_gantry,mountain_pass,traffic_signals w/construction n/barrier \
  r/type=restriction wr/name wr/landuse=military,spaceport nwr/military nwr/aeroway nwr/man_made wr/building=military,bunker,barracks wr/industrial wr/resource wr/mineral \
  nwr/generator:source=nuclear nwr/plant:source=nuclear \
  nwr/amenity nwr/railway=station,halt,level_crossing nwr/tourism nwr/historic nwr/natural nwr/waterway=waterfall,dam nwr/leisure nwr/boundary nwr/mountain_pass \
  nwr/place nwr/healthcare nwr/route=ferry -o raw-all.osm.pbf
# Small roads that meet a roundabout, so that its exits can be counted. They go through the no-label filter like everything else.
SMALL=unclassified,residential,living_street,service,road
osmium tags-filter all.osm.pbf w/junction=roundabout,circular -o round.osm.pbf
osmium getparents all.osm.pbf -I round.osm.pbf -o parents.osm.pbf
osmium tags-filter -R parents.osm.pbf w/highway=$SMALL -o arms-only.osm.pbf
osmium getid -r all.osm.pbf -I arms-only.osm.pbf -o arms.osm.pbf
osmium merge raw-all.osm.pbf arms.osm.pbf -o with-arms.osm.pbf && mv with-arms.osm.pbf raw-all.osm.pbf
PIP="pip install -q osmium shapely numpy pyyaml scipy"
if [ -n "${STREETS:-}" ]; then   # graph.sh: all small streets of the state and 30 km around it, places and house numbers. They go through the no-label filter like everything else.
  $PIP; osmium time-filter -F osh.pbf all.osm.pbf -o one.osm.pbf -f pbf      # one version of each object, `osmium extract` insists on it
  osmium tags-filter one.osm.pbf r/ISO3166-2=IN-AP -o state.osm.pbf
  python3 ../../pipelines/travel/jobs/near.py state.osm.pbf near.geojson
  osmium extract -s complete_ways -p near.geojson one.osm.pbf -o near.osm.pbf
  osmium tags-filter near.osm.pbf w/highway=$SMALL,pedestrian nwr/addr:housenumber nwr/highway=bus_stop n/traffic_calming w/waterway=canal,river -o streets.osm.pbf
  osmium merge raw-all.osm.pbf streets.osm.pbf -o with-streets.osm.pbf && mv with-streets.osm.pbf raw-all.osm.pbf; rm one.osm.pbf near.osm.pbf streets.osm.pbf
fi
# The extracts are cut at slightly different minutes, so an object can be there in two versions: keep the newest.
osmium time-filter -F osh.pbf raw-all.osm.pbf -o newest.osm.pbf -f pbf && mv newest.osm.pbf raw-all.osm.pbf
ls -la raw-all.osm.pbf
cd ../.. && $PIP
if [ -n "${STREETS:-}" ]; then python3 pipelines/travel/jobs/whole.py work/raw/raw-all.osm.pbf work/raw/whole.osm.pbf; mv work/raw/whole.osm.pbf work/raw/raw-all.osm.pbf; fi
python3 -m pipelines.common.osm_filter work/raw/raw-all.osm.pbf work/raw/clean.osm.pbf
cd work/raw && mv clean.osm.pbf all.osm.pbf
osmium tags-filter all.osm.pbf w/highway=$R,$SMALL,pedestrian,construction,proposed w/construction n/barrier n/highway=toll_gantry,mountain_pass,crossing,traffic_signals n/railway=level_crossing r/type=restriction -o "$OUT"/roads.osm.pbf
osmium tags-filter all.osm.pbf \
  nwr/amenity=fuel,charging_station,hospital,clinic,police,restaurant,fast_food,cafe,food_court,toilets,bus_station,ferry_terminal \
  nwr/highway=rest_area,services nwr/barrier=toll_booth nwr/railway=station,halt nwr/tourism nwr/historic nwr/natural=peak,waterfall,cave_entrance,beach \
  nwr/waterway=waterfall,dam nwr/leisure=nature_reserve,park nwr/boundary=protected_area,national_park nwr/mountain_pass nwr/place=city,town,village,suburb,island \
  nwr/amenity=place_of_worship nwr/healthcare=hospital nwr/route=ferry -o "$OUT"/places.osm.pbf
if [ -n "${STREETS:-}" ]; then
  osmium tags-filter all.osm.pbf nwr/place=city,town,village,suburb,neighbourhood,quarter,hamlet nwr/addr:housenumber -o "$OUT"/search.osm.pbf
  osmium tags-filter all.osm.pbf nwr/amenity=place_of_worship,fuel,bus_station,marketplace,school,hospital,cinema,clock nwr/highway=bus_stop nwr/railway=station,level_crossing \
    nwr/man_made nwr/historic nwr/tourism=artwork nwr/memorial n/traffic_calming w/waterway=canal,river -o "$OUT"/marks.osm.pbf
  osmium fileinfo -e -g data.timestamp.last all.osm.pbf | tee "$OUT"/time.txt      # the newest change in the data: part of the stamp that ties streets and core together
fi
osmium tags-filter all.osm.pbf r/boundary=administrative -o adm0.osm.pbf
osmium tags-filter adm0.osm.pbf r/admin_level=4,5 -o "$OUT"/adm.osm.pbf
