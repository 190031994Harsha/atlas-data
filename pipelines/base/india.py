"""Small-scale map of India: main roads, rails, rivers, lakes, towns. Nothing outside the official outline, no borders.

    python -m pipelines.base.india CLEAN.osm.pbf OUT_FOLDER
"""
import json, re, sys
from collections import Counter
from pathlib import Path
import osmium, osmium.filter
import shapely
from pipelines.common.no_label import BORDER_NAME, without_border_names
from shapely.geometry import mapping

ROOT = Path(__file__).resolve().parents[2]
india = shapely.from_geojson(json.dumps(json.loads((ROOT / "out/units/india.geojson").read_text())["features"][0]["geometry"]))
parts = [p for p in shapely.get_parts(india)]
tree = shapely.STRtree(parts); [shapely.prepare(p) for p in parts]
out, make, count = Path(sys.argv[2]), osmium.geom.WKBFactory(), Counter()
ROADS = {"motorway": 4, "trunk": 5, "primary": 7}


def clip(g):
    """Only what lies inside the outline."""
    got = []
    for i in tree.query(g, predicate="intersects"):
        got.append(g if parts[i].contains(g) else shapely.intersection(g, parts[i]))
    want = {"Point": "Point", "LineString": "LineString", "Polygon": "Polygon", "MultiPolygon": "Polygon"}[g.geom_type]
    flat = [p for x in got for p in shapely.get_parts(shapely.get_parts(x)) if p.geom_type == want]
    return None if not flat else flat[0] if len(flat) == 1 else {"LineString": shapely.MultiLineString, "Polygon": shapely.MultiPolygon, "Point": shapely.MultiPoint}[want](flat)


def names(t):
    if "place" not in t and ("boundary" in t or "admin_level" in t or "border_type" in t): return {}      # a river that is a border: its name may be that of the border
    t = without_border_names({k: v for k, v in t.items() if k != "place"})
    en = t.get("name:en") or (t.get("name") if re.search("[A-Za-z]", t.get("name", "")) else None)
    return {k: v for k, v in {"en": en, "te": t.get("name:te")}.items() if v}


def feature(layer, minzoom, props, g):
    g = clip(g)
    if g is None: count["outside"] += 1; return None
    count[layer] += 1
    return json.dumps({"type": "Feature", "tippecanoe": {"layer": layer, "minzoom": minzoom}, "properties": props, "geometry": mapping(shapely.set_precision(g, 1e-5))}, ensure_ascii=False) + "\n"


border_ways = {m.ref for r in osmium.FileProcessor(sys.argv[1], osmium.osm.RELATION) if r.tags.get("boundary") for m in r.members if m.type == "w"}
print("ways that are a border:", len(border_ways))
with open(out / "india.ndjson", "w", encoding="utf-8") as f:
    for o in osmium.FileProcessor(sys.argv[1]).with_areas(osmium.filter.KeyFilter("natural", "water")).with_filter(osmium.filter.KeyFilter("highway", "railway", "waterway", "natural", "place")):
        t = {x.k: x.v for x in o.tags}; line = None
        try:
            if o.is_node():
                if t.get("place") in ("city", "town") and names(t):
                    people = int(re.sub(r"\D", "", t.get("population", "")) or 0)
                    z = 4 if people > 3_000_000 else 5 if people > 900_000 else 6 if t["place"] == "city" else 8 if people > 60_000 else 9
                    line = feature("places", z, {"k": t["place"], "r": z, **names(t)}, shapely.Point(o.lon, o.lat))
            elif o.is_area():
                if t.get("natural") == "water":
                    g = shapely.from_wkb(make.create_multipolygon(o)); size = g.area * 11_900
                    if size > 4: line = feature("water", 4 if size > 150 else 6 if size > 30 else 8, {"k": "lake", **names(t)}, g.simplify(0.0008))
            elif o.is_way() and len(o.nodes) > 1:
                if t.get("highway") in ROADS:
                    line = feature("roads", ROADS[t["highway"]], {"k": t["highway"], **({"ref": t["ref"]} if t.get("ref") else {})}, shapely.from_wkb(make.create_linestring(o)))
                elif t.get("railway") == "rail" and "service" not in t and t.get("usage") not in ("industrial", "military", "tourism"):
                    line = feature("rails", 5 if t.get("usage") == "main" else 7, {"k": "rail"}, shapely.from_wkb(make.create_linestring(o)))
                elif t.get("waterway") == "river":
                    line = feature("water", 6, {"k": "river", **({} if o.id in border_ways else names(t))}, shapely.from_wkb(make.create_linestring(o)))
        except RuntimeError: count["broken geometry"] += 1
        if line: f.write(line)
print(dict(count))
left = 0
for line in open(out / "india.ndjson", encoding="utf-8"):
    a = json.loads(line)["properties"]; left += any(BORDER_NAME.search(a.get(k, "")) for k in ("en", "te"))
print("names of borders left:", left); sys.exit(1 if left else 0)
