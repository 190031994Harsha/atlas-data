"""Where a project stands: finds, checks and joins the readings in data/sites_*.json.

    python pipelines/projects/sites.py index EXTRACT.osm.pbf         named objects of the (already cleaned) open map -> work/sites/objects.json   (3 minutes, once)
    python pipelines/projects/sites.py ask EXTRACT.osm.pbf           looks up objects without a name that a reading refers to (1 minute)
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
MOVED = {"d:517": ["d:790"], "d:745": ["d:791"], "d:753": ["d:504", "d:752"], "d:503": ["d:753"], "d:752": ["d:515"], "d:515": ["d:517"], "d:750": ["d:517"], "d:747": ["d:505"], "d:519": ["d:743"], "d:521": ["d:743"]}  # papers of 2025 name the old district (borders of April 2022 and of 31 December 2025)
ESTATES = [(re.compile(w, re.I), o) for w, o in (  # estates that papers name without a village -> object of the open map
    (r"\bsri ?city\b", "node/2077919813"), (r"naidupeta (?:mpsez|sez|industrial park|phase)", "way/1575667409"), (r"kakinada sez|\bksez\b", "way/1305155081"), (r"pharma city", "way/398535446"), (r"brandix", "way/1514769059"),
    (r"kopparth[iy]", "way/591311245"), (r"it sez", "node/13586469143"), (r"millennium tower|it hill no\. ?3", "node/14182496086"), (r"iffco", "node/5484247307"), (r"attivaram", "way/1575667410"))]
TIDY = {"Google-Adani Data Center U/C": "Google and Adani data centre, building site", "KIA": "Kia factory", "Nizampatam Harbour": "Nizampatnam harbour", "Greenko PSP": "Greenko pumped storage plant"}  # names of the map in full words
SEATS = re.compile(r"orvakal|bobbili", re.I)  # estates beside the seat of the mandal of the same name, not on the open map: the mark stands at the seat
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
    seat = read("out/reach/index.json")["seats"]
    for m in mandals().values():
        if seat.get(m["id"]):  # the place itself, not the middle of the mandal
            out.append({"level": "mandal", "id": m["id"], "name": m["name"], "d": m["parent"], "m": m["id"], "at": seat[m["id"]][:2]})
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


@functools.cache
def cities():
    return {t["id"] for t in read("out/units/towns.json")["units"] if t["type"]["en"] == "Municipal corporation"}


def code(name):
    """District code of a name as written in papers."""
    k = plain(name or "")
    return next((c for c, n in districts().items() if plain(n) == k), None) or next((c for c, n in districts().items() if k and (k in plain(n) or plain(n) in k)), None)


def village(name, d, mandal=None, level="village"):
    """(place, reason). A name that occurs more than once in the district needs its mandal; a mandal that does not fit is forgiven only if the name occurs once in the whole district."""
    from rapidfuzz import fuzz
    k = plain(name)
    here = [p for p in places() if d is None or p["d"] == d]
    own = [p for p in here if p["level"] in ("village", "town")]
    seats, osm = [p for p in here if p["level"] == "mandal"], [p for p in here if p["level"] == "osm"]
    ms = None
    if mandal:
        mandal = {"gsigadam": "Ganguvarisigadam"}.get(re.sub("[^a-z]", "", mandal.lower()), mandal)
        mk = plain(mandal)
        ms = {i for i, m in mandals().items() if (d is None or m["parent"] == d) and (plain(m["name"]["en"]) == mk or len(mk) > 4 and plain(m["name"]["en"]).startswith(mk) or fuzz.ratio(plain(m["name"]["en"]), mk) >= 88)}
    if level == "town":
        hit = next((h for pool in ([p for p in own if p["level"] == "town"], seats, own, osm) if (h := [p for p in pool if p["key"] == k and (not ms or p["m"] in ms)])), [])
    elif ms:
        inside = lambda pool: [p for p in pool if p["m"] in ms]  # noqa: E731
        hit = next((h for pool in (own, osm, seats) if (h := [p for p in inside(pool) if p["key"] == k])), [])
        beside = [p for p in osm if p["key"] == k and p["m"] not in ms and any(metres(p["at"], q["at"]) < 15_000 for q in inside(seats))]  # the map knows a mandal only by the nearest village
        hit = hit or (beside if len(beside) == 1 else []) or next((h for pool in (own, osm) if (h := [p for p in inside(pool) if fuzz.ratio(p["key"], k) >= 85])), [])
    else:
        hit = []
    if not hit:
        hit = [p for p in own if p["key"] == k]
        hit += [p for p in osm if p["key"] == k and all(metres(p["at"], q["at"]) > 3000 for q in hit)]
        hit = hit or [p for p in seats if p["key"] == k]
        if mandal:  # spelt differently or with another border, but then the seat of the mandal is near
            named = [p for p in places() if p["level"] == "mandal" and (p["key"] == plain(mandal) or len(plain(mandal)) > 4 and p["key"].startswith(plain(mandal)))]
            hit = [p for p in hit if any(metres(p["at"], q["at"]) < 15_000 for q in named)]
        if len(hit) > 1:
            return None, f"{name!r} occurs {len(hit)} times" + (f", none in mandal {mandal!r}" if mandal else ": name the mandal")
    if not hit:
        return None, f"village {name!r} not in our lists" + (f" (mandal {mandal!r})" if mandal else "")
    if max(metres(hit[0]["at"], p["at"]) for p in hit) > 5000:
        return None, f"{name!r} occurs more than once in this mandal"
    if hit[0].get("rough"):  # a point that our list only estimates: the settlement of the open map instead, else no mark if several villages share it
        near = [p for p in places() if p["level"] == "osm" and metres(p["at"], hit[0]["at"]) < 12_000 and (p["key"] == hit[0]["key"] or fuzz.ratio(p["key"], hit[0]["key"]) >= 90 or re.sub("^pata|^kota|^chintala", "", p["key"]) == hit[0]["key"])]
        if near:
            best = max(near, key=lambda p: (fuzz.ratio(p["key"], hit[0]["key"]), -metres(p["at"], hit[0]["at"])))
            return {**hit[0], "at": best["at"], "rough": False}, ""
        if sum(p["level"] == "village" and p["at"] == hit[0]["at"] for p in places()) > 1:
            return None, f"the point of {name!r} in our lists is only an estimate"
    return hit[0], ""


def osm_id(text):
    """'o:w12', 'w12', 'way/12' -> 'way/12'."""
    m = re.match(r"(?:o:)?(n|w|r)(?:ode|ay|elation)?/?(\d+)$", text or "")
    return f"{dict(n='node', w='way', r='relation')[m[1]]}/{m[2]}" if m else text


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
    asked = WORK / "asked.json"
    return {o["osm"]: o for o in objects()} | (json.loads(asked.read_text("utf-8")) if asked.exists() else {})


def ask(pbf):
    """Objects named in the readings that have no name in the map (or are roads): looked up by their id in the cleaned map -> work/sites/asked.json."""
    import osmium, shapely
    from shapely import wkb
    known, want, out, make, clean = by_osm(), set(), {}, osmium.geom.WKBFactory(), NoLabel()
    for path in [*(HERE / "data").glob("sites_*.json"), *(WORK / "out").glob("*.json")]:
        body = json.loads(path.read_text("utf-8"))
        want |= {osm_id(r["osm"]) for r in (body["rows"] if isinstance(body, dict) else body) if r.get("osm") and osm_id(r["osm"]) not in known}
    ids = {k: {int(w.split("/")[1]) for w in want if w.startswith(k)} for k in ("node", "way", "relation")}
    for o in osmium.FileProcessor(str(pbf)).with_areas().with_filter(osmium.filter.EmptyTagFilter()):
        kind = "node" if o.is_node() else ("way" if o.from_way() else "relation") if o.is_area() else "way" if o.is_way() else "relation"
        i = o.orig_id() if o.is_area() else o.id
        if i not in ids[kind] or kind == "relation" and not o.is_area():
            continue
        t = {x.k: x.v for x in o.tags}
        try:
            g = shapely.Point(o.location.lon, o.location.lat) if o.is_node() else wkb.loads(make.create_multipolygon(o) if o.is_area() else make.create_linestring(o), hex=True)
        except (RuntimeError, osmium.InvalidLocationError):
            continue
        if clean.clean(t):
            c = g.representative_point(); w, s, e, n = g.bounds; at = [round(c.x, 5), round(c.y, 5)]
            out[f"{kind}/{i}"] = {"osm": f"{kind}/{i}", "name": t.get("name:en") or t.get("name") or "", **({"te": t["name:te"]} if "name:te" in t else {}), "at": at, "r": round(metres((w, s), (e, n)) / 2), "d": district_of(at), "tags": {k: t[k] for k in TAGS if k in t}}
    old = json.loads((WORK / "asked.json").read_text("utf-8")) if (WORK / "asked.json").exists() else {}
    (WORK / "asked.json").write_text(json.dumps(old | out, ensure_ascii=False), "utf-8")
    print("asked", len(want), "found", len(out))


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


def names_of(text):
    """'Tutipala (Tootipala), Rayapudi and X' -> the single names in this order."""
    t = re.sub(r"\b(?:probable|largest part|see note|also|wind part|rural|first two villages|last two villages)\b[^)]*", " ", text or "", flags=re.I) if "(" in (text or "") else (text or "")
    return [x.strip(" .") for x in re.split(r"[(),/;]| and | or | also ", t) if len(x.strip(" .")) > 2]


def first_village(r, d):
    why = ""
    town = r["result"] == "town"
    d_all = [d, *MOVED.get(d, [])]
    single = names_of(r.get("village")) if r.get("mandal") else []
    for v in names_of(r.get("village") or (r.get("place") if r["result"] in ("village", "town") else "")) + [re.sub(r"^[A-Z]\.? ?(?=[A-Z])", "", v) for v in single if re.match(r"[A-Z]\.? ?[A-Z]", v)]:  # "S. Uppalapadu"
        for m in names_of(r.get("mandal")) or [None]:
            for x in d_all if m else d_all[:1]:  # in a neighbour only with the mandal
                p, reason = village(v, x, m, "town" if town else "village")
                if p and (x == d or p["m"] and mandals()[p["m"]]["parent"] == x and plain(m)[:5] == plain(mandals()[p["m"]]["name"]["en"])[:5]):
                    return p, ""
                why = why or reason
    return None, why or "village missing"


OFFICIAL = re.compile(r"\.(?:gov|nic)\.in$|(?:^|\.)(?:pib|sansad|eparlib)\.", re.I)


def look(r, project):
    """(faults, accepted row or None). The accepted row holds only what is published."""
    f, d = [], project and project.get("district")
    r = {**r, "osm": osm_id(r.get("osm"))} if r.get("osm") else r
    say = f.append
    if not project:
        return ["unknown id"], None
    if project["kind"] in LINES:
        return ["belongs to lines"], None
    if r.get("result") not in RESULT:
        return ["result"], None
    if r["result"] == "not_found" or r.get("drop"):
        return ["at must be null"] if r.get("at") and not r.get("drop") else [], None
    how, url = r.get("how"), r.get("url") or ""
    if r["result"] != "area" and how not in HOW:
        say("how")
    if r["result"] != "area" and not url.startswith("http") and not r.get("osm"):
        say("url or osm missing")
    if MAPS.search(urlsplit(url).netloc):
        say("map service not allowed")
    words = [str(r.get(k) or "") for k in ("place", "village", "mandal", "says", "note")]
    if not all(rules.ok(w) and ok_name().name_ok(w, place="village") for w in words):
        return ["withheld"], None
    if PLOT.search(" | ".join(words)) or re.search(r"(?<!\d)[6-9]\d{9}(?!\d)", " | ".join(words)):
        say("a survey number or a telephone number")
    host = urlsplit(url).netloc
    kind = r.get("kind") or ("official" if OFFICIAL.search(host) else "press" if url and "openstreetmap" not in host else "map")
    if r["result"] == "area":
        return f, None if f else {"result": "area", "url": url, "publisher": r.get("publisher"), "page_date": r.get("page_date")}
    if r["result"] == "estate" and not r.get("osm"):
        hit = next((o for w, o in ESTATES if w.search(r.get("place") or "") and o in by_osm()), None)
        if hit and (not r.get("at") or r.get("how") == "named_place_only"):
            r = {**r, "osm": hit, "how": "osm_object"}
        elif not hit and not r.get("village") and SEATS.search(r.get("place") or ""):
            r = {**r, "result": "town", "village": SEATS.search(r["place"])[0], "how": "named_place_only"}
    named = r["result"] in ("village", "town")
    if named and re.search(r"\bprobabl|\bperhaps|\blikely\b", f"{r.get('village')} {r.get('mandal')}", re.I):
        return f + ["a guess is no reading"], None
    if named and not d and not r.get("mandal") and not r.get("osm"):
        return f + ["no district known: name the mandal"], None
    found, why = first_village(r, d) if r.get("village") or named else (None, "")
    o = by_osm().get(r["osm"]) if r.get("osm") else None
    if r.get("osm") and not o and how == "osm_object" and not found:
        say("this map object is not in the cleaned map")
    settlement = o and (o["tags"].get("place") or named and o["tags"].get("railway") == "station")  # the station that bears the name of the village
    at, pin, radius = r.get("at"), None, r.get("radius_m")
    if named or how == "named_place_only" or how == "osm_object" and not o:
        how = "named_place_only"
        if r["result"] == "town" and found and (found["id"] in cities() or found["level"] == "mandal" and any(p["id"] in cities() and metres(p["at"], found["at"]) < 6000 for p in places())):
            return f, None  # a large city tells a visitor no more than the district
        if found and not (settlement and metres(o["at"], found["at"]) < 12_000):
            at, pin = found["at"], found["name"]
        elif settlement:
            at, pin = o["at"], found["name"] if found else {"en": o["name"], **({"te": o["te"]} if o.get("te") else {})}
            found = None
        else:
            return f + [why or "no named place"], None
    elif o and how == "osm_object":
        at, radius = o["at"], max(o["r"], radius or 0)
        pin = {"en": o["name"], **({"te": o["te"]} if o.get("te") else {})} if o["name"] and o["name"].isascii() else None
    elif not found and r.get("village") and r["result"] != "site" and kind == "press":
        say(why)
    if not (isinstance(at, list) and len(at) == 2 and 76.7 < at[0] < 84.9 and 12.5 < at[1] < 19.2):
        return f + ["at is missing or not [lon, lat] in the state"], None
    now = d
    if d and not within(at, d, 3000 if project["kind"] == "port" else 700):
        now = next((x for x in MOVED.get(d, []) if within(at, x, 0)), None)
        if not now:
            say(f"outside {districts()[d]} (lies in {districts().get(district_of(at))})")
    if not d and not district_of(at):
        say("outside the state")
    if found and metres(at, found["at"]) > 5000 + (o["r"] if o else 0):
        say(f"{metres(at, found['at']) / 1000:.1f} km from the village it names")
    if f:
        return f, None
    own = lambda t: {w for w in re.findall(r"[a-z]{4,}", t.lower()) if w not in COMMON}  # noqa: E731
    like = lambda: bool(own(o["name"] if o else "") & own(project["name"]["en"] + " " + " ".join(project.get("also") or [])))  # noqa: E731  a neighbour or a host is not the project
    exact = r["result"] == "site" and r.get("exact") is not False and r.get("use") in (None, "exact") and (how != "osm_object" or like()) and radius is not None and radius <= 300 and (how == "osm_object" and not settlement or how == "paper_coordinates" and kind != "press")
    level = "village" if how == "named_place_only" and r["result"] in ("site", "estate") else r["result"]
    given = r.get("place") if how != "named_place_only" and r["result"] in ("site", "estate") else None
    given = given if given and len(given) <= 60 else None
    en = (pin or {}).get("en") if how == "osm_object" and pin else given or (pin or {}).get("en") or (found or {}).get("name", {}).get("en")
    if not en:
        return ["place missing"], None
    out = {"result": level, "how": how, "at": [round(at[0], 5), round(at[1], 5)], "position": "exact" if exact else "approximate", "pin": pin if pin and pin["en"] == en else {"en": en},
           "district": now or district_of(at), "url": url or f"https://www.openstreetmap.org/{r['osm']}", "publisher": r.get("publisher") or ("OpenStreetMap" if not url else None), "page_date": r.get("page_date")}
    if radius and level in ("site", "estate"):
        out["radius_m"] = round(radius)
    if kind == "press" and not (how == "osm_object" and level == "site"):  # there the open map itself shows the thing
        out["reported"] = True
    if r.get("osm") and how == "osm_object":
        out["osm"] = r["osm"]
    if found and how != "named_place_only":
        out["village"] = found["name"]
    return [], out


OURS = "sites_2026-12-31_readings.json"


def readings():
    """All rows; what a second reader put right (data/second_sites.json) stands in place of every first reading of that project."""
    path = HERE / "data/second_sites.json"
    second = {r["id"]: r for r in json.loads(path.read_text("utf-8"))["rows"]} if path.exists() else {}
    for name, r in first_readings():
        if r.get("id") not in second:
            yield name, r
    for r in second.values():
        yield "second", r


def first_readings():
    """All rows of all files, file by file. Drafts of helpers in work/sites/out are taken in place of the joined file of our own."""
    drafts = sorted((WORK / "out").glob("*.json"))
    for p in [p for p in sorted((HERE / "data").glob("sites_*.json")) if not (drafts and p.name == OURS)] + drafts:
        body = json.loads(p.read_text("utf-8"))
        for r in body["rows"] if isinstance(body, dict) else body:
            yield p.name, r


def projects():
    """The rows of the last build, with the district that their own papers name (a mark may have given or changed it)."""
    path = HERE / "data/site_districts.json"
    named = json.loads(path.read_text("utf-8")) if path.exists() else {}
    return {r["id"]: {**r, "district": named.get(r["id"], r["district"])} for r in read("out/projects/index.json")}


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
def _part(job):
    """The areas in one part of a file."""
    import pyarrow.parquet as pq, shapely
    from pipelines.common.osm_filter import BUFFER_M, DEFAULT_BUFFER_M
    path, k, n = job
    no, out, table = NoLabel(), [], pq.read_table(path)
    size = table.num_rows // n + 1
    t = table.slice(k * size, size).to_pydict()
    for i, g in enumerate(t["geometry"]):
        tags = dict((t.get("source_tags") or [None] * (i + 1))[i] or [])
        names = (t["names"][i] or {})
        if names.get("primary"):
            tags.setdefault("name", names["primary"])
        for key, v in (names.get("common") or []):
            tags.setdefault("name:" + key, v)
        if t["subtype"][i] == "military" or t["class"][i] in ("military", "airfield", "naval_base", "range", "barracks", "base"):
            tags.setdefault("landuse", "military")
        if not tags:
            continue
        v = no.verdict(tags)
        if v.drop:
            wide = max([BUFFER_M.get(x, DEFAULT_BUFFER_M) for x in v.groups] or [DEFAULT_BUFFER_M])
            out.append(shapely.to_wkb(shapely.make_valid(shapely.from_wkb(g)).buffer((wide + 100) / 109_000)))  # 100 m more: "at the edge"
    return out


def protected(files):
    import multiprocessing, shapely
    from pipelines.common.osm_filter import Areas
    with multiprocessing.Pool(4) as pool:
        return Areas([shapely.from_wkb(g) for part in pool.map(_part, [(f, k, 6) for f in files for k in range(6)], chunksize=1) for g in part])


def date_of(r):
    return str(r.get("page_date") or "")


RANK = {"site": 0, "estate": 1, "village": 2, "town": 3, "area": 4}


def join(files):
    if not files:
        sys.exit("join needs the open land-use files (pipelines/projects/README_sites.md)")
    known, take, n, ours = projects(), defaultdict(list), Counter(), []
    for name, r in readings():
        faults, got = look(r, known.get(r.get("id")))
        if "sites_" not in name and name != "second":
            ours.append((r, got))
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
            g["ok"] = True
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
    if ours:  # what is published of our own readings: accepted rows as they are, all others only as "not found", whatever the reason
        keep = [{k: v for k, v in r.items() if v not in (None, "")} if g and (g.get("ok") or g["result"] == "area") else {"id": r["id"], "result": "not_found", "opened": "2026-12-31"} for r, g in ours if r.get("id") in known]
        (HERE / "data" / OURS).write_text('{"rows": [\n' + ",\n".join(json.dumps(r, ensure_ascii=False) for r in keep) + "\n]}\n", "utf-8")
    for g in out.values():
        g.pop("ok", None)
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
    te = json.loads((HERE / "data/pins_te.json").read_text("utf-8"))  # names of places that the map has only in Latin letters, or spells wrongly

    def both(p):
        p = {**p, "en": TIDY.get(p["en"], p["en"])}
        return {**p, "te": te[p["en"]]} if p["en"] in te else p  # our own spelling wins

    def of(url, who, day):
        if "openstreetmap.org" in url:
            return "src:osm"
        if url not in have:
            have[url] = i = source_id(url)
            if i not in ids:
                who = who or urlsplit(url).netloc
                new[i] = [i, ", ".join(x for x in (who, day) if x), who, url, "link only", "Page opened on 31 December 2026; own words, single figures with a link", "2026-12-31", "figures"]
        return have[url]
    named = {e["id"]: e.get("district") for e in items}
    towns = {plain(t["name"]["en"]) for t in read("out/units/towns.json")["units"]}
    for e in items:
        if e["kind"] in LINES:
            m = lines.get(e["id"])
            if m:
                m = m if isinstance(m, dict) else {"at": m}
                e.update(at=m["at"], position="exact" if m.get("exact") else "approximate")
                e.pop("pin", None); e.pop("pin_source", None); e.pop("site", None)
                if m.get("how", "course") == "course":
                    e["site"] = {"result": "line"}
                if m.get("pin"):
                    e["pin"], e["pin_source"] = m["pin"], m.get("pin_source", "src:osm")
            continue
        s = sites.get(e["id"])
        if not s or e.get("position") == "exact" and s.get("position") != "exact":
            continue
        nearer = s["result"] == "village" and e.get("pin") and e.get("position") != "exact" and plain(e["pin"]["en"]) in towns and plain(s["pin"]["en"]) != plain(e["pin"]["en"])  # the older mark is only the town, the paper names the village
        if e.get("at") and not nearer and s["result"] in ("village", "town", "area") and (s["result"] == "area" or metres(e["at"], s["at"]) < 5000):
            continue  # the mark we have is at least as near
        src = of(s["url"], s.get("publisher"), s.get("page_date")) if s.get("url") else None
        e["site"] = {"result": s["result"], **({"source": src} if src else {}), **{k: s[k] for k in ("how", "radius_m", "reported") if s.get(k)}}
        if s["result"] == "area":
            e.update(at=None, position="district")
            e.pop("pin", None); e.pop("pin_source", None)
            continue
        e.update(at=s["at"], position=s["position"], pin=both(s["pin"]), pin_source="src:osm" if s["how"] != "paper_coordinates" else src)
        if e.get("district") and s["district"] != e["district"]:  # the old border in the paper, today's in the atlas
            e["district"] = s["district"]
        if not e.get("district") and e["sec"] != "list" and not e.get("districts"):
            e["district"] = s["district"]
        if s.get("other"):
            o = s["other"]
            e["site"]["other"] = {"pin": both(o["pin"]), "source": of(o["url"], o.get("publisher"), o.get("page_date"))}
    changed = {e["id"]: named[e["id"]] for e in items if e.get("district") != named[e["id"]]}
    (HERE / "data/site_districts.json").write_text(json.dumps(changed, indent=0, sort_keys=True) + "\n", "utf-8")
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
    elif what in ("index", "ask", "propose", "join", "count"):
        {"index": lambda: index(rest[0]), "propose": lambda: propose(rest), "join": lambda: join(rest), "ask": lambda: ask(rest[0]), "count": count}[what]()
    else:
        sys.exit(__doc__)
