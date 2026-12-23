"""Inside the workflow: fire stations and cyclone shelters from the CLEANED extract `ap.osm.pbf` (never a raw one).

    PYTHONPATH=. python pipelines/safety/job_osm.py ap.osm.pbf hand
"""
import json, sys
from collections import Counter
from pathlib import Path
import osmium
from pipelines.common.no_label import NoLabel
from pipelines.safety.common import is_shelter
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "travel"))
from along import names, PERSON  # noqa: E402

src, out = sys.argv[1], Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
rules, rows, seen = NoLabel(), {"fire": [], "shelter": []}, Counter()
for o in osmium.FileProcessor(src).with_locations().with_areas().with_filter(osmium.filter.EmptyTagFilter()):
    s, t = o.type_str(), {x.k: x.v for x in o.tags}
    if s == "r": continue
    if any(k.startswith(("disused:", "abandoned:", "demolished:")) for k in t) or t.get("disused") == "yes" or t.get("abandoned") == "yes": continue
    if t.get("building") in ("proposed", "construction") or "proposed" in t: continue       # not there yet
    k = "fire" if t.get("amenity") == "fire_station" else "shelter" if is_shelter(t) else None
    if not k or rules.verdict(t).drop: continue
    if s == "n": p = [(o.location.lon, o.location.lat)]
    elif s == "a": p = [(n.lon, n.lat) for r in o.outer_rings() for n in r if n.location.valid()]
    else:
        p = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
        if len(p) > 3 and p[0] == p[-1]: continue
    if not p: continue
    en, te = names(t)
    if PERSON.search(en + " " + te): en = te = ""
    rows[k].append([round(sum(x for x, _ in p) / len(p), 5), round(sum(y for _, y in p) / len(p), 5), en, te])
    seen[k + ": " + ",".join(sorted(f"{q}={t[q]}" for q in ("amenity", "building", "emergency", "shelter_type", "social_facility", "office") if q in t))] += 1
stamp = osmium.io.Reader(src).header().get("osmosis_replication_timestamp") or ""
(out / "points.json").write_text(json.dumps({"as_of": stamp[:10], **rows}, ensure_ascii=False), "utf-8")
print(stamp, {k: len(v) for k, v in rows.items()}); print(seen)
