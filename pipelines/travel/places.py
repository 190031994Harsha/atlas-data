"""Cities and towns (not villages: the search index of the base map has them) for the planner's from and to fields.  PYTHONPATH=. python pipelines/travel/places.py work/osm out/travel"""
import json, re, sys
from pathlib import Path
import osmium, shapely
from pipelines.common.no_label import NoLabel
sys.path.insert(0, str(Path(__file__).parent))
from along import names
from graph import state_area
src, out = Path(sys.argv[1]), Path(sys.argv[2])
R = NoLabel(); state = state_area(src / "adm.osm.pbf"); near = state.buffer(0.1); shapely.prepare(near)
RANK = {"city": 0, "town": 1}
rows, seen = [], set()
for o in osmium.FileProcessor(str(src / "places.osm.pbf"), osmium.osm.NODE).with_filter(osmium.filter.KeyFilter("place")):
    t = {x.k: x.v for x in o.tags}; k = t["place"]
    if k not in RANK or not R.name_ok(t.get("name"), place=k): continue
    x, y = o.location.lon, o.location.lat; inside = shapely.contains_xy(near, x, y)
    if not inside and k not in ("city", "town"): continue
    en, te = names(t)
    if not en or (en, round(x, 2), round(y, 2)) in seen: continue
    seen.add((en, round(x, 2), round(y, 2)))
    rows.append([round(x, 4), round(y, 4), en, te, RANK[k] + (0 if inside else 0.6)])
rows.sort(key=lambda r: (r[4], r[2], r[0])); ids = set()
for r in rows:                                                   # a name for links that says nothing but the town
    base = n = "c:" + re.sub(r"[^a-z0-9]+", "-", r[2].lower()).strip("-"); i = 2
    while n in ids: n = f"{base}-{i}"; i += 1
    ids.add(n); r.append(n)
f = out / "places.json"; f.write_text(json.dumps({"source": "src:osm", "fields": ["lon", "lat", "en", "te", "rank", "id"], "items": rows}, ensure_ascii=False, separators=(",", ":")), "utf-8")
print(len(rows), f.stat().st_size, [sum(r[4] == k for r in rows) for k in (0, .6, 1, 1.6)], sum(bool(r[3]) for r in rows), "telugu")
