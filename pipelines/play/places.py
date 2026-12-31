"""Places of the daily puzzle "Where is this?": out/play/places.json.   python pipelines/play/places.py [contact.json]

The choice is made by hand (places_pool.py). Names, positions, texts and figures come from out/; positions of mandal towns and nearby rivers from
places_osm.json (made by places_osm.py from our own OpenStreetMap tiles). Distances are our own measurement in a straight line. Needs: shapely, pyyaml.
Day d (days since 1 January 1970, date in India) plays lists[i][d % len(lists[i])] for i = 0..4."""
from __future__ import annotations
import csv, json, math, random, sys
from datetime import date
from functools import lru_cache
from pathlib import Path
from shapely.geometry import Point, shape

HERE, ROOT = Path(__file__).resolve().parent, Path(__file__).resolve().parents[2]
OUT = ROOT / "out"
sys.path[:0] = [str(ROOT / "tools"), str(HERE)]
from check_common import Labels, matrix  # noqa: E402
from places_pool import LISTS  # noqa: E402
from places_text import SIZES, STATUS, TELUGU, TOWNS, WORKS  # noqa: E402

AS_OF, DAYS = "2026-12-23", 730
FIRST = (date(2026, 12, 24) - date(1970, 1, 1)).days
KINDS = set("temple buddhist fort church mosque monument museum cave hill beach waterfall lake dam island river delta forest town port bridge lighthouse park geology airport".split())
RADIUS = {"town": 8, "dam": 8, "hill": 8, "lake": 15, "delta": 20, "forest": 15, "river": 15}
ZOOM = {"town": 11.5, "lake": 11.4, "dam": 11.3, "delta": 10.9, "forest": 11.1, "river": 11.3, "hill": 11.4, "beach": 11.3, "port": 11.3}
PITCH = {"hill": 58, "fort": 56, "cave": 56, "waterfall": 58, "forest": 57}

# English name -> Telugu name. "branch" = an arm of the Godavari in its delta.
RIVERS = {"Krishna": "కృష్ణా", "Penna": "పెన్నా", "Godavari": "గోదావరి", "Gundlakamma": "గుండ్లకమ్మ", "Tungabhadra": "తుంగభద్ర", "Handri": "హంద్రి", "Papagni": "పాపాగ్ని",
          "Munneru": "మున్నేరు", "Vedavati": "వేదవతి", "Chitravati": "చిత్రావతి", "Vamsadhara": "వంశధార", "Paleru": "పాలేరు", "Sagileru": "సగిలేరు", "Vegavati": "వేగావతి",
          "Sabari": "శబరి", "Nagavali": "నాగావళి", "Swarnamukhi": "స్వర్ణముఖి", "Gosthani": "గోస్తనీ", "Kundu": "కుందూ", "Cheyyeru": "చెయ్యేరు", "Kattaleru": "కట్టలేరు", "branch": ""}
# Large towns for "about 40 km north of ...", with the Telugu dative.
CITIES = {"t:251719": "విశాఖపట్నానికి", "t:251746": "విజయవాడకు", "t:251757": "గుంటూరుకు", "t:251772": "నెల్లూరుకు", "t:251725": "రాజమహేంద్రవరానికి", "t:251789": "కర్నూలుకు",
          "t:251731": "కాకినాడకు", "t:248121": "తిరుపతికి", "t:251782": "కడపకు", "t:248112": "అనంతపురానికి", "t:251709": "విజయనగరానికి", "t:251739": "ఏలూరుకు",
          "t:251766": "ఒంగోలుకు", "t:251795": "నంద్యాలకు", "t:251750": "మచిలీపట్నానికి", "t:248122": "చిత్తూరుకు", "t:251700": "శ్రీకాకుళానికి"}
WINDS = [("north", "ఉత్తరంగా"), ("north-east", "ఈశాన్యంగా"), ("east", "తూర్పుగా"), ("south-east", "ఆగ్నేయంగా"), ("south", "దక్షిణంగా"), ("south-west", "నైరుతిగా"),
         ("west", "పడమరగా"), ("north-west", "వాయువ్యంగా")]
MONTHS = {"10": ("October", "అక్టోబర్"), "11": ("November", "నవంబర్"), "12": ("December", "డిసెంబర్")}


@lru_cache(None)
def load(name):
    return json.loads((OUT / name).read_text("utf-8"))


def pool():
    """(level, id, fields) in the order of the pool file."""
    for level, text in LISTS.items():
        for line in text.strip().splitlines():
            i, kind, r, extra = (x.strip() for x in line.split("|"))
            yield level, i, {"kind": kind, "r": int(r) if r else None, **dict(x.split("=", 1) for x in extra.split())}


@lru_cache(None)
def known():
    """id -> name and position of everything that out/ knows and the pool may use."""
    k = {}
    for f in sorted((OUT / "search").glob("*.json")):
        rows = json.loads(f.read_text("utf-8")).get("rows")
        for r in rows if isinstance(rows, list) else []:
            if r[0].startswith("o:"):
                k[r[0]] = {"name": {"en": r[1], **({"te": r[2]} if r[2] else {})}, "at": r[3:5]}
    for m in load("units/mandals.json")["units"]:
        k[m["id"]] = {"name": m["name"], "at": m["centre"]}
    for rows in (load("projects/index.json"), load("towns/index.json"), load("travel/sights.json")["items"]):
        k.update({x["id"]: x for x in rows if x.get("at")})
    return k


def km(a, b):
    return math.hypot((a[0] - b[0]) * 111.32 * math.cos(math.radians((a[1] + b[1]) / 2)), (a[1] - b[1]) * 110.6)


def fact(en, te, source):
    return {"text": {"en": en, **({"te": te} if te else {})}, "source": source}


def number(v):
    s = str(int(v))
    head, tail = s[:-3], s[-3:]
    while len(head) > 2:
        head, tail = head[:-2], head[-2:] + "," + tail
    return f"{head},{tail}" if head else tail


def f_distance(i, at, r):
    best = min((x for x in CITIES if x != i and km(known()[x]["at"], at) > 1.5), key=lambda x: km(known()[x]["at"], at))
    a, d = known()[best]["at"], km(known()[best]["at"], at)
    d = round(d) if d < 30 else round(d / 5) * 5
    en, te = WINDS[round(math.degrees(math.atan2((at[0] - a[0]) * math.cos(math.radians(a[1])), at[1] - a[1])) / 45) % 8]
    wide = r >= 15
    if d < 10 and not wide:
        c = known()[best]["name"]
        return fact(f"About {d} km {en} of the centre of {c['en']}.", f"{c['te']} నగర కేంద్రానికి {te} నేరుగా సుమారు {d} కి.మీ.", "src:osm")
    return fact(f"{'Its middle is about' if wide else 'About'} {d} km {en} of {known()[best]['name']['en']}, straight line.",
                f"{'దీని మధ్యభాగం ' if wide else ''}{CITIES[best]} {te} నేరుగా సుమారు {d} కి.మీ.", "src:osm")


def f_river(i, rivers, told=""):
    if i not in rivers:
        return None
    n, d = rivers[i]
    if n in told or (n == "branch" and "Godavari" in told):
        return None
    if n == "branch":
        return fact("Close to a branch of the Godavari in its delta.", "డెల్టాలోని గోదావరి పాయకు దగ్గరలో ఉంది.", "src:osm")
    return fact(f"On the {n} river.", f"{RIVERS[n]} నది ఒడ్డున ఉంది.", "src:osm") if d < 1 else fact(f"Close to the {n} river.", f"{RIVERS[n]} నదికి దగ్గరలో ఉంది.", "src:osm")


def figure(facts, key):
    return next((f for f in facts if f["key"] == key), None)


def f_people(i):
    if i.startswith("m:"):
        f = figure(load(f"stats/unit/mandal/{i[2:]}.json")["facts"], "population_2011")
        return fact(f"{number(f['value'])} people lived in this mandal in 2011.", f"2011లో ఈ మండలంలో {number(f['value'])} మంది నివసించారు.", f["source"])
    town = f"stats/unit/town/{i[2:]}.json"  # the same figure as in the card and in "More or less"
    f = (figure(load(town)["facts"], "population_2011") if (OUT / town).exists() else None) or figure(known()[i].get("facts", []), "population_2011") if i.startswith("t:") else None
    city = f and known()[i]["type"] == "corporation"
    return f and fact(f"The {'city' if city else 'town'} had {number(f['value'])} people in 2011.", f"2011లో ఈ {'నగర' if city else 'పట్టణ'} జనాభా {number(f['value'])}.", f["source"])


@lru_cache(None)
def table():
    """{metric: {mandal: value}}, only values above zero (a zero is often a gap in the handbook)."""
    return {k: {u: v for u, v in x.items() if v is not None and (v > 0 or k == "rainfall_change")} for k, x in matrix(load("stats/matrix/mandal.json")).items()}


@lru_cache(None)
def counted():
    return matrix(load("stats/matrix/mandal.json"))


# metric: (side that says something, least or most value worth telling, sentence). {m} = "this mandal" or "its mandal".
HIGH, LOW, RAIN = 1, -1, ("June 2023 to May 2024", "2023 జూన్ - 2024 మే:")
TELL = [
    ("forest_share", HIGH, 30, "Forest covered {v} % of {m} in 2023-24.", "2023-24లో {t} {v} % అడవి."),
    ("sown_share", HIGH, 55, "Crops were sown on {v} % of {m} in 2023-24.", "2023-24లో {t} {v} % భూమిలో పంటలు వేశారు."),
    ("irrigated_share", HIGH, 90, "In {m}, {v} % of the sown land was irrigated in 2023-24.", "2023-24లో {t} సాగు భూమిలో {v} % కు సాగునీరు అందింది."),
    ("irrigated_share", LOW, 25, "In {m}, only {v} % of the sown land was irrigated in 2023-24.", "2023-24లో {t} సాగు భూమిలో {v} % కు మాత్రమే సాగునీరు అందింది."),
    ("paddy_area", HIGH, 6000, "Paddy grew on {v} hectares of {m} in 2023-24, all seasons.", "2023-24లో అన్ని సీజన్లు కలిపి {t} {v} హెక్టార్లలో వరి పండించారు."),
    ("rainfall", HIGH, 1100, "{V} mm of rain fell in {m} from " + RAIN[0] + ".", RAIN[1] + " {t} {v} మి.మీ. వర్షం కురిసింది."),
    ("rainfall", LOW, 500, "Only {v} mm of rain fell in {m} from " + RAIN[0] + ".", RAIN[1] + " {t} {v} మి.మీ. వర్షమే కురిసింది."),
    ("rainfall_change", LOW, -35, "Rain in {m} was {v} % below normal from " + RAIN[0] + ".", RAIN[1] + " {t} సాధారణం కంటే {v} % తక్కువ వర్షం కురిసింది."),
    ("rainfall_change", HIGH, 20, "Rain in {m} was {v} % above normal from " + RAIN[0] + ".", RAIN[1] + " {t} సాధారణం కంటే {v} % ఎక్కువ వర్షం కురిసింది."),
    ("groundwater_depth", HIGH, 15, "Ground water lay {v} m deep in {m} in November 2023.", "2023 నవంబర్‌లో {t} భూగర్భ జలం {v} మీ. లోతున ఉంది."),
]
RANKED = {("rainfall", HIGH): ("Among the ten mandals with the most rain (of {n} with figures): {v} mm, " + RAIN[0] + ".", "లెక్కలు ఉన్న {n} మండలాల్లో, అత్యధిక వర్షం కురిసిన పది మండలాల్లో ఒకటి: 2023 జూన్ - 2024 మే, {v} మి.మీ."),
          ("rainfall", LOW): ("Among the ten mandals with the least rain (of {n} with figures): {v} mm, " + RAIN[0] + ".", "లెక్కలు ఉన్న {n} మండలాల్లో, అతి తక్కువ వర్షం కురిసిన పది మండలాల్లో ఒకటి: 2023 జూన్ - 2024 మే, {v} మి.మీ."),
          ("paddy_area", HIGH): ("Among the ten mandals with the most paddy (of {n} with figures): {v} hectares in 2023-24.", "లెక్కలు ఉన్న {n} మండలాల్లో, వరి అత్యధికంగా పండే పది మండలాల్లో ఒకటి: 2023-24లో {v} హెక్టార్లు.")}


def f_numbers(i, mandal):
    """Facts from the mandal table, the most unusual value first: [(share of mandals that are at least as extreme, fact)]."""
    out = {}
    for key, side, limit, en, te in TELL if mandal else ():
        v = table()[key].get(mandal)
        if v is None or (v - limit) * side < 0:
            continue
        better, n = sum((x - v) * side > 0 for x in table()[key].values()), len(table()[key])
        source = figure(load(f"stats/unit/mandal/{mandal[2:]}.json")["facts"], key)
        assert source and source["value"] == v and source["as_of"][:4] in ("2023", "2024"), (i, key)
        if better < 10 and (key, side) in RANKED:
            en, te = RANKED[key, side]
        own, shown = i.startswith("m:"), 99 if key.endswith("share") and 99 < v < 99.95 else round(v)
        printed = sum(v is not None for v in counted()[key].values())
        words = {"v": number(abs(shown)), "V": number(abs(shown)), "n": printed, "m": "this mandal" if own else "its mandal", "t": "ఈ మండలంలో" if own else "ఇక్కడి మండలంలో"}
        kind = key.split("_")[0]
        if kind not in out or better / n < out[kind][0]:
            out[kind] = (better / n, fact(en.format(**words), te.format(**words), source["source"]))
    return sorted(out.values(), key=lambda x: x[0])


def f_sight(i, at):
    """The nearest sight within 8 km; only sights that the puzzle itself uses."""
    use = {x for _, x, _ in pool()} - {i} | {t[0] for x, t in TOWNS.items() if x != i}
    near = [(km(s["at"], at), s["name"]) for s in load("travel/sights.json")["items"] if s["id"] in use and s["id"] != i and 2 <= km(s["at"], at) <= 8]
    if near:
        d, n = min(near, key=lambda x: x[0])
        return fact(f"{n['en']}: about {round(d)} km away.", f"{n['te']}: సుమారు {round(d)} కి.మీ. దూరం.", "src:osm")


def f_coast(i, district):
    """Land lost to the sea, from out/problems."""
    p = next((p for p in load("problems/index.json") if p["kind"] == "erosion" and p["area"] == [district]), None)
    f = p and figure(p["facts"], "coast_eroded")
    if f and p["since"] == "1990" and f["as_of"] == "2021":
        return fact(f"{f['value']} km of this district's coast lost land from 1990 to 2021.", f"1990 నుంచి 2021 వరకు ఈ జిల్లాలో {f['value']} కి.మీ. తీరం కోతకు గురైంది.", f["source"])


def f_work(i):
    if i == "p:krishnapatnam-port-phase-2":
        text = load("projects/item/krishnapatnam-port-phase-2.json")["today"]["en"]
        assert "11 berths working, 37.8 million tonnes handled from April to November 2024" in text
        return fact("11 berths handled 37.8 million tonnes from April to November 2024.", "2024 ఏప్రిల్ నుంచి నవంబర్ వరకు 11 బెర్తుల్లో 3.78 కోట్ల టన్నుల సరుకు రవాణా జరిగింది.",
                    "src:ap-ses-2024-25")
    if i in WORKS:
        slug, en, te = WORKS[i]
        item = load(f"projects/item/{slug}.json")
        p, status = item["progress"][-1], STATUS[item["status"]]
        y, m = p["date"].split("-")
        assert p["percent"] < 100 and (item["status"] != "preparation" or p["percent"] == 0), slug
        return fact(f"{en}: {status[0]} in {MONTHS[m][0]} {y}, {p['percent']:g} % done.", f"{te}: {y} {MONTHS[m][1]} నాటికి {status[1]}, {p['percent']:g} % పూర్తి.", p["source"])


def f_what(kind, district, en):
    """For water and coast without a text of their own."""
    d_en, d_te = district["en"], district["te"]
    what = {"lake": ("Tank", "చెరువు") if "Tank" in en else ("Reservoir", "జలాశయం"), "dam": ("Barrage", "బ్యారేజీ") if "Barrage" in en else ("Dam", "డ్యామ్")}.get(kind)
    if what:
        return fact(f"{what[0]} in {d_en} district.", f"{d_te} జిల్లాలోని {what[1]}.", "src:osm")
    if kind in ("beach", "port", "delta"):
        return fact(f"On the Bay of Bengal, in {d_en} district.", f"{d_te} జిల్లాలో బంగాళాఖాతం తీరంలో ఉంది.", "src:osm")


def facts_of(i, p, osm, district, names):
    """The two most telling facts. Distance and population only fill gaps."""
    sight = next((s for s in load("travel/sights.json")["items"] if s["id"] == (TOWNS[i][0] if i in TOWNS else i)), None)
    far, numbers = f_distance(i, p["at"], p["r"]), f_numbers(i, osm["mandal"].get(i) if p["r"] < 15 else None)      # a wide landscape is more than one mandal
    rare, common = [f for e, f in numbers if e <= .05], [(e, f) for e, f in numbers if e > .05]
    if sight:
        text = TOWNS[i][1:] if i in TOWNS else (sight["text"]["en"], TELUGU.get(i, sight["text"].get("te")))
        first = fact(*text, "src:wikipedia" if "src:wikipedia" in sight["sources"] else "src:wikidata")
        size = i in SIZES and fact(*SIZES[i], "src:wikipedia")
        return [first, f_people(i) or size or f_river(i, osm["river"], text[0] + p["name"]["en"]) or (rare or [far])[0]]
    river, work, near = f_river(i, osm["river"], p["name"]["en"]), f_work(i), f_sight(i, p["at"])
    sea = "sea" in p and fact("Near the Bay of Bengal.", "బంగాళాఖాతానికి దగ్గరలో ఉంది.", "src:osm")
    if i.startswith("t:"):
        some = [x for x in (work, *rare, river, sea, near, *(f for _, f in common)) if x]
        return [some[0] if some else far, f_people(i) or next(x for x in some[1:] + [far])]
    if i.startswith("m:"):
        some = [x for x in (work, river, sea, *rare, near, *(f for _, f in common), far, f_people(i)) if x]
        return some[:2]
    coast = p["kind"] in ("beach", "port", "delta") and f_coast(i, district)
    some = [x for x in (work, river, coast, *rare, near, *(f for e, f in common if e <= .35)) if x]
    return (some + [f_what(p["kind"], names[district], p["name"]["en"]), far])[:2] if len(some) != 1 else [some[0], far]


def view_of(p, rnd):
    kind, big = p["kind"], p["r"]
    zoom = float(p.get("z") or (10.9 if big >= 15 else ZOOM.get(kind, 11.6) - (.2 if big >= 10 else 0)))
    bearing = int(p["b"]) if "b" in p else int(p["sea"]) + rnd.choice((0, -65, 60)) if "sea" in p else rnd.choice((-55, -35, -20, 15, 30, 50, 110, 160))
    at = [float(v) for v in p["v"].split(",")] if "v" in p else p["at"]
    return {"at": [round(v, 4) for v in at], "zoom": round(zoom, 1), "pitch": int(p.get("p") or PITCH.get(kind, 50)), "bearing": (bearing + 180) % 360 - 180}


def arrange(lists, places, seed=20261224, rounds=500000):
    """Seeded shuffle, then swaps inside a list as long as they make the days better: at least four districts, nothing closer than 25 km."""
    rnd = random.Random(seed)
    for x in lists:
        rnd.shuffle(x)
    ids = [i for x in lists for i in x]
    near = {(a, b) for a in ids for b in ids if a != b and km(places[a]["at"], places[b]["at"]) < 25}

    def cost(day):
        five = [x[day % len(x)] for x in lists]
        names = len({places[i]["district"] for i in five})
        towns = sum(places[i]["kind"] == "town" for i in five)
        return 10 * max(0, 4 - names) + (5 - names) + 3 * max(0, towns - 3) + 4 * sum((a, b) in near for n, a in enumerate(five) for b in five[:n])
    days = range(FIRST, FIRST + DAYS)
    now = {d: cost(d) for d in days}
    for _ in range(rounds):
        x = rnd.choice(lists)
        a, b = rnd.sample(range(len(x)), 2)
        touched = [d for s in (a, b) for d in range(FIRST + (s - FIRST) % len(x), FIRST + DAYS, len(x))]
        before = sum(now[d] for d in touched)
        x[a], x[b] = x[b], x[a]
        new = {d: cost(d) for d in touched}
        if sum(new.values()) <= before:
            now.update(new)
        else:
            x[a], x[b] = x[b], x[a]
    return near


def main():
    osm = json.loads((HERE / "places_osm.json").read_text("utf-8"))
    labels, sources = Labels(), {r["id"]: r for r in csv.DictReader((ROOT / "sources.csv").open(encoding="utf-8", newline=""))}
    districts = [(f["properties"]["id"], shape(f["geometry"])) for f in load("units/districts.geojson")["features"]]
    names = {u["id"]: u["name"] for u in load("units/districts.json")["units"]}
    state = shape(load("units/ap.geojson")["features"][0]["geometry"]).buffer(.03)
    lists, places = [[] for _ in range(5)], {}
    for level, i, p in pool():
        assert i not in places, i
        k = known()[i]
        name = {"en": p.get("en", k["name"]["en"]).replace("_", " ").strip(), "te": p.get("te", k["name"].get("te") or "").replace("_", " ").strip()}
        if not name["te"]:
            del name["te"]
        p.update(name=name, at=[round(v, 4) for v in osm["at"].get(i, k["at"])], r=p["r"] or RADIUS.get(p["kind"], 6))
        rnd, pt = random.Random(i), Point(p["at"])
        assert not any(labels.hit(x) for x in name.values()), "a name may not be shown"
        assert state.contains(pt), f"{i} is outside"
        district = min(districts, key=lambda d: d[1].distance(pt))
        assert district[1].distance(pt) < .03, i
        places[i] = {"name": name, "at": p["at"], "kind": p["kind"], "district": district[0], "level": level, "r": p["r"], "view": view_of(p, rnd),
                     "facts": facts_of(i, p, osm, district[0], names), "spot": i}
        lists[level - 1].append(i)
    near = arrange(lists, places)

    # ---- proofs ----
    size = [len(x) for x in lists]
    assert min(size) >= 61 and all(math.gcd(a, b) == 1 for n, a in enumerate(size) for b in size[:n]), size
    assert len({i for x in lists for i in x}) == sum(size) == len(places)
    last, few, close = {}, 0, 0
    for d in range(FIRST, FIRST + DAYS):
        five = [x[d % len(x)] for x in lists]
        for i in five:
            assert d - last.get(i, -999) >= 61, "a place comes back within 60 days"
            last[i] = d
        few += len({places[i]["district"] for i in five}) < 4
        close += any((a, b) in near for a in five for b in five)
    for i, p in places.items():
        assert p["kind"] in KINDS and 6 <= p["r"] <= 30, i
        assert len(p["facts"]) == 2 and p["facts"][0]["text"] != p["facts"][1]["text"], i
        for f in p["facts"]:
            assert f["source"] in sources and sources[f["source"]]["publish"] != "no" and f["text"]["en"] and f["text"].get("te"), i
            assert not any(labels.hit(x) for x in f["text"].values()), "a text may not be shown"
        v = p["view"]
        assert 10.8 <= v["zoom"] <= 12.3 and 45 <= v["pitch"] <= 60 and km(v["at"], p["at"]) <= 2.0, i
    ids = list(places)
    assert not [1 for n, a in enumerate(ids) for b in ids[:n] if km(places[a]["at"], places[b]["at"]) < 2], "two places for one spot"

    data = {"as_of": AS_OF, "method": {
        "en": "Chosen by hand for what can be seen from above. Day number = days since 1 January 1970 in India; list i shows place number (day mod length). Distances are our own measurement in a straight line.",
        "te": "పై నుంచి చూస్తే ఏం కనిపిస్తుందో చూసి, ప్రదేశాలను మేమే ఒక్కొక్కటిగా ఎంచుకున్నాం. రోజు సంఖ్య అంటే భారత కాలమానం ప్రకారం 1 జనవరి 1970 నుంచి గడిచిన రోజులు. ఆ సంఖ్యను జాబితా పొడవుతో భాగిస్తే వచ్చే శేషమే, జాబితా i లో ఆ రోజు చూపే ప్రదేశం సంఖ్య. దూరాలు మేము సరళ రేఖలో కొలిచినవి."}, "lists": lists, "places": places}
    out = OUT / "play/places.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), "utf-8")
    assert out.stat().st_size < 220 * 1024, out.stat().st_size
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps([{"id": i, "name": p["name"]["en"], "at": p["view"]["at"], "zoom": p["view"]["zoom"], "bearing": p["view"]["bearing"]}
                                                 for i, p in places.items()], ensure_ascii=False, indent=0), "utf-8")
    count = {n["en"]: sum(p["district"] == d for p in places.values()) for d, n in names.items()}
    print(size, sum(size), "places,", out.stat().st_size, "bytes")
    print("days of", DAYS, "with fewer than four districts:", few, "| with two places closer than 25 km:", close)
    print("no Telugu name:", [i for i, p in places.items() if "te" not in p["name"]])
    print(dict(sorted(count.items(), key=lambda c: c[1])))


if __name__ == "__main__":
    main()
