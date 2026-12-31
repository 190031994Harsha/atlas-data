"""Where a project stands: finds, checks and joins the readings in data/sites_*.json.

    python pipelines/projects/sites.py index EXTRACT.osm.pbf         named objects of the (already cleaned) open map -> work/sites/objects.json   (3 minutes, once)
    python pipelines/projects/sites.py find "words" [--district NAME] [--mandal NAME] [--near LON,LAT]     villages, towns and map objects with that name
    python pipelines/projects/sites.py propose p:id [p:id ...]       map objects in the district whose name is like the project's
    python pipelines/projects/sites.py check FILE                    what is wrong with a file of readings
    python pipelines/projects/sites.py join [RAW_LAND.parquet ...]   all readings -> data/sites.json, the only file that build.py reads
    python pipelines/projects/sites.py count                         kinds of position in out/projects/index.json

A reading: {id, result: site|estate|village|town|area|not_found, at, how: paper_coordinates|osm_object|open_dataset|named_place_only, osm, radius_m, place, village, mandal, url, publisher,
page_date, says, opened, note} and, additions: `kind` official|company|press (who says it), `checked_by`, `drop` (a second reader refused it).
A village counts only with its mandal, or if its name occurs once in the district; its point is always the centre in our own list. `exact`: the project's own site from a paper or a map object, radius up to
300 m, not from the press alone. The roads, railways, canals and metros take their marks from data/line_marks.json (lines.py): {"p:id": [lon, lat]} or {"p:id": {"at": [..], "pin": {...}, "pin_source": ""}}.
`join` leaves out points in or at the edge of protected areas. The areas are computed in memory from the open land-use files given on the command line and are never written; only a number is printed.
"""
import csv, functools, hashlib, json, math, re, sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = ROOT / "work/sites"
sys.path[:0] = [str(HERE), str(ROOT)]
import rules  # noqa: E402
from pipelines.common.no_label import NoLabel  # noqa: E402

LINES = {"road", "rail", "canal", "metro"}
RESULT, HOW = {"site", "estate", "village", "town", "area", "not_found"}, {"paper_coordinates", "osm_object", "open_dataset", "named_place_only"}
MAPS = re.compile(r"(?:^|\.)(?:google\.|goo\.gl|bing\.|apple\.|waze\.|here\.com)|maps\.app", re.I)
PLOT = re.compile(r"\b(?:sy|survey|r\.?s|l\.?p)\.?\s*(?:no|number)s?\b", re.I)
read = lambda p: json.loads((ROOT / p).read_text("utf-8"))  # noqa: E731
SAME = [(r"[^a-z]", ""), (r"(?:mandalam|mandal|village|municipality)$", ""), (r"aa", "a"), (r"ee|ii|y", "i"), (r"oo|uu", "u"), (r"w", "v"), (r"([bcdgjkpt])h", r"\1"), (r"sh", "s"), (r"z", "j"), (r"ck|q|c", "k"), (r"(.)\1+", r"\1"),
        (r"palem$|palam$|paliam$", "palem"), (r"(?:pali|pale|palai|pala)$", "pali"), (r"puram$|pur$", "puram"), (r"m$", "")]


def plain(name):
    """Spelling variants of a Telugu place name in Latin letters fall together."""
    n = name.lower()
    for a, b in SAME:
        n = re.sub(a, b, n)
    return n


def metres(a, b):
    return math.hypot((a[0] - b[0]) * math.cos(math.radians(a[1])), a[1] - b[1]) * 111_320


@functools.cache
def shapes():
    from shapely.geometry import shape
    return {f["properties"]["id"]: shape(f["geometry"]).buffer(0) for f in read("out/units/districts.geojson")["features"]}


@functools.cache
def districts():
    return {u["id"]: u["name"]["en"] for u in read("out/units/districts.json")["units"]}


def district_of(at):
    from shapely.geometry import Point
    return next((d for d, g in shapes().items() if g.contains(Point(at))), None)


def within(at, d, metres_out=700):
    from shapely.geometry import Point
    return shapes()[d].distance(Point(at)) <= metres_out / 109_000


@functools.cache
def mandals():
    return {u["id"]: u for u in read("out/units/mandals.json")["units"]}


@functools.cache
def places():
    """Villages, mandal seats and towns of our own lists: [{level, id, name, d, m, at}]."""
    out = []
    for m in mandals().values():
        out.append({"level": "mandal", "id": m["id"], "name": m["name"], "d": m["parent"], "m": m["id"], "at": m["centre"]})
    for f in sorted((ROOT / "out/units/villages").glob("*.json")):
        for v in json.loads(f.read_text("utf-8"))["units"]:
            if v.get("centre"):
                out.append({"level": "village", "id": v["id"], "name": v["name"], "d": f"d:{f.stem}", "m": v["parent"], "at": v["centre"], "rough": v.get("approximate")})
    for t in read("out/units/towns.json")["units"]:
        if t.get("centre"):
            out.append({"level": "town", "id": t["id"], "name": t["name"], "d": t["parent"], "m": t.get("mandal"), "at": t["centre"]})
    if (WORK / "objects.json").exists():  # settlements of the open map that our lists do not have: used only if the lists know no such name
        import numpy as np
        own = [p for p in out if p["level"] == "village"]
        xy = np.array([p["at"] for p in own])
        for o in objects():
            if o["tags"].get("place") in ("village", "hamlet", "suburb", "neighbourhood", "quarter", "town") and o["name"].isascii():
                near = own[int((((xy - o["at"]) * [.96, 1]) ** 2).sum(1).argmin())]
                out.append({"level": "osm", "id": o["osm"], "name": {"en": o["name"], **({"te": o["te"]} if o.get("te") else {})}, "d": o["d"], "m": near["m"], "at": o["at"]})
    for p in out:
        p["key"] = plain(p["name"]["en"])
    return out


def code(name):
    """District code of a name as written in papers."""
    k = plain(name or "")
    return next((c for c, n in districts().items() if plain(n) == k), None) or next((c for c, n in districts().items() if k and (k in plain(n) or plain(n) in k)), None)


def village(name, d, mandal=None, level="village"):
    """(place, reason). A name that occurs more than once in the district needs its mandal."""
    from rapidfuzz import fuzz
    k = plain(name)
    pool = [p for p in places() if (d is None or p["d"] == d) and p["level"] in (("village", "town") if level == "village" else ("town", "mandal", "village"))]
    if mandal:
        mk = plain(mandal)
        ms = {i for i, m in mandals().items() if (d is None or m["parent"] == d) and (plain(m["name"]["en"]) == mk or fuzz.ratio(plain(m["name"]["en"]), mk) >= 88)}
        if not ms:
            return None, f"mandal {mandal!r} not found in the district"
        pool = [p for p in pool if p["m"] in ms]
    hit = [p for p in pool if p["key"] == k] or [p for p in places() if p["level"] == "osm" and p["key"] == k and p["d"] == d and (not mandal or p["m"] in ms)] or ([p for p in pool if fuzz.ratio(p["key"], k) >= 88] if mandal else [])
    if not hit:
        return None, f"village {name!r} not in our lists" + (f" for mandal {mandal!r}" if mandal else "")
    if level == "town":
        hit = [p for p in hit if p["level"] == "town"] or [p for p in hit if p["level"] == "mandal"] or hit
    if len({p["m"] for p in hit}) > 1 or not mandal and d is None and len(hit) > 1:
        return None, f"{name!r} occurs {len(hit)} times: name the mandal ({', '.join(sorted({mandals()[p['m']]['name']['en'] for p in hit if p['m']}))})"
    if max(metres(hit[0]["at"], p["at"]) for p in hit) > 5000:
        return None, f"{name!r} occurs more than once in this mandal"
    return hit[0], ""


# --- the open map -----------------------------------------------------------------------------------------------------------------
TAGS = ("place", "landuse", "industrial", "power", "plant:source", "man_made", "natural", "water", "waterway", "aeroway", "harbour", "amenity", "tourism", "leisure", "office", "building", "railway", "construction", "historic", "operator", "start_date")


def index(pbf):
    import osmium, shapely
    from shapely import wkb
    ok, make, out = NoLabel(), osmium.geom.WKBFactory(), []

    def take(oid, t, g):
        name = t.get("name:en") or t.get("name") or (t.get("operator") if t.get("power") == "plant" else None)
        if not name or t.get("highway") or t.get("boundary") == "administrative" or "shop" in t or t.get("route") or not ok.clean(t):
            return
        c = g.representative_point(); w, s, e, n = g.bounds
        out.append({"osm": oid, "name": name, **({"local": t["name"]} if t.get("name", name) != name else {}), **({"te": t["name:te"]} if "name:te" in t else {}), "at": [round(c.x, 5), round(c.y, 5)],
                    "r": round(metres((w, s), (e, n)) / 2), "tags": {k: t[k] for k in TAGS if k in t}})
    for o in osmium.FileProcessor(str(pbf)).with_areas().with_filter(osmium.filter.EmptyTagFilter()):
        t = {x.k: x.v for x in o.tags}
        if not ("name" in t or "name:en" in t or t.get("power") == "plant"):
            continue
        try:
            if o.is_node():
                take(f"node/{o.id}", t, shapely.Point(o.location.lon, o.location.lat))
            elif o.is_area():
                take(f"{'way' if o.from_way() else 'relation'}/{o.orig_id()}", t, wkb.loads(make.create_multipolygon(o), hex=True))
            elif o.is_way() and not o.is_closed():
                take(f"way/{o.id}", t, wkb.loads(make.create_linestring(o), hex=True))
        except (RuntimeError, osmium.InvalidLocationError):
            continue
    tree = shapely.STRtree(list(shapes().values())); codes = list(shapes())
    hit = tree.query(shapely.points([o["at"] for o in out]), predicate="within")
    for i, j in zip(*hit):
        out[i]["d"] = codes[j]
    out = [o for o in out if "d" in o]
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "objects.json").write_text(json.dumps(out, ensure_ascii=False), "utf-8")
    print(len(out), "named objects")


@functools.cache
def objects():
    return json.loads((WORK / "objects.json").read_text("utf-8"))


@functools.cache
def by_osm():
    return {o["osm"]: o for o in objects()}


def show(o, more=""):
    d = districts().get(o.get("d"), "")
    if "osm" in o:
        return f"{o['osm']:<20} {o['name'][:60]} | {o['at']} r={o['r']}m | {d} | {o['tags']} {more}"
    return f"{o['level']:<8} {o['id']:<10} {o['name']['en']} | {o['at']} | mandal {mandals().get(o['m'], {}).get('name', {}).get('en')} | {d}{' (point rough)' if o.get('rough') else ''} {more}"


def find(words, district=None, mandal=None, near=None):
    from rapidfuzz import fuzz
    d, k, low = code(district) if district else None, plain(words), words.lower()
    rows = [(100 if p["key"] == k else fuzz.ratio(p["key"], k), p) for p in places() if (not d or p["d"] == d) and (not mandal or plain(mandal) in plain(mandals().get(p["m"], {}).get("name", {}).get("en", "")))]
    for s, p in sorted((r for r in rows if r[0] >= 80), key=lambda r: -r[0])[:15]:
        print(show(p))
    rows = [(fuzz.token_set_ratio(low, o["name"].lower()), o) for o in objects() if (not d or o["d"] == d) and o["tags"].get("place") not in ("village", "hamlet")]
    if near:
        at = [float(x) for x in near.split(",")]
        rows = [(s, o) for s, o in rows if metres(at, o["at"]) < 8000]
    for s, o in sorted((r for r in rows if r[0] >= 75), key=lambda r: (-r[0], len(r[1]["name"])))[:20]:
        print(show(o, f"{s:.0f}"))


COMMON = set("project projects plant power energy solar wind limited india indian new phase andhra pradesh private pvt ltd park green industries industrial district unit renewable the and of in for group company works site centre center city resorts resort hotel hotels infra".split())


def propose(ids):
    from rapidfuzz import fuzz
    rows = {r["id"]: r for r in read("out/projects/index.json")}
    for i in ids:
        r = rows[i]; words = [w for w in re.findall(r"[a-z]{3,}", " ".join([r["name"]["en"], *r.get("also", [])]).lower()) if w not in COMMON]
        print("##", i, "|", r["name"]["en"], "|", districts().get(r["district"]), "|", r["kind"], r.get("crore"))
        got = []
        for o in objects():
            if r["district"] and o["d"] != r["district"] or not words or o["tags"].get("place") in ("village", "hamlet"):
                continue
            own = re.findall(r"[a-z]{3,}", o["name"].lower() + " " + o["tags"].get("operator", "").lower())
            s = sum(any(w == x or len(w) > 5 and fuzz.ratio(w, x) > 87 for x in own) for w in set(words))
            if s:
                got.append((s / len(set(words)), o))
        for s, o in sorted(got, key=lambda g: -g[0])[:6]:
            print("  ", show(o, f"{s:.2f}"))


# --- checks -----------------------------------------------------------------------------------------------------------------------
ok_name = functools.cache(NoLabel)


def look(r, project):
    """(faults, accepted row or None). The accepted row holds only what is published."""
    f, d = [], project and project.get("district")
    say = f.append
    if not project:
        return ["unknown id"], None
    if project["kind"] in LINES:
        return ["belongs to lines"], None
    if r.get("result") not in RESULT:
        return ["result"], None
    if r["result"] == "not_found" or r.get("drop"):
        return ["at must be null"] if r.get("at") and not r.get("drop") else [], None
    if r.get("how") not in HOW and r["result"] != "area":
        say("how")
    url = r.get("url") or ""
    if not url.startswith("http") and not r.get("osm"):
        say("url or osm missing")
    if MAPS.search(urlsplit(url).netloc) or MAPS.search(url[:60]):
        say("map service not allowed")
    text = " | ".join(str(r.get(k) or "") for k in ("place", "village", "mandal", "says", "note"))
    if not all(rules.ok(str(r.get(k) or "")) and ok_name().name_ok(str(r.get(k) or ""), place="village") for k in ("place", "village", "mandal", "says", "note")):
        return ["withheld"], None
    if PLOT.search(text) or re.search(r"(?<!\d)[6-9]\d{9}(?!\d)", text):
        say("a survey number or a telephone number")
    if r["result"] == "area":
        return f, None if f else {"result": "area", "url": url, "publisher": r.get("publisher"), "page_date": r.get("page_date")}
    at, pin, found = r.get("at"), None, None
    if r.get("village"):
        found, why = village(r["village"], d, r.get("mandal"), "town" if r["result"] == "town" else "village")
        if not found:
            say(why)
    elif r["result"] in ("village", "town"):
        say("village missing")
    if r["result"] in ("village", "town") or r.get("how") == "named_place_only":
        if not found:
            return f + ([] if f else ["no named place"]), None
        at, pin = found["at"], found["name"]
    if r.get("osm"):
        o = by_osm().get(r["osm"])
        if not o:
            say("this map object is not in the cleaned map")
        elif not at or r["result"] in ("site", "estate") and r.get("how") == "osm_object":
            at = o["at"]
            pin = {"en": o["name"], **({"te": o["te"]} if o.get("te") else {})} if o["name"].isascii() else {"en": r.get("place") or o["name"]}
    if not at:
        return f + ["at missing"], None
    if not (isinstance(at, list) and len(at) == 2 and 76.7 < at[0] < 84.9 and 12.5 < at[1] < 19.2):
        return f + ["at is not [lon, lat] in the state"], None
    if d and not within(at, d):
        say(f"outside {districts()[d]} (lies in {districts().get(district_of(at))})")
    if not d and not district_of(at):
        say("outside the state")
    if found and metres(at, found["at"]) > 5000 and not (r.get("how") == "osm_object" and (by_osm().get(r.get("osm")) or {}).get("r", 0) > metres(at, found["at"])):
        say(f"{metres(at, found['at']) / 1000:.1f} km from the village it names")
    radius = r.get("radius_m")
    press = r.get("kind") == "press"
    exact = r["result"] == "site" and r["how"] in ("paper_coordinates", "osm_object") and radius is not None and radius <= 300 and not press
    if f:
        return f, None
    en = (r.get("place") if r["how"] != "named_place_only" and r["result"] not in ("village", "town") else None) or (pin or {}).get("en") or r.get("village")
    out = {"result": r["result"], "how": r["how"], "at": [round(at[0], 5), round(at[1], 5)], "position": "exact" if exact else "approximate", "pin": pin if pin and pin["en"] == en else {"en": en},
           "district": d or district_of(at), "url": url or f"https://www.openstreetmap.org/{r['osm']}", "publisher": r.get("publisher") or ("OpenStreetMap" if not url else None), "page_date": r.get("page_date")}
    if radius:
        out["radius_m"] = radius
    if press:
        out["reported"] = True
    if r.get("osm"):
        out["osm"] = r["osm"]
    if found and r["how"] != "named_place_only" and r["result"] in ("site", "estate"):
        out["village"] = found["name"]
    return [], out


def readings():
    """All rows of all files, file by file."""
    for p in sorted((HERE / "data").glob("sites_*.json")):
        body = json.loads(p.read_text("utf-8"))
        for r in body["rows"] if isinstance(body, dict) else body:
            yield p.name, r


def projects():
    return {r["id"]: r for r in read("out/projects/index.json")}


def check(path):
    known, n, seen = projects(), Counter(), set()
    body = json.loads(Path(path).read_text("utf-8"))
    for r in body["rows"] if isinstance(body, dict) else body:
        faults, got = look(r, known.get(r.get("id")))
        if r.get("id") in seen:
            faults.append("twice in the file")
        seen.add(r.get("id")); n[r.get("result")] += 1
        if got:
            n["-> " + (got.get("position") or "area")] += 1
        if faults:
            n["faulty"] += 1
            print(r.get("id"), "|", "; ".join(faults))
    print(dict(n))
    return n["faulty"]


# --- protected areas: in memory only ------------------------------------------------------------------------------------------------
def protected(files):
    import pyarrow.parquet as pq, shapely
    from pipelines.common.osm_filter import Areas, BUFFER_M, DEFAULT_BUFFER_M
    no, out = NoLabel(), []
    for path in files:
        t = pq.read_table(path).to_pydict()
        for i, g in enumerate(t["geometry"]):
            tags = dict((t.get("source_tags") or [None] * (i + 1))[i] or [])
            names = (t["names"][i] or {})
            if names.get("primary"):
                tags.setdefault("name", names["primary"])
            for k, v in (names.get("common") or []):
                tags.setdefault("name:" + k, v)
            if t["subtype"][i] == "military" or t["class"][i] in ("military", "airfield", "naval_base", "range", "barracks", "base"):
                tags.setdefault("landuse", "military")
            if not tags:
                continue
            v = no.verdict(tags)
            if v.drop:
                shape = shapely.make_valid(shapely.from_wkb(g))
                wide = max([BUFFER_M.get(x, DEFAULT_BUFFER_M) for x in v.groups] or [DEFAULT_BUFFER_M])
                out.append(shape.buffer((wide + 100) / 109_000))  # 100 m more: "at the edge"
    return Areas(out)


def date_of(r):
    return str(r.get("page_date") or "")


RANK = {"site": 0, "estate": 1, "village": 2, "town": 3, "area": 4}


def join(files):
    if not files:
        sys.exit("join needs the open land-use files (pipelines/projects/README_sites.md)")
    known, take, n = projects(), defaultdict(list), Counter()
    for name, r in readings():
        faults, got = look(r, known.get(r.get("id")))
        n["readings"] += 1; n["without a point"] += not got and not faults
        n["left out by the checks"] += bool(faults)
        if got:
            take[r["id"]].append((date_of(r), got))
    areas = protected(files)
    n["areas"] = 1 if len(areas) else 0
    out = {}
    for i, rows in sorted(take.items()):
        fine = []
        for day, g in rows:
            if g.get("at") and (len(areas) and areas.points_inside([g["at"][0]], [g["at"][1]])[0]):
                n["refused"] += 1
                continue
            fine.append((day, g))
        if not fine:
            continue
        points = [x for x in fine if x[1].get("at")] or fine
        # nearer to the project first, unless a newer paper names another place
        best = min(points, key=lambda x: (RANK[x[1]["result"]], x[1].get("position") != "exact", x[1].get("reported", False), [-int(c) for c in re.findall(r"\d+", x[0])] or [0]))
        far = [x for x in points if x[1].get("at") and metres(x[1]["at"], best[1]["at"]) > 5000]
        newer = [x for x in far if x[0] > best[0]]
        if newer:
            other, best = best, max(newer, key=lambda x: x[0])
        else:
            other = max(far, key=lambda x: x[0]) if far else None
        g = dict(best[1])
        if other:
            g["other"] = {"pin": other[1]["pin"], "url": other[1]["url"], "publisher": other[1]["publisher"], "page_date": other[0]}
        out[i] = g
    if not n.pop("areas"):
        sys.exit("no protected areas were read: nothing written")
    (HERE / "data/sites.json").write_text("{\n" + ",\n".join(json.dumps(k) + ": " + json.dumps(v, ensure_ascii=False) for k, v in out.items()) + "\n}\n", "utf-8")
    print(dict(n), "| written:", len(out), dict(Counter(v.get("position", "area") + " " + v["result"] for v in out.values())))


# --- for build.py -----------------------------------------------------------------------------------------------------------------
def source_id(url):
    host = re.sub(r"^www\.", "", urlsplit(url).netloc)
    return f"src:o-{re.sub('[^a-z0-9]+', '-', host.lower()).strip('-')}-{hashlib.md5(url.encode()).hexdigest()[:6]}"


def apply(items, *_):
    """Puts the joined places into the entries. An exact position that stands already stays, unless the new one is exact too."""
    path, marks = HERE / "data/sites.json", HERE / "data/line_marks.json"
    sites = json.loads(path.read_text("utf-8")) if path.exists() else {}
    lines = json.loads(marks.read_text("utf-8")) if marks.exists() else {}
    with (ROOT / "sources.csv").open(encoding="utf-8", newline="") as f:
        have = {r["url"]: r["id"] for r in csv.DictReader(f)}
    ids, new = set(have.values()), {}

    def of(url, who, day):
        if "openstreetmap.org" in url:
            return "src:osm"
        if url not in have:
            have[url] = i = source_id(url)
            if i not in ids:
                who = who or urlsplit(url).netloc
                new[i] = [i, ", ".join(x for x in (who, day) if x), who, url, "link only", "Page opened on 31 December 2026; own words, single figures with a link", "2026-12-31", "figures"]
        return have[url]
    for e in items:
        if e["kind"] in LINES:
            m = lines.get(e["id"])
            if m:
                m = m if isinstance(m, dict) else {"at": m}
                e.update(at=m["at"], position="approximate", site={"result": "line"})
                e.pop("pin", None); e.pop("pin_source", None)
                if m.get("pin"):
                    e["pin"], e["pin_source"] = m["pin"], m.get("pin_source", "src:osm")
            continue
        s = sites.get(e["id"])
        if not s or e.get("position") == "exact" and s.get("position") != "exact":
            continue
        src = of(s["url"], s.get("publisher"), s.get("page_date"))
        e["site"] = {"result": s["result"], "source": src, **{k: s[k] for k in ("how", "radius_m", "reported", "village") if s.get(k)}}
        if s["result"] == "area":
            e.update(at=None, position="district")
            e.pop("pin", None); e.pop("pin_source", None)
            continue
        e.update(at=s["at"], position=s["position"], pin=s["pin"], pin_source="src:osm" if s["how"] != "paper_coordinates" else src)
        if not e.get("district") and e["sec"] != "list" and not e.get("districts"):
            e["district"] = s["district"]
        if s.get("other"):
            o = s["other"]
            e["site"]["other"] = {"pin": o["pin"], "source": of(o["url"], o.get("publisher"), o.get("page_date"))}
    if new:
        with (ROOT / "sources.csv").open("a", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(new[k] for k in sorted(new))


def count():
    rows = read("out/projects/index.json")
    print(len(rows), dict(Counter(("line " if r["kind"] in LINES else "") + (r["position"] if r["at"] or r["position"] != "district" else "district") for r in rows)))


if __name__ == "__main__":
    what, args = (sys.argv[1:2] or ["count"])[0], sys.argv[2:]
    opts = {args[i][2:]: args[i + 1] for i in range(len(args) - 1) if args[i].startswith("--")}
    rest = [a for i, a in enumerate(args) if not a.startswith("--") and not (i and args[i - 1].startswith("--"))]
    if what == "find":
        find(" ".join(rest), **opts)
    elif what == "check":
        sys.exit(1 if check(rest[0]) else 0)
    elif what in ("index", "propose", "join", "count"):
        {"index": lambda: index(rest[0]), "propose": lambda: propose(rest), "join": lambda: join(rest), "count": count}[what]()
    else:
        sys.exit(__doc__)
