"""Tests the small published files for sense: sums, dates, shares, money, doubles, positions, borders, words.

    python tools/check_facts.py [--root DATA_REPOSITORY] [--out REPORT_FOLDER]
    python tools/check_facts.py --sample 20 --seed 1        20 random facts with their sources, to be read again by hand
    python tools/check_facts.py --flagship                  all projects with full text and high confidence, with their sources

The validator of the builders tests the form (schemas); this program tests the content. A test whose file does not exist yet is skipped and named.
"""
from __future__ import annotations
import argparse, datetime, difflib, json, math, random, re, sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_common as cc

TODAY = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5.5))).date().isoformat()
AP, DISTRICTS, MANDALS = "s:28", 28, 688
SUM_UNITS = re.compile(r"^(?:people|persons?|households?|houses?|families|crore(?: (?:rupees|INR))?|₹ ?crore|rs crore|inr crore|lakh(?: rupees)?|ha|hectares?|km2|sq ?km|km|number|count|villages?|"
                       r"schools?|colleges?|hospitals?|vehicles?|tonnes?|births|deaths|cases|spots|accounts?|cards?|pensions?|centres?|branches|beds|stations?|trees|connections?)$", re.I)
NO_SUM = re.compile(r"per_|_per|rate|share|percent|pct|ratio|density|avg|average|mean|median|index|score|rank|depth|income_person|growth", re.I)
OVER_100 = re.compile(r"growth|change|intensity|ratio|enrol|coverage_of_target|achiev|of_normal|deviation|capacity|index", re.I)
FORECAST = re.compile(r"project(?:ion|ed)|forecast|estimate[ds]? for|advance estimate|target|planned|అంచనా", re.I)
PARTY = re.compile(r"\b(?:TDP|YSRCP|YSR Congress|BJP|Jana ?Sena|Congress|CPI(?:\(M\))?|Telugu Desam|BRS|opposition leader)\b")
PRAISE = re.compile(r"\b(?:world[- ]class|visionary|historic|iconic|state[- ]of[- ]the[- ]art|prestigious|remarkable|dream project|game[- ]changer|unprecedented|glorious|so-called|shameful|failed miserably)\b", re.I)
TE = re.compile(r"[\u0c00-\u0c7f]")
PRESS_HOST = re.compile(r"deccanchronicle|thehindu|hansindia|newsmeter|thenewsminute|timesofindia|indianexpress|etvbharat|telugubulletin|southfirst|m9\.news|wikipedia|hyderabadmail|patrika|sakshi|eenadu|gulte", re.I)
# Places that lie inside the Survey of India outline and are cut off by many foreign maps: they must be inside every outline of India here.
INSIDE = [(74.3, 35.9), (73.5, 34.4), (79.5, 35.3), (76.5, 36.1), (77.0, 35.4), (91.9, 27.6), (95.8, 28.8), (78.9, 32.7), (93.83, 7.05), (92.85, 12.6)]
SKIPPED: list[str] = []


def walk(node, path=""):
    """Every dictionary in a JSON tree with its path."""
    if isinstance(node, dict):
        yield path, node
        for k, v in node.items():
            yield from walk(v, f"{path}/{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk(v, f"{path}/{i}")


def is_fact(d: dict) -> bool:
    return "value" in d and "key" in d and "source" in d


def later(date: object, than: str = TODAY) -> bool:
    """True if an ISO date (year, month or day) begins after the other one."""
    d = str(date or "")
    return bool(re.match(r"^\d{4}", d)) and d[: len(than)] > than[: len(d)]


def km(a, b) -> float:
    dx = math.radians(b[0] - a[0]) * math.cos(math.radians((a[1] + b[1]) / 2)); dy = math.radians(b[1] - a[1])
    return 6371 * math.hypot(dx, dy)


def text_of(t) -> str:
    return " ".join(str(v) for v in t.values()) if isinstance(t, dict) else str(t or "")


def have(out: Path, rel: str):
    d = cc.read_json(out / rel)
    if d is None:
        SKIPPED.append(rel)
    return d


def rows_of(data) -> list[dict]:
    """The builders may write a list or an object with a list in it."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return next((v for v in data.values() if isinstance(v, list) and v and isinstance(v[0], dict)), [])
    return []


def strings(node, box=None, key="", place=""):
    """Every text in a JSON tree: (key, text, the object around it, id of the nearest object that has one)."""
    if isinstance(node, dict):
        place = str(node.get("id") or (node.get("properties") or {}).get("id") or place) if not isinstance(node.get("properties"), list) else place
        for k, v in node.items():
            if k not in {"coordinates", "url", "source", "sources", "geometry"}:
                yield from strings(v, node, k if k not in {"en", "te"} or not key else key, place)
    elif isinstance(node, list):
        ident = next((x for x in node[:4] if isinstance(x, str) and re.match(r"^(?:[a-z]{1,2}):", x)), place)      # rows of the search index
        for v in node:
            yield from strings(v, box, key, ident)
    elif isinstance(node, str) and node:
        yield key, node, box or {}, place


PROSE = {"text", "today", "future", "note", "method", "rule", "description", "attribution", "hint", "summary", "quote", "licence", "terms_note", "legend"}


# How the heights of the ground were measured is no place. Only in these two fields of this one file; whatever else such a text says is still read.
METHOD_FILE, METHOD_KEYS, METHOD = "out/stats/extra/finder.json", {"period", "method"}, re.compile(r"(?i)\bsatellite radar(?=[,.]|$)|ఉపగ్రహ రాడార్(?=[,.]|$)")


def forbidden(root: Path, out: Path, r: cc.Report) -> None:
    """Names of places that no Indian map may show, in ANY field. The validator looks only at fields called `name`."""
    labels, n = cc.Labels(root if (root / "rules/no_label.yaml").is_file() else cc.ROOT), 0
    for p in sorted([*out.rglob("*.json"), *out.rglob("*.geojson")]):
        rel, seen, data = str(p.relative_to(root)), Counter(), cc.read_json(p)
        whole = {"kind": data["kind"]} if isinstance(data, dict) and isinstance(data.get("kind"), str) else {}      # a list of one kind, its rows do not say it again
        for key, t, box, ident in strings(data):
            n += 1
            if rel == METHOD_FILE and key in METHOD_KEYS:
                t = METHOD.sub(" ", t)
            if not (g := labels.hit(t, whole | {k: v for k, v in box.items() if isinstance(v, str)})):
                continue
            unit = ident[:2] in {"s:", "d:", "m:", "v:", "t:"} or "/units/" in rel or rel.endswith("travel/places.json")       # lists of settlements
            if g == "military" and (unit or cc.forgiven(g, "places" if unit else "", box)) or cc.forgiven(g, "", box):
                continue
            if "/search/" in rel and g == "military" and not labels.hit(re.sub(r"(?i)\b(?:cantonment|cantt)\b", " ", t)):
                seen[("small", "name with 'cantonment' in the search list: allowed for a railway station, a town or a road only, look it up")] += 1
                continue
            seen[("soon", f"text mentions the group {g}: read by hand") if key in PROSE or len(t) > 120 else ("stop", f"name of the forbidden group {g}")] += 1
        for (lv, what), c in seen.items():
            r.add(lv, rel, what, c)
    r.note("texts compared with the no-label list", n)


def label(x: dict) -> str:
    """English name of a unit, in whichever of the two usual forms."""
    return str(x.get("en") or (x["name"].get("en") if isinstance(x.get("name"), dict) else x.get("name")) or "")


# ---- units ---------------------------------------------------------------------------------------------------------
def units(out: Path, r: cc.Report) -> dict:
    u = {k: rows_of(have(out, f"units/{k}.json") or []) for k in ("states", "districts", "mandals", "towns")}
    ds = [d for d in u["districts"] if d.get("parent", AP) == AP]
    ms = [m for m in u["mandals"] if not ds or m.get("parent") in {d["id"] for d in ds}]
    if ds and len(ds) != DISTRICTS:
        r.add("stop", "out/units/districts.json", f"{len(ds)} districts in Andhra Pradesh, there are {DISTRICTS}")
    if u["mandals"] and len(ms) != MANDALS:
        r.add("soon", "out/units/mandals.json", f"{len(ms)} mandals with a parent district of Andhra Pradesh, the directory has {MANDALS}")
    if u["states"] and len(u["states"]) != 36:
        r.add("soon", "out/units/states.json", f"{len(u['states'])} states and union territories, there are 36")
    for k, rows in u.items():
        f = f"out/units/{k}.json"
        for i, n in Counter(x.get("id") for x in rows).items():
            if n > 1:
                r.add("soon", f, "the same id twice")
        for n in (n for (p, e), n in Counter((x.get("parent"), label(x)) for x in rows).items() if n > 1 and e):
            r.add("small", f, "the same name twice under one parent")
        for x in rows:
            c, b = x.get("centre") or x.get("center"), x.get("bbox")
            if c and b and not (b[0] <= c[0] <= b[2] and b[1] <= c[1] <= b[3]):
                r.add("soon", f, "centre lies outside its own box")
            if "area_km2" in x and not (x["area_km2"] or 0) > 0:
                r.add("soon", f, "area is zero or missing")
            if not label(x):
                r.add("soon", f, "unit without a name")
    area = {x["id"]: x["area_km2"] for rows in u.values() for x in rows if x.get("id") and x.get("area_km2")}
    if ds and all(d["id"] in area for d in ds) and AP in area:
        s = sum(area[d["id"]] for d in ds)
        if abs(s / area[AP] - 1) > 0.01:
            r.add("soon", "out/units", f"district areas add up to {s:.0f} km2, the state has {area[AP]:.0f}")
    per, gaps = defaultdict(float), {m.get("parent") for m in ms if m["id"] not in area}       # city mandals can share one outline and have no area
    for m in ms:
        per[m.get("parent")] += area.get(m["id"], 0)
    for d in ds:
        if d["id"] not in gaps and per[d["id"]] and d["id"] in area and abs(per[d["id"]] / area[d["id"]] - 1) > 0.03:
            r.add("soon", "out/units", "mandal areas differ from the district area by more than 3 %")
    return u


def polygons(out: Path, name: str) -> dict:
    g = have(out, f"units/{name}.geojson")
    if not g:
        return {}
    import shapely
    from shapely.geometry import shape
    found = defaultdict(list)
    for i, f in enumerate(g["features"] if g.get("type") == "FeatureCollection" else [{"geometry": g, "properties": {}}]):
        if f.get("geometry"):
            found[(f.get("properties") or {}).get("id") or f.get("id") or f"#{i}"].append(shapely.make_valid(shape(f["geometry"])))
    return {k: shapely.union_all(v) for k, v in found.items()}


def borders(root: Path, out: Path, r: cc.Report) -> dict:
    """Only one outline of India may exist: that of the Survey of India."""
    import shapely
    from shapely.geometry import shape
    ref = next((p for p in (root / "rules/india_outline.geojson", root.parent / "atlas/rules/india_outline.geojson", cc.ROOT.parent / "atlas/rules/india_outline.geojson") if p.is_file()), None)
    official = shapely.union_all([shapely.make_valid(shape(f["geometry"])) for f in cc.read_json(ref)["features"]]) if ref else None
    if not ref:
        SKIPPED.append("official outline for comparison (private repository beside this one)")
    shapes = {n: polygons(out, n) for n in ("india", "states", "districts")}
    for n in ("india", "states"):
        if not shapes[n]:
            continue
        whole, f = shapely.union_all(list(shapes[n].values())), f"out/units/{n}.geojson"
        missing = sum(not whole.buffer(0.03).contains(shapely.Point(p)) for p in INSIDE)
        if missing:
            r.add("stop", f, "parts of India of the official outline are missing (test points)", missing)
        if official is not None:
            diff = whole.symmetric_difference(official)
            r.note(f"{n}: area that differs from the official outline", f"{100 * diff.area / official.area:.3f} %")
            thick = diff.buffer(-0.05)           # places where the line is more than about 11 km across from the official one
            if not thick.is_empty:
                r.add("stop", f, "leaves the official outline by more than about 11 km")
            elif not diff.buffer(-0.0125).is_empty:
                r.add("soon", f, "leaves the official outline by more than about 3 km (too much simplified, or another source)")
    for p in sorted(out.rglob("*.geojson")):
        rel = p.relative_to(root)
        for _, d in walk(cc.read_json(p)):
            props = d.get("properties")
            if isinstance(props, dict) and (str(props.get("admin_level")) == "2" or props.get("boundary") == "disputed" or props.get("disputed")):
                r.add("stop", rel, "feature with a country border tag")
    return shapes["districts"]


# ---- facts ---------------------------------------------------------------------------------------------------------
def facts(root: Path, out: Path, r: cc.Report, src: dict) -> list[tuple[str, str, dict]]:
    found = []
    for p in sorted(out.rglob("*.json")):
        rel = str(p.relative_to(root))
        for where, d in walk(cc.read_json(p)):
            if isinstance(d.get("name"), dict) or isinstance(d.get("text"), dict) or "today" in d or "future" in d:
                words(rel, d, r)
            if not is_fact(d):
                continue
            found.append((rel, where, d))
            v, note = d.get("value"), text_of(d.get("note")) + " " + str(d.get("method") or "")
            if later(d.get("as_of")) and d.get("kind") != "planned" and not FORECAST.search(note):
                r.add("soon", rel, "date in the future, but neither planned nor marked as a projection")
            if str(d.get("as_of", "9999"))[:4] < "1850":
                r.add("soon", rel, "impossible year")
            if d.get("kind") == "official" and re.search(r"\bour own|\bwe (?:estimate|calculate|assume)", note, re.I):
                r.add("soon", rel, "marked official, but the note says it is our own calculation")
            if d.get("kind") == "official" and re.search(r"worked out|\bsum of|calculated|divided by|interpolat|scaled|grouped", str(d.get("method") or ""), re.I):
                r.add("small", rel, "marked official, but the method is a calculation of ours: say so in the card, or use estimated")
            if d.get("kind") in {"official", "measured"} and PRESS_HOST.search(src.get(d["source"], {}).get("url", "")):
                r.add("soon", rel, "marked official or measured, but the source is a press report")
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                if re.search(r"%|percent", str(d.get("unit")), re.I) and (v > 100 or v < 0) and not OVER_100.search(d["key"]):
                    r.add("soon", rel, f"percentage outside 0 to 100 ({d['key']})")
                if v < 0 and SUM_UNITS.match(str(d.get("unit", ""))):
                    r.add("soon", rel, f"negative count ({d['key']})")
                if v == 0:
                    r.add("small", rel, "value is exactly 0: real zero or missing?")
            elif v in ("", None):
                r.add("soon", rel, "fact without a value")
    return found


def words(rel: str, d: dict, r: cc.Report) -> None:
    for k in ("name", "text", "today", "future"):
        t = d.get(k)
        if not isinstance(t, dict):
            continue
        en, te = str(t.get("en") or ""), str(t.get("te") or "")
        if PARTY.search(en):
            r.add("soon", rel, "names a political party: allowed only inside a quoted title")
        if k != "name" and PRAISE.search(en):
            r.add("small", rel, "word of praise or blame")
        if te and not TE.search(te) and re.search(r"[A-Za-z]{4}", te):
            r.add("small", rel, "Telugu field without Telugu letters")
        if TE.search(en):
            r.add("small", rel, "English field with Telugu letters")
        if re.search(r"\b(?:TODO|FIXME|lorem|undefined|NaN|\[object)\b", en + te):
            r.add("soon", rel, "left-over placeholder text")
        if cc.BORDER_NAMES.search(en):
            r.add("stop", rel, "a name contradicts the official outline")


def sums(root: Path, out: Path, r: cc.Report, u: dict) -> None:
    metrics = {m["key"]: m for m in have(out, "stats/metrics.json") or []}
    table = {}
    for level in ("state", "district", "mandal"):
        d = have(out, f"stats/matrix/{level}.json")
        if d:
            try:
                table[level] = cc.matrix(d)
            except ValueError as e:
                r.add("stop", f"out/stats/matrix/{level}.json", str(e))
    known = {x["id"] for rows in u.values() for x in rows if "id" in x}
    parent = {m["id"]: m.get("parent") for m in u["mandals"]}
    for f in (out / "stats/unit/mandal").glob("*.json") if not parent else ():       # the unit list is not there yet
        d = cc.read_json(f); parent[d["id"]] = d.get("parent")
    ds = {d["id"] for d in u["districts"] if d.get("parent", AP) == AP}
    for level, t in table.items():
        f = f"out/stats/matrix/{level}.json"
        for key, col in t.items():
            if key not in metrics:
                r.add("soon", f, f"metric {key} is not in metrics.json")
            if any(x.startswith(("d:" if level == "district" else "m:" if level == "mandal" else "s:")) for x in known) and (n := len(set(col) - known)):
                r.add("soon", f, "values for units that do not exist", n)
            unit = str(metrics.get(key, {}).get("unit", ""))
            vals = [v for v in col.values() if v is not None]
            if re.search(r"%|percent", unit, re.I) and not OVER_100.search(key) and any(v > 100 or v < 0 for v in vals):
                r.add("soon", f, f"percentage outside 0 to 100 ({key})")
            if len(vals) >= 10 and len(set(vals)) == 1:
                r.add("soon", f, f"all units have the same value ({key})")
            if not vals:
                r.add("small", f, f"column without any value ({key})")
    # state totals: from the state matrix or from the facts of the state
    state = {k: c.get(AP) for k, c in table.get("state", {}).items()}
    own = cc.read_json(out / "stats/unit/state/28.json") or {}
    year = {}
    for x in own.get("facts", []):
        if isinstance(x.get("value"), (int, float)):
            state.setdefault(x["key"], x["value"]); year[x["key"]] = x.get("as_of")
    done = 0
    for key, col in table.get("district", {}).items():
        unit = str(metrics.get(key, {}).get("unit", ""))
        if not SUM_UNITS.match(unit) or NO_SUM.search(key):
            continue
        part = {k: v for k, v in col.items() if not ds or k in ds}
        total, s, full = state.get(key), sum(v for v in part.values() if v is not None), None not in part.values() and len(part) == DISTRICTS
        if total:
            done += 1
            if (full and abs(s / total - 1) > 0.005) or s > total * 1.005:
                r.add("soon", "out/stats", f"{key}: districts add up to {s:.10g}, the state has {total:.10g}")
        below = defaultdict(float); gaps = Counter()
        for m, v in table.get("mandal", {}).get(key, {}).items():
            below[parent.get(m)] += v or 0; gaps[parent.get(m)] += v is None
        for d, v in part.items():
            if v and d in below:
                done += 1
                if (not gaps[d] and abs(below[d] / v - 1) > 0.02) or below[d] > v * 1.02:
                    note = next((x.get("note", {}).get("en", "") for x in (cc.read_json(out / f"stats/unit/district/{d[2:]}.json") or {}).get("facts", []) if x.get("key") == key), "")
                    told = f"add up to {below[d]:.0f}." in note.replace(",", "")  # the card says so itself, with the right sum
                    r.add("small" if told else "soon", "out/stats", f"{key}: mandals add up to {'more' if below[d] > v else 'less'} than their district")
    r.note("sums compared", done)
    # matrix and card must show the same number
    for level, t in table.items():
        for f in sorted((out / f"stats/unit/{level}").glob("*.json")):
            card = cc.read_json(f)
            for x in card.get("facts", []) if isinstance(card, dict) else []:
                v = t.get(x["key"], {}).get(card.get("id"))
                same = metrics.get(x["key"], {}).get("as_of") == x.get("as_of")
                if v is not None and same and isinstance(x["value"], (int, float)) and abs(v - x["value"]) > 0.006 * max(1, abs(v)):
                    r.add("soon", f"out/stats/unit/{level}", f"card and map show different values ({x['key']})")


# ---- projects ------------------------------------------------------------------------------------------------------
STOP_WORDS = set("the of and in at for project phase works work limited ltd pvt private india andhra pradesh ap new construction development plant unit company".split())


def bare(name: str) -> str:
    return " ".join(w for w in re.sub(r"[^a-z0-9 ]+", " ", name.lower()).split() if w not in STOP_WORDS)


def months(a: str, b: str) -> int:
    f = lambda d: int(d[:4]) * 12 + (int(d[5:7]) if len(d) >= 7 else 12)
    return f(b) - f(a)


def projects(root: Path, out: Path, r: cc.Report, src: dict, shapes: dict, u: dict) -> None:
    index = have(out, "projects/index.json")
    if index is None:
        return
    index = rows_of(index); f = "out/projects/index.json"
    centre = {d["id"]: d.get("centre") for d in u["districts"]}
    known = {x["id"] for rows in u.values() for x in rows if "id" in x}
    r.note("projects", dict(Counter(p.get("status") for p in index)))
    items = {}
    for p in sorted((out / "projects/item").glob("*.json")):
        d = cc.read_json(p); items[d.get("id")] = d
        if d.get("id") != f"p:{p.stem}":
            r.add("small", f"out/projects/item/{p.name}", "file name and id differ")
    r.note("projects with a full page", len(items))
    ids = Counter(p.get("id") for p in index)
    if any(n > 1 for n in ids.values()):
        r.add("soon", f, "the same id twice", sum(n > 1 for n in ids.values()))
    if n := len(set(items) - set(ids)):
        r.add("soon", f, "full pages that are not in the list", n)
    if items and (n := len(set(ids) - set(items))):
        r.add("small", f, "entries without a full page", n)
    doubles(index, f, r)
    for p in index + (rows_of(cc.read_json(out / "projects/india.json")) if (out / "projects/india.json").is_file() else []):
        where = f
        name = text_of(p.get("name"))
        if re.search(r"zoji", name, re.I) and p.get("id") in ids:
            r.add("stop", where, "the tunnel with the wrong state tag is listed under Andhra Pradesh")
        position(p, where, r, shapes, centre, known)
        s, pc = p.get("status"), p.get("percent")
        if pc is not None and not 0 <= pc <= 100:
            r.add("soon", where, "progress outside 0 to 100 %")
        if s in {"announced", "approved"} and (pc or 0) > 5:
            r.add("soon", where, "only announced or approved, but with physical progress")
        if s == "operating" and pc is not None and pc < 95:
            r.add("soon", where, "operating with less than 95 % progress")
        if s in {"operating", "cancelled"} and p.get("late_months"):
            r.add("small", where, "finished or cancelled project is counted as late")
        q = items.get(p.get("id"))
        if q:
            for k in ("status", "position", "district", "confidence", "kind"):
                if k in p and q.get(k) is not None and p[k] != q[k]:
                    r.add("soon", where, f"list and full page differ ({k})")
            newest = max((x for x in q.get("progress") or []), key=lambda x: x["date"], default=None)
            if newest and pc is not None and abs(newest["percent"] - pc) > 0.05:
                r.add("soon", where, "progress in the list is not the newest one of the full page")
    for i, q in items.items():
        full(q, f"out/projects/item/{str(i)[2:]}.json", r, src)


COUNT = re.compile(r"\d+|\b(?:i{1,3}|iv|vi{0,3}|ix|x|[a-e]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|high|low|north|south|east|west|left|right)\b")


def doubles(index: list[dict], f: str, r: cc.Report) -> None:
    by = defaultdict(list)
    for p in index:
        n = bare(str((p.get("name") or {}).get("en", "")))
        if n:
            by[p.get("district")].append((n, p))
    for rows in by.values():
        for i, (a, p) in enumerate(rows):
            for b, q in rows[i + 1:]:
                near = p.get("at") and q.get("at") and km(p["at"], q["at"]) < 1
                digits = COUNT.findall(a) == COUNT.findall(b)       # package 3 and package 4, phase I and phase II are two projects
                like = difflib.SequenceMatcher(None, a, b).ratio() if digits and abs(len(a) - len(b)) < 25 else 0
                if a == b and (p.get("crore") == q.get("crore") or near):
                    r.add("soon", f, "the same project twice (same name, same amount or place)")
                elif like > 0.9 or (near and like > 0.7):
                    r.add("small", f, "perhaps the same project twice (similar name in one district)")


def position(p: dict, f: str, r: cc.Report, shapes: dict, centre: dict, known: set) -> None:
    at, pos, d = p.get("at"), p.get("position"), p.get("district")
    if d and any(x.startswith("d:") for x in known) and d not in known:
        r.add("soon", f, "district does not exist in the unit list")
    if pos == "district" and at and at != centre.get(d):
        r.add("small", f, "position is only the district, but a point is given")
    if pos in {"exact", "approximate"} and not at:
        r.add("soon", f, "position is promised, but no point is given")
    if not at:
        return
    if not (68 <= at[0] <= 98 and 6 <= at[1] <= 38):
        r.add("soon", f, "point outside India (longitude and latitude changed?)")
        return
    if pos == "exact" and centre.get(d) and km(at, centre[d]) < 0.05:
        r.add("soon", f, "marked exact, but it is the centre of the district")
    if pos == "exact" and min(len(str(x).split(".")[-1]) for x in at) < 3:
        r.add("small", f, "marked exact with fewer than three decimals")
    if d in shapes:
        import shapely
        if shapes[d].distance(shapely.Point(at)) > (0.05 if p.get("kind") in {"port", "road", "rail", "canal"} else 0.02):
            r.add("soon", f, "point lies more than 2 km outside its district")


# Findings looked up in the paper itself and kept, with the reason. The figures are part of the entry: if one of them changes, the finding comes back.
KEPT = {
    ("p:thimmapuram-gurajanapalli-road", "more spent than the highest cost given", 481.36, 432.91): "MoSPI flash report October 2026, page 37, row 3 prints original cost 350.61, revised cost 432.91 and spent 481.36 crore: the paper itself says so.",
}


def full(q: dict, f: str, r: cc.Report, src: dict) -> None:
    if later(q.get("status_as_of")):
        r.add("soon", f, "status is dated in the future")
    pr = sorted(q.get("progress") or [], key=lambda x: x["date"])
    if q.get("status_as_of") and months(q["status_as_of"], TODAY) > 18:
        r.add("small", f, "status is older than 18 months: does the card say so?")
    if pr and pr[-1]["percent"] >= 100 and q.get("status") not in {"operating", "partly_operating"}:
        r.add("small", f, "100 % done, but the status is not operating: read the source again")
    if any(later(x["date"]) for x in pr):
        r.add("soon", f, "progress is dated in the future")
    drops = [(a, b) for a, b in zip(pr, pr[1:]) if a["source"].split("-")[0] == b["source"].split("-")[0] and b["percent"] < a["percent"] - 5 and text_of(a.get("what")) == text_of(b.get("what"))]
    if drops:
        r.add("small", f, "progress falls by more than 5 points in one source: new count or reading error?", len(drops))
    money = [m for m in q.get("money") or [] if m.get("what") != "spent"]
    if money and max(m["crore"] for m in money) >= 9.5 * min(m["crore"] for m in money):
        r.add("soon", f, "cost differs by a factor of ten between sources (crore, lakh crore or million?)")
    spent = max((m["crore"] for m in q.get("money") or [] if m.get("what") == "spent"), default=0)
    if money and spent > 1.05 * (top := max(m["crore"] for m in money)) and (q.get("id"), "more spent than the highest cost given", spent, top) not in KEPT:
        r.add("soon", f, "more spent than the highest cost given")
    if any(later(m.get("as_of")) for m in q.get("money") or []):
        r.add("soon", f, "amount is dated in the future")
    for t in q.get("timeline") or []:
        if later(t["date"]) and t["type"] not in {"target", "announced", "delayed", "other"}:
            r.add("soon", f, f"timeline: '{t['type']}' in the future")
    if q.get("status") == "operating" and later((q.get("target") or {}).get("date")):
        r.add("small", f, "operating, but the target date is still ahead: only partly operating?")
    if q.get("confidence") == "high":
        used = {d["source"] for _, d in walk(q) if isinstance(d.get("source"), str)}
        if used and all(PRESS_HOST.search(src.get(s, {}).get("url", "")) for s in used):
            r.add("soon", f, "confidence is high, but all sources are press or encyclopaedia")
    if q.get("future") and not q["future"].get("source"):
        r.add("soon", f, "planned future without a source")
    t, late = q.get("target") or {}, q.get("late_months")
    base = t.get("first_target") or t.get("date")
    if late is not None and base and q.get("status") not in {"operating", "cancelled"}:
        until = [t.get("date"), TODAY, q.get("status_as_of"), *(x["date"] for x in pr)]        # any honest way to count is accepted
        if all(abs(months(base, x) - late) > 3 for x in until if x):
            r.add("soon", f, "months of delay do not follow from the dates")
    if re.search(r"\bgrounded\b", text_of(q.get("today")), re.I) and not re.search(r"state (?:says|counts|calls|report|government)|state(?:'s|’s) (?:own |project |status )*(?:word|report|list)", text_of(q.get("today")), re.I):
        r.add("small", f, "uses the state's word 'grounded' without saying whose word it is")


def problems(out: Path, r: cc.Report, u: dict) -> None:
    data = have(out, "problems/index.json")
    known = {x["id"] for rows in u.values() for x in rows if "id" in x}
    for p in rows_of(data) if data else []:
        f = "out/problems/index.json"
        if any(a not in known and a[:2] in {x[:2] for x in known} for a in p.get("area") or []):
            r.add("soon", f, "area with a unit that does not exist")
        if not p.get("area") and not p.get("shape") and not p.get("at"):
            r.add("small", f, "problem without an area")
        if not p.get("rule"):
            r.add("small", f, "level without the rule behind it")
        if later(p.get("since")):
            r.add("soon", f, "problem begins in the future")


def source_list(root: Path, r: cc.Report, src: dict) -> None:
    with (root / "sources.csv").open(encoding="utf-8") as f:
        ids = Counter(m.group(1) for line in f if (m := re.match(r"(src:[a-z0-9-]+),", line)))
    if d := sum(n > 1 for n in ids.values()):
        r.add("soon", "sources.csv", "the same source id twice", d)
    for s in src.values():
        if None in s or any(v is None for v in s.values()):
            r.add("soon", "sources.csv", "line with a wrong number of columns")
            continue
        if not re.match(r"https?://", s["url"]):
            r.add("soon", "sources.csv", "source without an address")
        if s["publish"] not in {"data", "figures", "no"}:
            r.add("soon", "sources.csv", "publish is not data, figures or no")
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", s["retrieved_at"]) or later(s["retrieved_at"]):
            r.add("small", "sources.csv", "date of reading is missing or in the future")
    cat = have(root / "out", "catalog.json")
    for c in (cat or {}).get("files", []):
        if not str(c.get("attribution", "")).strip():
            r.add("soon", "out/catalog.json", "layer without attribution")
        if n := sum(s not in src for s in c.get("sources", [])):
            r.add("soon", "out/catalog.json", "layer with an unknown source", n)
        if not c["path"].startswith(("tiles/", "live/")) and not any((root / "out" / x).exists() for x in (c["path"], re.sub(r"^data/", "", c["path"]))) and not re.search(r"[*{]|^https?:", c["path"]):
            r.add("soon", "out/catalog.json", "layer whose file does not exist")


def run(root: Path, r: cc.Report) -> list:
    out, src = root / "out", cc.sources(root)
    SKIPPED.clear()
    source_list(root, r, src)
    u = units(out, r)
    shapes = borders(root, out, r)
    found = facts(root, out, r, src)
    forbidden(root, out, r)
    r.note("facts read", len(found)); r.note("kinds of facts", dict(Counter(d.get("kind") for _, _, d in found)))
    sums(root, out, r, u); projects(root, out, r, src, shapes, u); problems(out, r, u)
    if SKIPPED:
        r.note("not there yet, so not tested", ", ".join(dict.fromkeys(SKIPPED)))
    return found


def show(root: Path, n: int, seed: int, flagship: bool) -> None:
    """A reading list for the person or program that opens the sources again."""
    src, out, rows = cc.sources(root), root / "out", []
    for p in sorted(out.rglob("*.json")):
        d = cc.read_json(p); rel = p.relative_to(root).as_posix()
        if flagship and "projects/item/" in rel and d.get("confidence") == "high" and d.get("today"):
            rows += [(rel, "status", d["status"], d["status_as_of"], text_of(d["name"]), s) for s in sorted({x["source"] for _, x in walk(d) if isinstance(x.get("source"), str)})]
        elif not flagship:
            rows += [(rel, x["key"], f"{x['value']} {x['unit']}", x["as_of"], f"{x['kind']}; {text_of((d if isinstance(d, dict) else {}).get('name'))}", x["source"]) for _, x in walk(d) if is_fact(x)]
            if "projects/item/" in rel:
                rows += [(rel, "money " + m["what"], f"{m['crore']} crore", m["as_of"], text_of(d["name"]), m["source"]) for m in d.get("money") or []]
                rows += [(rel, "progress", f"{m['percent']} %", m["date"], text_of(d["name"]), m["source"]) for m in d.get("progress") or []]
    if not flagship:
        # Every folder gets its share, or thousands of census numbers would crowd out the projects.
        by = defaultdict(list)
        for x in rows:
            by["/".join(x[0].split("/")[:4]) if "/unit/" in x[0] else "/".join(x[0].split("/")[:3])].append(x)
        rnd, pick = random.Random(seed), []
        for v in by.values():
            rnd.shuffle(v)
        while len(pick) < min(n, len(rows)):
            pick += [v.pop() for v in by.values() if v]
        rows = pick[:n]
    for i, (rel, key, value, date, what, s) in enumerate(rows, 1):
        print(f"{i:3}. {rel} | {what} | {key} = {value} | {date} | {s} {src.get(s, {}).get('url', 'UNKNOWN SOURCE')}")
    print(len(rows), "lines")


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--root", type=Path, default=cc.ROOT); a.add_argument("--out"); a.add_argument("--sample", type=int); a.add_argument("--seed", type=int, default=1)
    a.add_argument("--flagship", action="store_true"); a.add_argument("--fail-on", default="stop")
    o = a.parse_args()
    if o.sample or o.flagship:
        show(o.root.resolve(), o.sample or 0, o.seed, o.flagship); sys.exit(0)
    rep = cc.Report("facts"); run(o.root.resolve(), rep); sys.exit(rep.finish(o.out, o.fail_on))
