"""Material for the other rounds of the daily puzzle: out/play/rounds.json.   python pipelines/play/rounds.py      (after places.py)

stories  ids of places.json whose first fact can be asked as a riddle: it names neither the place nor half of its name
rivers   five drawn rivers: `on` = places at most 1 km from it, `off` = places at least 25 km from every line of it
towns    places with a name that people know, for "which is in this district?" and "from north to south"
figures  what four districts or towns can be put in order by; never income, reading, caste, illness or crime
The app makes the questions (app/src/modules/play/plan.ts). No question is written down here."""
from __future__ import annotations
import json, math, re, sys
from pathlib import Path

HERE, ROOT = Path(__file__).resolve().parent, Path(__file__).resolve().parents[2]
OUT = ROOT / "out"
sys.path[:0] = [str(ROOT / "tools"), str(HERE)]
from check_common import matrix  # noqa: E402

load = lambda f: json.loads((OUT / f).read_text("utf-8"))  # noqa: E731
RIVERS = {"godavari": ("Godavari", "గోదావరి"), "krishna": ("Krishna", "కృష్ణా"), "penna": ("Penna", "పెన్నా"), "tungabhadra": ("Tungabhadra", "తుంగభద్ర"), "vamsadhara": ("Vamsadhara", "వంశధార")}
# Read one by one: the sentence fits several places, or gives the name away in one language.
NOT = set("""t:251741 t:251743 t:251727 t:251792 t:253253 t:277319 t:248121 t:251760 t:248116 t:251752 wd:Q24948232 o:w223595125 o:n3986411584 o:w1243726369 o:w782449328 wd:Q2012032 o:w144524995
o:r21123057 wd:Q130260013 o:w322960645 wd:Q28170026 o:r21203626 wd:Q24948627 o:w135417091 o:n243711653 o:w1247336003 wd:Q3895706""".split())
FIGURES = ["density", "rainfall", "forest_share", "sown_share", "road_density", "paddy_area"]
COMMON = {"temple", "fort", "dam", "lake", "beach", "caves", "cave", "falls", "hill", "hills", "sanctuary", "park", "national", "wildlife", "reservoir", "island", "town", "bird", "lighthouse", "valley", "temples", "reserve", "tiger", "bridge", "buddhist"}


def lines_of(river):
    for steps in river["lines"]:
        x = y = 0
        line = []
        for a, b in zip(steps[::2], steps[1::2]):
            x, y = x + a, y + b
            line.append((x / 1000, y / 1000))
        yield line


def far(at, lines):
    """Kilometres to the nearest line."""
    kx, best = 111.32 * math.cos(math.radians(at[1])), 1e9
    for line in lines:
        q = [((x - at[0]) * kx, (y - at[1]) * 110.6) for x, y in line]
        for (x, y), (u, v) in zip(q, q[1:]):
            dx, dy = u - x, v - y
            size = dx * dx + dy * dy
            t = max(0, min(1, -(x * dx + y * dy) / size)) if size else 0
            best = min(best, math.hypot(x + t * dx, y + t * dy))
    return best


def words(text):
    return {w for w in re.findall(r"[a-z]{4,}", text.lower())} - COMMON


def main():
    all_, osm = load("play/places.json"), json.loads((HERE / "places_osm.json").read_text("utf-8"))["river"]
    places = all_["places"]
    both = {i for i, p in places.items() if p["name"].get("te")}
    stories = sorted(i for i in both - NOT if places[i]["facts"][0]["source"] in ("src:wikipedia", "src:wikidata")
                     and not words(places[i]["name"]["en"]) & words(places[i]["facts"][0]["text"]["en"]))
    rivers = {}
    for r in load("play/state.json")["rivers"]:
        en, te = RIVERS[r["name"]]
        lines, says = list(lines_of(r)), lambda i, w: any(en in t for t in [places[i]["name"]["en"]] + [f["text"]["en"] for f in places[i]["facts"]][:w])
        on = sorted(i for i in both if i in osm and osm[i][0] == en and osm[i][1] <= 1 and not says(i, 0) and te not in places[i]["name"]["te"])
        off = sorted(i for i in both if far(places[i]["at"], lines) >= 25 and places[i]["r"] < 15 and not says(i, 2) and not i.startswith("m:"))
        assert all(far(places[i]["at"], lines) < 3 for i in on), en
        rivers[r["name"]] = {"name": {"en": en, "te": te}, "on": on, "off": off}
    twice = [places[i]["name"]["en"] for i in both]
    towns = sorted(i for i in both if twice.count(places[i]["name"]["en"]) == 1 and (i.startswith("t:") or i in stories and places[i]["r"] < 15 and not i.startswith("m:")))

    metrics, table = {m["key"]: m for m in load("stats/metrics.json")}, matrix(load("stats/matrix/district.json"))
    units = load("units/districts.json")
    figures = [{"key": "area", "unit": "km2", "digits": 0, "as_of": units["as_of"], "source": units["outline_source"], "kind": "estimated", "rows": {u["id"]: round(u["area_km2"]) for u in units["units"]}}]
    for k in FIGURES:
        m, rows = metrics[k], {u: v for u, v in table[k].items() if v}
        assert len(rows) >= 15, k
        figures.append({"key": k, "unit": m["unit"], "digits": 1 if k.endswith("share") else 0, "as_of": m["as_of"], **({"period": m["period"]} if m.get("period") else {}),
                        "source": (m.get("sources_by_level") or {}).get("district", [m["source"]])[0], "kind": m["kind"], "rows": rows})
    m, people = metrics["population_2011"], matrix(load("stats/matrix/town.json"))["population_2011"]
    big = sorted(((v, i) for i, v in people.items() if v and i in both), reverse=True)[:40]
    figures.append({"key": "population_2011", "unit": m["unit"], "digits": 0, "as_of": m["as_of"], "source": m["source"], "kind": "official", "rows": {i: v for v, i in big}})

    data = {"as_of": all_["as_of"], "stories": stories, "rivers": rivers, "towns": towns, "figures": figures}
    (OUT / "play/rounds.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(len(stories), "stories,", len(towns), "towns,", {k: (len(r["on"]), len(r["off"])) for k, r in rivers.items()}, {f["key"]: len(f["rows"]) for f in figures}, (OUT / "play/rounds.json").stat().st_size, "bytes")


if __name__ == "__main__":
    main()
