"""Places a traveller needs, from the cleaned OpenStreetMap file: everywhere in the state and 25 km around it, farther out only beside the big roads
of the road graph (so that a way from Hyderabad, Bengaluru or Chennai is not empty).

    PYTHONPATH=. python pipelines/travel/along.py work/osm out/travel
Writes out/travel/along/<kind>.json: {"kind", "source", "as_of", "fields", "items": [[lon, lat, English, Telugu, detail], ...]}
"""
from __future__ import annotations
import datetime, json, re, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
import osmium, shapely
from pipelines.common.no_label import NoLabel
from pipelines.travel.clean import fine
sys.path.append(str(Path(__file__).resolve().parent))      # also when a test imports this file from the root
from graph import state_area  # noqa: E402

RULES = NoLabel()
BIG = {"motorway", "trunk", "primary"}
FAR = {"toll": 60, "fuel": 250, "charger": 800, "hospital": 700, "police": 500, "food": 150, "rest": 200, "station": 1500}     # metres beside a big road, outside the state
KINDS = ["toll", "fuel", "charger", "hospital", "police", "food", "rest", "station", "bus"]


def kind_of(t: dict) -> str | None:
    a, h = t.get("amenity"), t.get("highway")
    if t.get("disused") == "yes" or t.get("abandoned") == "yes" or any(k.startswith(("disused:", "abandoned:")) for k in t): return None
    if t.get("barrier") == "toll_booth": return "toll"
    if a == "fuel": return "fuel"
    if a == "charging_station": return "charger"
    if a == "hospital" or t.get("healthcare") == "hospital": return "hospital"
    if a == "police": return "police"
    if a in ("restaurant", "fast_food", "cafe", "food_court"): return "food"
    if h in ("rest_area", "services") or a == "toilets": return "rest"
    if t.get("railway") in ("station", "halt") and t.get("station") not in ("subway", "light_rail"): return "station"
    if a == "bus_station": return "bus"
    return None


def names(t: dict) -> tuple[str, str]:
    en, te = t.get("name:en") or "", t.get("name:te") or ""
    n = t.get("name") or ""
    if re.search(r"[\u0c00-\u0c7f]", n): te = te or re.sub(r"[^\u0c00-\u0c7f\u200c .,()0-9-]", "", n).strip()
    elif not re.search(r"[^\x00-\u024f\u2013\u2019]", n): en = en or n
    return re.sub(r"\s+", " ", en).strip()[:70], re.sub(r"\s+", " ", te).strip()[:70]


PERSON = re.compile(r"\b(dr|doctor|prof|mr|mrs)\b\.?|డా[.॥]|డాక్టర్", re.I)       # a practice or a gift under the name of a person: the place stays, the name goes
OTHER_CARE = re.compile(r"\b(veterinary|animal|dental|dentist|dento\w*|orthodont\w*|homoe?o\w*|homeo\w*|skin|cosmetic|fertility|ivf|eye|optic\w*)\b", re.I)   # no help after an accident


def detail(kind: str, t: dict) -> str:
    """One short fact that OpenStreetMap states, as key words the app translates."""
    out = []
    if kind == "fuel":
        b = t.get("brand") or t.get("operator") or ""
        if b and len(b) < 40: out.append(b)
        if t.get("fuel:cng") == "yes": out.append("cng")
    if kind == "charger":
        out += [k.split(":")[1] for k in t if re.fullmatch(r"socket:(type2|type2_combo|ccs2?|chademo|type6|type2_cable)", k) and t[k] != "no"]
        if t.get("operator") and len(t["operator"]) < 40: out.append(t["operator"])
    if kind == "hospital" and t.get("emergency") == "yes": out.append("emergency")
    if kind == "rest":
        out.append("toilets" if t.get("amenity") == "toilets" else "rest")
    if kind == "food" and t.get("diet:vegetarian") in ("yes", "only"): out.append("veg")
    if t.get("opening_hours") and len(t["opening_hours"]) < 40: out.append("h:" + t["opening_hours"])
    return ";".join(out)


def main(src: Path, out: Path) -> None:
    near = state_area(src / "adm.osm.pbf").buffer(0.225); shapely.prepare(near)
    rows = defaultdict(list)
    lines = []
    for w in osmium.FileProcessor(str(src / "roads.osm.pbf")).with_locations().with_filter(osmium.filter.KeyFilter("highway")):
        if w.is_way() and w.tags["highway"] in BIG:
            p = [(n.lon, n.lat) for n in w.nodes if n.location.valid()]
            if len(p) > 1 and not shapely.contains_xy(near, *p[len(p) // 2]): lines.append(shapely.linestrings(p))
    tree = shapely.STRtree(lines); print(len(lines), "big roads outside")
    for o in osmium.FileProcessor(str(src / "places.osm.pbf")).with_locations().with_areas():
        s = o.type_str()
        if s == "r": continue
        t = {x.k: x.v for x in o.tags}
        k = kind_of(t)
        if not k or RULES.verdict(t).drop: continue
        if s == "n": x, y = o.location.lon, o.location.lat
        elif s == "a":
            pts = [(n.lon, n.lat) for r in o.outer_rings() for n in r if n.location.valid()]
            if not pts: continue
            x, y = np.mean(pts, axis=0)
        elif s == "w":
            pts = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
            if not pts or (len(pts) > 3 and pts[0] == pts[-1]): continue       # closed ways come again as areas
            x, y = np.mean(pts, axis=0)
        else: continue
        if not shapely.contains_xy(near, x, y) and (k not in FAR or not len(tree.query(shapely.points(x, y), predicate="dwithin", distance=FAR[k] / 109_000))): continue
        en, te = names(t)
        if k == "hospital" and OTHER_CARE.search(en): continue
        if not en and not te and k not in ("toll", "fuel", "charger", "rest"): continue
        if k in ("hospital", "rest", "food") and PERSON.search(en + " " + te): en = te = ""
        if not fine(k, en, te, detail(k, t)): continue
        rows[k].append([round(float(x), 5), round(float(y), 5), en, te, detail(k, t)])
    stamp = osmium.io.Reader(str(src / "places.osm.pbf")).header().get("osmosis_replication_timestamp") or datetime.date.today().isoformat()
    (out / "along").mkdir(parents=True, exist_ok=True)
    for k in KINDS:
        # the same place as a point and as an outline, or every lane of one toll plaza: once is enough
        reach = {"toll": 0.006, "fuel": 0.0008, "hospital": 0.001, "station": 0.004}.get(k, 0.0006)
        rows[k].sort(key=lambda r: (-bool(r[2]) - bool(r[3]) - bool(r[4]), r[0], r[1])); kept, cells = [], defaultdict(list)
        for r in rows[k]:
            c = (int(r[0] / reach), int(r[1] / reach))
            if any(abs(q[0] - r[0]) < reach and abs(q[1] - r[1]) < reach and (k in ("toll", "station") or not q[2] or not r[2] or q[2].lower() == r[2].lower())
                   for i in (-1, 0, 1) for j in (-1, 0, 1) for q in cells[c[0] + i, c[1] + j]): continue
            cells[c].append(r); kept.append(r)
        kept.sort()
        f = out / "along" / f"{k}.json"
        f.write_text(json.dumps({"kind": k, "source": "src:osm", "as_of": stamp[:10], "fields": ["lon", "lat", "en", "te", "detail"], "items": kept}, ensure_ascii=False, separators=(",", ":")), "utf-8")
        print(k, len(kept), "of", len(rows[k]), f.stat().st_size, "bytes; with name", sum(bool(r[2] or r[3]) for r in kept), "telugu", sum(bool(r[3]) for r in kept))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    main(*map(Path, sys.argv[1:3]))
