#!/usr/bin/env bash
# Collects lists and small samples of the sources, so that the pipelines can be written on a machine without open internet.
set -uo pipefail
mkdir -p look work
for r in indian_admin_boundaries opendata; do
  gh api --paginate "repos/ramSeraph/$r/releases?per_page=30" --jq '.[] | .tag_name as $t | .assets[] | [$t, .name, .size] | @tsv' | grep -vE '^lgd-(latest|archive)' > "look/$r.tsv"
done
pip install -q py7zr
for n in states districts subdistricts villages urban_bodies; do gh release download lgd-latest -R ramSeraph/opendata -p "$n.08Dec2026.csv.7z" -D work/lgd --clobber || echo "no $n"; done
gh release view lgd-latest -R ramSeraph/opendata --json assets --jq '.assets[].name' | sed -E 's/\.[0-9]+[A-Z][a-z]+[0-9]+\././' | sort | uniq -c > look/lgd_files.txt
python - <<'P'
import csv, glob, os, py7zr
for f in glob.glob("work/lgd/*.7z"):
    py7zr.SevenZipFile(f).extractall("work/lgd")
for f in glob.glob("work/lgd/**/*.csv", recursive=True):
    rows = list(csv.reader(open(f, encoding="utf-8-sig")))
    h = rows[0]; ap = [r for r in rows[1:] if any("andhra pradesh" in c.lower() for c in r)]
    if "states" in f: ap = rows[1:]
    print(os.path.basename(f), len(rows) - 1, len(ap), h)
    with open("look/" + os.path.basename(f), "w", encoding="utf-8", newline="") as g:
        csv.writer(g).writerows([h] + ap)
P
git clone -q --depth 1 https://github.com/protomaps/basemaps work/basemaps && cp work/basemaps/tiles/src/main/java/com/protomaps/basemap/Basemap.java work/basemaps/tiles/pom.xml look/
