"""Twelve guided tours and their list: out/tours/*.json.     python pipelines/play/tours.py

Figures come from the built files where a file holds them, so a tour never says something else than a card.
Figures that no file holds stand in FACTS with the page on which they were read. The checks at the end stop the build.
"""
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[2]), str(HERE.parent)]
from tools.check_common import Labels, sources  # noqa: E402

OUT = HERE.parents[2] / "out"
LAYERS = ("projects", "projects-capital", "problems", "base-names", "base-places", "towns-buildings")
GIS, SES, MO, CROP = "src:apcrda-gis", "src:ap-ses-2024-25", "src:mospi-2026-11", "src:des-crops-2025"
ABS, WIKI, IGC, CENSUS, DDP = "src:des-abstract-2024", "src:wikipedia", "src:crda-igc-2016", "src:census-2011", "src:des-ddp-2025"


def read(path):
    return json.loads((OUT / path).read_text("utf-8"))


def item(slug):
    return read(f"projects/item/{slug}.json")


def percent(slug, date, source):
    """The last report of a project; the sentence names its date, so a newer report stops the build."""
    p = item(slug)["progress"][-1]
    assert (p["date"], p["source"]) == (date, source), f"{slug}: newer figure {p}, change the date in the sentence"
    return f"{p['percent']:g}"


def district(name, metric, as_of):
    unit = next(u["id"] for u in read("units/districts.json")["units"] if u["name"]["en"] == name)
    return figure(f"district/{unit[2:]}", metric, as_of)


def figure(unit, metric, as_of):
    f = next(x for x in read(f"stats/unit/{unit}.json")["facts"] if x["key"] == metric)
    assert f["as_of"] == as_of, f"{unit} {metric}: {f['as_of']}, change the date in the sentence"
    return f["value"]


def problem(pid, key):
    rows = read("problems/index.json")
    rows = rows if isinstance(rows, list) else next(v for v in rows.values() if isinstance(v, list))
    return next(f["value"] for x in rows if x["id"] == pid for f in x["facts"] if f["key"] == key)


def step(at, zoom, pitch, bearing, title, text, src, on=(), spot=None, year="now"):
    on = {"base-names", *on} | ({"towns-buildings"} if zoom >= 13 else set())
    assert on <= set(LAYERS), on
    return {"title": dict(zip(("en", "te"), title)), "text": dict(zip(("en", "te"), text)),
            "view": {"at": list(at), "zoom": zoom, "pitch": pitch, "bearing": bearing}, "year": year, "hour": 12,
            "layers": {x: x in on for x in LAYERS}, **({"spot": spot} if spot else {}), "sources": list(src)}


def tour(tid, title, text, *steps):
    return {"id": tid, "title": dict(zip(("en", "te"), title)), "text": dict(zip(("en", "te"), text)), "steps": list(steps)}


# ---- the checks --------------------------------------------------------------------------------------------------
def sentences(text):
    return len(re.findall(r"[.?!](?=\s|$)", re.sub(r"(?<=చ)\.(?=కి)|(?<=కి)\.(?=మీ)|(?<=మీ)\.(?=\s\S)|(?<=రూ)\.", "", text)))


def numbers(text):
    """All figures of a text, million, crore and lakh written out, so that 37.8 million and 3.78 కోట్లు are the same."""
    times = {"million": 1e6, "crore": 1e7, "lakh": 1e5, "కోట్": 1e7, "లక్ష": 1e5, "": 1}
    return sorted(round(float(n.replace(",", "")) * times[w], 3) for n, w in re.findall(r"(\d[\d,]*(?:\.\d+)?)(?: (million|crore|lakh|కోట్|లక్ష))?", text))


def spots():
    ids = {x["id"] for x in read("travel/sights.json")["items"]}
    return ids | {f"p:{p.stem}" for p in (OUT / "projects/item").glob("*.json")}


def check(tours):
    from shapely.geometry import Point, shape
    from shapely.ops import unary_union
    labels, known, ids = Labels(), sources(), spots()
    state = unary_union([shape(f["geometry"]).buffer(0) for f in read("units/districts.geojson")["features"]])
    assert len({t["id"] for t in tours}) == len(tours) == 12
    for t in tours:
        assert 5 <= len(t["steps"]) <= 8, t["id"]
        assert any(re.search(r"\b(Find|Look for|Count)\b", s["text"]["en"], re.I) for s in t["steps"]), f"{t['id']}: nothing to find"
        assert "?" in t["steps"][0]["text"]["en"], f"{t['id']}: no question at the start"
        for n, s in enumerate([t, *t["steps"]]):
            where = f"{t['id']} step {n}"
            for lang in ("en", "te"):
                title, text = s["title"][lang], s["text"][lang]
                assert title and text and len(text) <= 220 and sentences(text) <= (4 if lang == "te" else 2), f"{where} {lang}: {len(text)} characters, {sentences(text)} sentences"
                assert not labels.hit(title) and not labels.hit(text), f"{where} {lang}: wording"
                assert bool(re.search("[\u0c00-\u0c7f]", title + text)) == (lang == "te"), f"{where} {lang}: wrong script"
            assert numbers(s["text"]["en"]) == numbers(s["text"]["te"]), f"{where}: the two languages give different numbers"
            if n == 0:
                continue
            assert 2 <= len(s["title"]["en"].split()) <= 4, f"{where}: title"
            assert s["sources"] and all(x in known for x in s["sources"]), f"{where}: sources"
            assert "spot" not in s or s["spot"] in ids, f"{where}: spot"
            p, v = Point(s["view"]["at"]), s["view"]
            assert state.distance(p) * 111 * math.cos(math.radians(p.y)) <= 60, f"{where}: outside"
            assert 6.5 <= v["zoom"] <= 15.5 and 20 <= v["pitch"] <= 60, f"{where}: view"


# Which article a step rests on: the visitor finds the page, not only "Wikipedia".
ARTICLES = {"godavari": {1: "godavari-river", 5: "dowleswaram-barrage", 6: "godavari-river"}, "krishna": {2: "srisailam-dam", 3: "nagarjuna-sagar-dam"}, "forts": {1: "gandikota", 6: "gooty-fort"}, "ghats": {2: "borra-caves"},
            "coast": {2: "coringa-wildlife-sanctuary"}, "buddhist": {1: "amaravati-stupa", 4: "bojjannakonda", 5: "salihundam", 6: "amaravati-stupa"},
            "worship": {2: "gunadala-matha-shrine", 4: "gandikota"}, "rayalaseema": {4: "gandikota"}, "cyclone": {1: "cyclone-michaung", 2: "cyclone-michaung", 3: "cyclone-michaung"}}


def main():
    from tours_land import LAND
    from tours_people import PEOPLE
    by = {t["id"]: t for t in (*LAND, *PEOPLE)}
    order = ["krishna", "godavari", "buddhist", "crops", "forts", "ghats", "coast", "worship", "amaravati", "rayalaseema", "ports", "cyclone"]
    tours = [by.pop(x) for x in order]
    assert not by
    for tid, steps in ARTICLES.items():
        tour_steps = next(t for t in tours if t["id"] == tid)["steps"]
        for n, article in steps.items():
            assert WIKI in tour_steps[n - 1]["sources"], (tid, n)
            tour_steps[n - 1]["sources"] = [f"src:wp-{article}" if x == WIKI else x for x in tour_steps[n - 1]["sources"]]
    check(tours)
    (OUT / "tours").mkdir(exist_ok=True)
    dump = lambda name, x: (OUT / "tours" / f"{name}.json").write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")), "utf-8")  # noqa: E731
    for t in tours:
        dump(t["id"], t)
    dump("index", [{"id": t["id"], "title": t["title"], "text": t["text"], "steps": len(t["steps"]), "minutes": math.ceil(len(t["steps"]) * 20 / 60)} for t in tours])
    for t in tours:
        print(t["id"], len(t["steps"]))


if __name__ == "__main__":
    main()
