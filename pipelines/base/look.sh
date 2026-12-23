#!/usr/bin/env bash
# Columns and small samples of the outline files and of OpenStreetMap relations, so that units.py can be written offline.
set -uo pipefail
mkdir -p look work; pip install -q py7zr geopandas pyarrow osmium shapely; sudo apt-get install -y -qq osmium-tool >/dev/null
gh release view lgd-latest -R ramSeraph/opendata --json assets --jq '.assets[].name' | grep 08Dec2026 | grep -E 'urban|coverage|gp_map|invalid|tlb' > look/names.txt
for n in urban_local_bodies statewise_ulbs_coverage; do gh release download lgd-latest -R ramSeraph/opendata -p "$n.08Dec2026.csv.7z" -D work/lgd --clobber; done
R=ramSeraph/indian_admin_boundaries
gh release download subdistricts -R $R -p LGD_Subdistricts.parquet -D work & gh release download states -R $R -p SOI_States.parquet -p LGD_States.parquet -D work &
gh release download urban -R $R -p SBM_ULBs.parquet -D work & gh release download villages -R $R -p LGD_Villages.parquet -D work &
curl -sSfL -m 600 -A "bharat-atlas-build/0.1" -o work/s.osm.pbf https://download.geofabrik.de/asia/india/southern-zone-latest.osm.pbf & wait
python - <<'P' > look/report.txt 2>&1
import csv, glob, json, py7zr, pyarrow.parquet as pq, pyarrow.dataset as ds, pyarrow.compute as pc
for f in glob.glob("work/lgd/*.7z"): py7zr.SevenZipFile(f).extractall("work/lgd")
for f in glob.glob("work/lgd/**/*.csv", recursive=True):
    rows = list(csv.reader(open(f, encoding="utf-8-sig"))); ap = [r for r in rows[1:] if any("andhra pradesh" in c.lower() for c in r)]
    print(f, len(rows), len(ap), rows[0]); csv.writer(open("look/" + f.split("/")[-1], "w", newline="", encoding="utf-8")).writerows([rows[0]] + ap)
for f in sorted(glob.glob("work/*.parquet")):
    t = pq.ParquetFile(f); names = [c for c in t.schema_arrow.names if c.lower() not in ("geometry", "geom", "bbox")]
    print("\n==", f, t.metadata.num_rows, t.schema_arrow.names)
    print(json.dumps(t.read_row_group(0, columns=names).slice(0, 2).to_pylist(), default=str, ensure_ascii=False))
    d = ds.dataset(f)
    if "States" in f: print(json.dumps(d.to_table(columns=names).to_pylist(), default=str, ensure_ascii=False)); continue
    tab = d.to_table(columns=names)
    for c in names:
        v = tab[c].combine_chunks()
        if str(v.type) in ("string", "large_string"):
            hit = pc.sum(pc.match_substring(pc.utf8_lower(v), "andhra")).as_py() or 0
            if hit: print("column", c, "andhra rows", hit)
P
osmium tags-filter -R work/s.osm.pbf r/boundary=administrative -o work/rel.osm.pbf
python - <<'P' > look/relations.tsv
import osmium
for o in osmium.FileProcessor("work/rel.osm.pbf", osmium.osm.RELATION):
    t = {x.k: x.v for x in o.tags}
    if t.get("admin_level") in ("4", "5", "6") : print(o.id, json.dumps(t, ensure_ascii=False) if False else "\t".join(f"{k}={v}" for k, v in t.items() if k in ("name", "name:en", "name:te", "admin_level", "wikidata", "ref:LGD", "start_date", "ISO3166-2") or "lgd" in k.lower()), sep="\t")
P
osmium tags-count work/rel.osm.pbf admin_level 'admin_level=*' > look/levels.txt
