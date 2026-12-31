"""What the open map knows of every town of towns.json, sorted for the person who chooses: work/dossier/<slug>.md, and the streets for the ride: work/dossier/<slug>.roads.json.

    python pipelines/towns/cities/dossier.py FOLDER_WITH_TILES OUT_FOLDER [slug ...]     (needs ap.osm.pbf, buildings.pmtiles and places.pmtiles of the release `tiles`, all already cleaned)
Every point is asked of guard.py once more; what it refuses is not listed, only counted in total.
Nothing of this is published by itself; build.py checks everything again.
"""
import gzip, json, math, multiprocessing, re, sys
from collections import defaultdict
from pathlib import Path
import mapbox_vector_tile as mvt
import osmium
from pmtiles.reader import MmapSource, Reader

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipelines.common.no_label import NoLabel  # noqa: E402
from pipelines.towns.cities.guard import Guard  # noqa: E402

TILES, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
rules, guard = NoLabel(), Guard()
read = lambda p: json.loads((ROOT / "out" / p).read_text("utf-8"))  # noqa: E731
codes = json.loads(Path(__file__).with_name("towns.json").read_text())
towns = {}
for slug, tid in codes.items():
    if sys.argv[3:] and slug not in sys.argv[3:]: continue
    d = read(f"towns/{tid[2:]}.json")
    w, s, e, n = d["bbox"]
    towns[slug] = {"d": d, "box": (w - .012, s - .012, e + .012, n + .012), "poi": defaultdict(list), "quarters": [], "bridges": [], "roads": [], "streets": defaultdict(float), "levels": []}


def group(t):
    a, l, m, b, h, r = (t.get(k, "") for k in ("amenity", "leisure", "tourism", "building", "historic", "railway"))
    if r in ("station", "halt"): return "station"
    if a == "bus_station" or t.get("public_transport") == "station" and t.get("bus") == "yes": return "bus stand"
    if a == "place_of_worship": return {"hindu": "temple", "muslim": "mosque", "christian": "church"}.get(t.get("religion", ""), "worship, other")
    if a in ("hospital",): return "hospital"
    if t.get("healthcare") in ("centre", "hospital") or a == "clinic" and t.get("operator:type") in ("government", "public"): return "health centre"
    if t.get("highway") == "bus_stop": return "bus stop"
    if a in ("university", "college"): return "university, college"
    if l in ("stadium", "sports_centre") or b == "stadium": return "stadium"
    if a in ("theatre", "cinema", "arts_centre", "library", "community_centre", "conference_centre"): return "theatre, cinema, library, hall"
    if a in ("marketplace",) or t.get("shop") in ("mall", "department_store", "supermarket"): return "market, mall"
    if m in ("museum", "attraction", "viewpoint", "zoo", "theme_park", "gallery", "aquarium") or h: return "sight, history"
    if l in ("park", "garden", "nature_reserve", "water_park", "playground") or t.get("natural") in ("beach", "peak", "hill"): return "park, beach, hill"
    if a in ("townhall", "courthouse", "post_office", "fire_station") or t.get("office") == "government" or b in ("government", "public"): return "public office"
    if t.get("natural") == "water" or t.get("waterway") in ("dam", "weir", "river", "canal") or t.get("man_made") in ("pier", "lighthouse", "breakwater", "clock", "obelisk"): return "water, dam, lighthouse, clock"
    if a in ("school",): return "school"
    if a == "clock" or t.get("man_made") == "tower": return "water, dam, lighthouse, clock"
    if m == "hotel": return "hotel"
    if t.get("junction") or t.get("highway") in ("traffic_signals",): return "junction"
    if a or t.get("shop") or t.get("office") or t.get("landuse") in ("commercial", "retail", "industrial", "education"): return "other"
    return None


def where(lon, lat): return [t for t in towns.values() if t["box"][0] <= lon <= t["box"][2] and t["box"][1] <= lat <= t["box"][3]]


def metres(a, b): return math.hypot((a[0] - b[0]) * math.cos(math.radians(a[1])), a[1] - b[1]) * 111320


WIDE = {"motorway": 0, "trunk": 0, "primary": 1, "secondary": 2, "tertiary": 3, "unclassified": 4, "residential": 5, "living_street": 6}


class Map(osmium.SimpleHandler):
    def take(self, oid, t, lon, lat, size):
        g = group(t)
        name = t.get("name:en") or t.get("name")
        if not name or not rules.name_ok(name, k=t.get("amenity", "")): return
        here = where(lon, lat)
        if here and (g or "place" in t) and guard.refused(lon, lat): return
        for x in here:
            if t.get("place") in ("suburb", "neighbourhood", "quarter", "village", "hamlet", "locality"): x["quarters"].append((name, t.get("name:te", ""), t["place"], round(lon, 5), round(lat, 5), oid))
            if g:
                fame = 3 * ("wikidata" in t) + 3 * ("wikipedia" in t) + ("name:te" in t) + (size > 60) + (size > 200)
                more = " ".join(f"{k}={t[k]}" for k in ("building:levels", "height", "wikidata", "start_date", "denomination") if k in t)
                x["poi"][g].append((-fame, name, t.get("name:te", ""), round(lon, 5), round(lat, 5), oid, round(size), more))

    def node(self, n):
        if n.tags and ("name" in n.tags or "name:en" in n.tags) and n.location.valid(): self.take(f"o:n{n.id}", dict(n.tags), n.location.lon, n.location.lat, 0)

    def way(self, w):
        t = dict(w.tags)
        if not t: return
        line = [(n.location.lon, n.location.lat) for n in w.nodes if n.location.valid()]
        if not line: return
        xs, ys = [p[0] for p in line], [p[1] for p in line]
        lon, lat = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        size = metres((min(xs), min(ys)), (max(xs), max(ys)))
        hw = t.get("highway", "").replace("_link", "")
        if hw in WIDE:
            for x in towns.values():
                b = x["box"]
                if max(xs) < b[0] or min(xs) > b[2] or max(ys) < b[1] or min(ys) > b[3]: continue
                name, long = t.get("name:en") or t.get("name") or "", sum(metres(a, b) for a, b in zip(line, line[1:]))
                if name and not rules.name_ok(name): name = ""
                x["roads"].append({"n": [n.ref for n in w.nodes if n.location.valid()], "l": [[round(a, 6), round(b, 6)] for a, b in line], "w": WIDE[hw], "one": t.get("oneway") in ("yes", "1") or t.get("junction") == "roundabout", "name": name, "te": t.get("name:te", ""), "ref": t.get("ref", "")})
                if name and WIDE[hw] < 5: x["streets"][(name, hw)] += long
                if t.get("bridge", "no") != "no" and WIDE[hw] < 4 and long > 60: x["bridges"].append((round(long), name or t.get("ref", ""), t.get("bridge:name", ""), hw, t.get("layer", ""), round(lon, 5), round(lat, 5), f"o:w{w.id}"))
        elif t.get("name") or t.get("name:en"): self.take(f"o:w{w.id}", t, lon, lat, size)
        if "building" in t and ("building:levels" in t or "height" in t):
            try: f = float(t.get("building:levels", "0"))
            except ValueError: f = 0
            if f >= 6 or "height" in t:
                for x in where(lon, lat): x["levels"].append((-f, t.get("name", ""), t.get("height", ""), round(lon, 6), round(lat, 6), f"o:w{w.id}"))

    def area(self, a):
        t = dict(a.tags)
        if a.from_way() or not (t.get("name") or t.get("name:en")): return
        ends = [n for ring in a.outer_rings() for n in ring]   # all parts of an object with several, as the map files do
        if not ends: return
        xs, ys = [n.lon for n in ends], [n.lat for n in ends]
        self.take(f"o:r{a.orig_id()}", t, (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, metres((min(xs), min(ys)), (max(xs), max(ys))))


Map().apply_file(str(TILES / "ap.osm.pbf"), locations=True, filters=[osmium.filter.EmptyTagFilter()])
N = 2 ** 14
tile = lambda lon, lat: (int((lon + 180) / 360 * N), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * N))  # noqa: E731


def tall(box):
    b = Reader(MmapSource((TILES / "buildings.pmtiles").open("rb")))   # one for each process
    (x0, y1), (x1, y0) = tile(box[0], box[1]), tile(box[2], box[3])
    out = []
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            raw = b.get(14, x, y)
            if not raw: continue
            layer = mvt.decode(gzip.decompress(raw), default_options={"y_coord_down": True}).get("b")
            for f in layer["features"] if layer else []:
                p = f["properties"]
                if p.get("h", 0) < 150 or p.get("e"): continue
                g = f["geometry"]["coordinates"]
                ring = g[0] if f["geometry"]["type"] == "Polygon" else g[0][0]
                cx, cy = sum(q[0] for q in ring) / len(ring) / layer["extent"], sum(q[1] for q in ring) / len(ring) / layer["extent"]
                out.append((p["h"] / 10, p.get("n", ""), p.get("t", 0), p.get("a", 0), p.get("y", ""), round((x + cx) / N * 360 - 180, 6), round(math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + cy) / N)))), 6)))
    return sorted(set(out), key=lambda r: (-r[0], r[5], r[6]))[:45]


def others(box):
    """Named places of the published file of places (open map and Overture) that the lists above may miss."""
    r = Reader(MmapSource((TILES / "places.pmtiles").open("rb")))
    (x0, y1), (x1, y0) = tile(box[0], box[1]), tile(box[2], box[3])
    out = set()
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            raw = r.get(14, x, y)
            if not raw: continue
            layer = mvt.decode(gzip.decompress(raw), default_options={"y_coord_down": True}).get("p")
            for f in layer["features"] if layer else []:
                p, (a, b) = f["properties"], f["geometry"]["coordinates"]
                if not str(p.get("id", "")).startswith("ov:") or not 0 <= a <= layer["extent"] or not 0 <= b <= layer["extent"]: continue
                lon, lat = (x + a / layer["extent"]) / N * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + b / layer["extent"]) / N))))
                if rules.name_ok(p.get("en"), k=str(p.get("k", ""))) and not guard.refused(lon, lat): out.add((str(p.get("k", "")), p.get("en", ""), p.get("te", ""), round(lon, 5), round(lat, 5), p["id"]))
    return sorted(out)


projects, sights = read("projects/index.json"), read("travel/sights.json")["items"]
shapes = {}
for f in (ROOT.parent / "atlas/app/src/modules/towns/landmarks").rglob("*.ts"):
    for i, at in re.findall(r"id: '([a-z0-9-]+)'.*?at: \[([\d., ]+)\]", f.read_text("utf-8"), re.S): shapes[i] = [float(v) for v in at.split(",")]


def write(slug):
    x = towns[slug]
    d, box, o = x["d"], x["box"], []
    inside = lambda p: p and box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3]  # noqa: E731
    o += [f"# {d['name']['en']} / {d['name'].get('te', '')}  ({codes[slug]}), middle {d['at']}, box {[round(v, 4) for v in box]}", "", "## What we publish already (out/towns)"]
    o += [f"- {f['key']}: {f['value']} {f['unit']} ({f['as_of']}, {f['kind']}, {f['source']}) {(f.get('note') or {}).get('en', '')}" for f in d["facts"]]
    o += ["", "## Places of the open map: fame points | name | Telugu name on the map | lon, lat | id | size m | more"]
    for g in sorted(x["poi"]):
        rows = sorted(set(x["poi"][g]))
        o += ["", f"### {g} ({len(rows)})"] + [f"- {-r[0]} | {r[1]} | {r[2]} | {r[3]}, {r[4]} | {r[5]} | {r[6]} | {r[7]}" for r in rows[: 14 if g in ("other", "school", "hotel", "junction") else 32]]
    o += ["", "## More places, from Overture: kind | name | Telugu | lon, lat | id   (positions can be off by 100 m and more, names can be wrong: take one only if it is certain)"] + [f"- {r[0]} | {r[1]} | {r[2]} | {r[3]}, {r[4]} | {r[5]}" for r in others(box)[:150]]
    o += ["", "## Quarters and settlements"] + [f"- {q[0]} | {q[1]} | {q[2]} | {q[3]}, {q[4]} | {q[5]}" for q in sorted(set(x["quarters"]))[:140]]
    o += ["", "## Named main streets (metres)"] + [f"- {n} | {h} | {round(v)}" for (n, h), v in sorted(x["streets"].items(), key=lambda s: -s[1])[:40]]
    o += ["", "## Bridges and flyovers: metres | name | bridge name | class | layer | place | id"] + [f"- {' | '.join(map(str, r))}" for r in sorted(set(x["bridges"]), reverse=True)[:30]]
    o += ["", "## Highest houses in our data: measured height m (averaged by satellite: tall slim towers come out too low) | name | type | ground m2 | first year | lon, lat"] + [f"- {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} | {r[5]}, {r[6]}" for r in tall(box)]
    o += ["", "## Floors or height written by map volunteers (src:osm)"] + [f"- {-r[0]:g} floors | {r[1]} | height {r[2]} | {r[3]}, {r[4]} | {r[5]}" for r in sorted(set(x["levels"]))[:30]]
    o += ["", "## Projects in our data here"] + [f"- {p['id']} | {p['name']['en']} | {p['status']} | {p.get('position')} | {p.get('percent')} % | {p.get('as_of')} | {p.get('at')}" for p in projects if inside(p.get("at")) and p.get("position") != "district"][:40]
    o += ["", "## Sights with text in our data"] + [f"- {s['id']} | {s['name']['en']} | {s['name'].get('te', '')} | {s['at']} | {s.get('links', {}).get('wikipedia', '')}" for s in sights if inside(s["at"])]
    o += ["", "## Hand-made models standing here (id `l:<name>`)"] + [f"- l:{i} | {a}" for i, a in shapes.items() if inside(a)]
    (OUT / f"{slug}.md").write_text("\n".join(o) + "\n", "utf-8")
    (OUT / f"{slug}.roads.json").write_text(json.dumps(x["roads"], ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(slug, sum(map(len, x["poi"].values())), "places", len(x["quarters"]), "quarters", len(x["roads"]), "roads", flush=True)


with multiprocessing.get_context("fork").Pool(4) as pool:
    pool.map(write, towns, chunksize=1)
print(guard.n, "points refused")
