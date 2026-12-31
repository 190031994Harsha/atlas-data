"""Checks the hand-written files of the towns and writes what the app reads. Format: README.md beside this file.

    python pipelines/towns/cities/build.py --roads FOLDER [slug ...]     --roads: the `<slug>.roads.json` of dossier.py; without it a ride keeps its line of the last build
    python pipelines/towns/cities/build.py --check slug                  only checks, writes nothing
    python pipelines/towns/cities/build.py --draft --roads FOLDER slug   the same for the writer, before somebody else has checked it
    python pipelines/towns/cities/build.py --join --roads FOLDER         all towns, and the files they share: search, fixes.json, sources.csv. Again after every build of out/search
A place, quarter or fact counts only with `by` and a different `checked_by` in the towns of the second wave (all but FIRST); what lacks them is left out and counted, never published.
A point inside or at the edge of a protected area is taken out silently and only counted in total (guard.py).
A town with a finding is not written; the others are. A name that no map may show is reported only by its place in the list.
"""
import argparse, csv, heapq, io, json, math, re, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from pipelines.base.fold import fold  # noqa: E402
from pipelines.common.no_label import NoLabel  # noqa: E402
from tools.check_common import Labels  # noqa: E402
from pipelines.towns.cities.guard import Guard, ROAD  # noqa: E402

OUT = ROOT / "out"
KINDS = {"rail", "bus", "road", "circle", "worship", "sight", "water", "park", "stadium", "learn", "health", "office", "market", "hall", "work"}
TELUGU = re.compile("[\u0c00-\u0c7f]")
PRAISE = re.compile(r"\b(famous|renowned|iconic|beautiful|stunning|magnificent|best|finest|world-class|bustling|vibrant|must-see|must-visit|popular)\b", re.I)
LAYERS = ("projects", "projects-capital", "problems", "base-names", "base-places", "towns-buildings")
FIRST = {"visakhapatnam", "vijayawada", "guntur", "nellore", "kurnool", "rajamahendravaram", "tirupati", "kakinada", "kadapa", "anantapur", "eluru", "ongole", "vizianagaram", "machilipatnam", "srikakulam", "chittoor",
         "mangalagiri-tadepalli", "amaravati", "nandyal", "tenali", "proddatur", "adoni", "hindupur", "bhimavaram", "madanapalle", "guntakal", "puttaparthi"}   # the first wave: longer, checked town by town
rules, labels = NoLabel(), Labels()
ANY_CASE = [re.compile(x.replace('(?i)', ''), re.I) for g in labels.rules['groups'] for x in g.get('name_regex', [])]   # the map writes names in every case
read = lambda p: json.loads(p.read_text("utf-8"))  # noqa: E731
dump = lambda p, x: (p.parent.mkdir(parents=True, exist_ok=True), p.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")), "utf-8"))  # noqa: E731


def metres(a, b):
    k = math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot((a[0] - b[0]) * k, a[1] - b[1]) * 111195


class Streets:
    """Shortest way along the streets, wide ones preferred."""
    COST = [1.0, 1.0, 1.05, 1.15, 1.4, 1.7, 1.8]

    def __init__(self, ways):
        self.at, self.next, self.name = {}, defaultdict(list), {}
        for w in ways:
            for n, p in zip(w["n"], w["l"]): self.at[n] = p
            for a, b in zip(w["n"], w["n"][1:]):
                self.name[a, b] = self.name[b, a] = w['name'] or w['ref'] or '(no name)'
                d = metres(self.at[a], self.at[b]) * self.COST[w["w"]]
                self.next[a].append((b, d))
                self.next[b].append((a, d * (1.6 if w["one"] else 1)))   # a camera may go against a one-way street, but rather not

    def near(self, p):
        n = min(self.at, key=lambda n: metres(self.at[n], p))
        return n, metres(self.at[n], p)

    def way(self, a, b):
        best, came, heap = {a: 0}, {}, [(0, a)]
        while heap:
            d, n = heapq.heappop(heap)
            if n == b: break
            if d > best[n]: continue
            for m, c in self.next[n]:
                if d + c < best.get(m, 1e12): best[m] = d + c; came[m] = n; heapq.heappush(heap, (d + c, m))
        if b not in best: return None
        out = [b]
        while out[-1] != a: out.append(came[out[-1]])
        return out[::-1]


def thin(line, tolerance=2.5):
    """Douglas-Peucker, in metres."""
    if len(line) < 3: return line
    a, b, k = line[0], line[-1], math.cos(math.radians(line[0][1]))
    bx, by = (b[0] - a[0]) * k, b[1] - a[1]
    n, far, at = math.hypot(bx, by), -1, 0
    for i, p in enumerate(line[1:-1], 1):
        px, py = (p[0] - a[0]) * k, p[1] - a[1]
        d = abs(px * by - py * bx) / n if n else math.hypot(px, py)
        if d > far: far, at = d, i
    return [a, b] if far * 111195 < tolerance else thin(line[: at + 1], tolerance)[:-1] + thin(line[at:], tolerance)


def ride(town, slug, roads, old, bad):
    r = town.get("ride")
    if not r: return bad.append("ride: missing") if slug in FIRST else None
    file = roads and roads / f"{slug}.roads.json"
    if not file or not file.exists():
        if not old.get("ride"): bad.append("ride: needs --roads")
        return old.get("ride")
    s, stops = Streets(read(file)), []
    for i, p in enumerate(r["via"]):
        n, off = s.near(p)
        if off > 60: bad.append(f"ride: point {i} is {off:.0f} m from the next street, which is at {s.at[n]}")
        stops.append(n)
    nodes = []
    for a, b in zip(stops, stops[1:]):
        part = s.way(a, b)
        if not part: return bad.append("ride: no way between two points")
        nodes += part[1 if nodes else 0:]
    line = [s.at[n] for n in nodes]
    direct = sum(metres(a, b) for a, b in zip(r["via"], r["via"][1:]))
    long = sum(metres(a, b) for a, b in zip(line, line[1:]))
    ways = [s.name[a, b] for a, b in zip(nodes, nodes[1:])]
    print(f'    ride: {long:.0f} m along', ' > '.join(n for i, n in enumerate(ways) if not i or ways[i - 1] != n))
    if not (1200 if slug in FIRST else 700) <= long <= 4500: bad.append(f"ride: {long:.0f} m, wanted 1,200 to 4,500 (60 seconds)")
    if long > direct * 1.8: bad.append(f"ride: the way found is {long / direct:.1f} times the direct one; set more points")
    say = []
    for i, c in enumerate(r.get("say", [])):
        d, best = 0, (1e9, 0)
        for a, b in zip(line, line[1:]):
            step = metres(a, b)
            for t in (0, .25, .5, .75, 1): best = min(best, (metres((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), c["at"]), d + step * t))
            d += step
        if best[0] > 400: bad.append(f"ride: what is said at {i} lies {best[0]:.0f} m from the way")
        say.append({"m": round(best[1]), "at": c["at"], "en": c["en"], **({"te": c["te"]} if c.get("te") else {})})
    if not (5 if slug in FIRST else 3) <= len(say) <= 10: bad.append(f"ride: {len(say)} captions, wanted 5 to 10, in a small town at least 3")
    say.sort(key=lambda c: c["m"])
    for a, b in zip(say, say[1:]):
        if (b["m"] - a["m"]) / long * 60 < 3.5: bad.append(f"ride: only {(b['m'] - a['m']) / long * 60:.1f} s between '{a['en']}' and '{b['en']}'; 4 s are needed to read")
    return {"line": [[round(a, 6), round(b, 6)] for a, b in thin(line)], "metres": round(long), "say": say}


def texts(node, path=""):
    if isinstance(node, dict):
        for k, v in node.items():
            if k not in ("mistakes", "url"): yield from texts(v, f"{path}/{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node): yield from texts(v, f"{path}/{i}")
    elif isinstance(node, str): yield path, node


def check(slug, town, body, known, projects, sources, bad):
    if set(town) - {"places", "quarters", "tall", "facts", "projects", "tour", "ride", "read", "pages", "mistakes", "note"}: bad.append("unknown part: " + ", ".join(set(town) - {"places", "quarters", "tall", "facts", "projects", "tour", "ride", "read", "pages", "mistakes", "note"}))
    w, s, e, n = body["bbox"]
    wide = lambda p, r=.06: w - r <= p[0] <= e + r and s - r <= p[1] <= n + r  # noqa: E731
    for path, text in texts(town):
        if labels.hit(text) or not rules.name_ok(text) or not path.endswith('/url') and any(x.search(text) for x in ANY_CASE): bad.append(f"{path}: not allowed on a map, take it out")   # never print the name
        if re.search(r"/(by|checked_by)$", path) and not re.fullmatch(r"[a-z0-9-]{1,24}", text): bad.append(f"{path}: the name of a helper, small letters")
        if TELUGU.search(text) and path.endswith("/en"): bad.append(f"{path}: Telugu in an English field")
        if path.endswith("/te") and text and not TELUGU.search(text): bad.append(f"{path}: no Telugu letter")
        if re.search(r"(?<!\d)[6-9]\d{9}(?!\d)|@\w", text) and not re.search(r"/(id|spot|url)$", path): bad.append(f"{path}: telephone number or address?")
        if path.endswith("/en") and re.search("^/(tour|facts)/", path):
            if PRAISE.search(text): bad.append(f"{path}: word of praise: {PRAISE.search(text)[0]}")
    pages = town.get("pages", [])
    for i, p in enumerate(pages):
        if not all(p.get(k) for k in ("title", "publisher", "url", "opened")): bad.append(f"pages/{i}: title, publisher, url, opened")
        elif not p["url"].startswith("https://") and not p["url"].startswith("http://"): bad.append(f"pages/{i}: address")
    def page(x, where):  # noqa: E306
        if isinstance(x, int) and 0 <= x < len(pages) or isinstance(x, str) and x in sources: return
        bad.append(f"{where}: page {x!r} is not known")
    seen = set()
    for i, p in enumerate(town.get("places", [])):
        where = f"places/{i}"
        if p["id"] in seen: bad.append(f"{where}: twice")
        seen.add(p["id"])
        if not re.fullmatch(r"o:[nwr]\d+|ov:[0-9a-f-]{36}|wd:Q\d+|l:[a-z0-9-]+|c:" + slug + r"-[a-z0-9-]+", p["id"]): bad.append(f"{where}: id")
        if p.get("k") not in KINDS: bad.append(f"{where}: kind {p.get('k')}")
        if not p.get("en") or not wide(p["at"]): bad.append(f"{where}: name or place")
        if p["id"].startswith("c:") and "page" not in p: bad.append(f"{where}: an own place needs a page")
        if "about" in p:
            if len(p["about"].get("en", "")) > 170: bad.append(f"{where}: about is too long")
            if "page" not in p: bad.append(f"{where}: about without a page")
        if "page" in p: page(p["page"], where)
        if p["id"] in known and metres(known[p["id"]], p["at"]) > 250: bad.append(f"{where}: {metres(known[p['id']], p['at']):.0f} m from the place of the map")
    least, most = (12, 40) if slug in FIRST else (1, 20)   # three certain places make a town finished; fewer are shown as well, true is better than many
    if not least <= len(seen) <= most: bad.append(f"places: {len(seen)}, wanted {least} to {most} (checked ones)")
    if slug in FIRST and not any(p["k"] in ("rail", "bus") for p in town.get("places", [])): bad.append("places: neither station nor bus stand")
    for i, q in enumerate(town.get("quarters", [])):
        if not q.get("en") or not wide(q["at"]): bad.append(f"quarters/{i}: name or place")
    for i, t in enumerate(town.get("tall", [])):
        if not t.get("en") or not (t.get("floors") or t.get("height")) or not all(wide(a) for a in t["at"]): bad.append(f"tall/{i}: name, floors or height, place")
        if t.get("measured"):
            if not t.get("height") or "page" in t: bad.append(f"tall/{i}: measured means height and no page")
        elif "page" not in t or not t.get("as_of"): bad.append(f"tall/{i}: page and as_of")
        else: page(t["page"], f"tall/{i}")
    if len(town.get("facts", [])) > 6: bad.append("facts: at most 6")
    for i, f in enumerate(town.get("facts", [])):
        if not f.get("en") or not f.get("te") or not f.get("as_of") or f.get("kind") not in ("official", "reported", "measured", "estimated"): bad.append(f"facts/{i}: en, te, as_of, kind")
        elif numbers(f["en"]) != numbers(f["te"]): bad.append(f"facts/{i}: the two languages give different numbers")
        page(f.get("page"), f"facts/{i}")
    for x in town.get("projects", []):
        if x not in projects: bad.append(f"projects: {x} is not in our data")
    steps = town.get("tour", [])
    if len(steps) != 6 if slug in FIRST else len(steps) not in (0, 4, 5, 6): bad.append(f"tour: {len(steps)} stops, wanted {'6' if slug in FIRST else 'none, 4 or 5'}")
    for i, t in enumerate(steps):
        for lang in ("en", "te"):
            a, b = t["title"].get(lang), t["text"].get(lang)
            if not a or not b: bad.append(f"tour/{i}: {lang} is missing"); continue
            if len(b) > 230: bad.append(f"tour/{i}: {lang} has {len(b)} characters, at most 230")
        if numbers(t["text"].get("en", "")) != numbers(t["text"].get("te", "")): bad.append(f"tour/{i}: the two languages give different numbers")
        if not t.get("pages"): bad.append(f"tour/{i}: pages")
        for p in t.get("pages", []): page(p, f"tour/{i}")
        if not (12 <= t["zoom"] <= 18.8 and 0 <= t["pitch"] <= 70 and wide(t["at"], .3)): bad.append(f"tour/{i}: view")


def only_checked(slug, town, guard, left, draft=False):
    """Takes out what no second helper has looked at, and what the guard refuses. `left` counts, without saying what."""
    out = dict(town)
    for part in ("places", "quarters", "facts"):
        rows = town.get(part, [])
        if slug not in FIRST:
            good = [x for x in rows if x.get("by") and (draft or x.get("checked_by") and x["by"] != x["checked_by"])]
            left["unchecked"] += len(rows) - len(good); rows = good
        if part != "facts":
            good = [x for x in rows if not guard.refused(*x["at"])]
            left["guard"] += len(rows) - len(good); rows = good
        out[part] = rows
    lost = {x["id"] for x in town.get("places", [])} - {x["id"] for x in out["places"]}
    whole = lambda x: x.get("by") and (draft or x.get("checked_by") and x["by"] != x["checked_by"])  # noqa: E731
    if slug not in FIRST:
        # Tour and ride carry the two names once, for the whole of it.
        for part in ("tour", "ride"):
            v = town.get(part)
            if v and not (town.get("read", {}).get(part) and whole(town["read"][part])): left["unchecked"] += 1; out[part] = [] if part == "tour" else None
    if out.get("tour") and (any(guard.refused(*t["at"]) for t in out["tour"]) or any(t.get("spot") in lost for t in out["tour"])): left["guard"] += 1; out["tour"] = []
    r = out.get("ride")
    if r and (any(guard.refused(*p, ROAD) for p in r["via"]) or any(guard.refused(*c["at"]) for c in r.get("say", []))): left["guard"] += 1; out["ride"] = None
    if "tall" in town: out["tall"] = [t for t in town["tall"] if not any(guard.refused(*a) for a in t["at"])]
    return out


TIMES = {"million": 10, "billion": 10_000, "lakh": 1, "crore": 100, "లక్షల": 1, "లక్ష": 1, "కోట్ల": 100, "కోటి": 100}  # in lakh: 4.82 million and 48.2 లక్షల are one number


def numbers(text):
    """The figures of a text; with a word for a large number behind it the figure is counted in lakh, so both ways of counting agree."""
    return sorted(f"{float(n) * TIMES[w]:.6g} lakh" if w else n for n, w in re.findall(r"(\d+(?:[.,]\d+)*)(?:\s+(" + "|".join(TIMES) + "))?", text.replace(",", "")))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("slugs", nargs="*"); a.add_argument("--roads", type=Path); a.add_argument("--check", action="store_true"); a.add_argument("--join", action="store_true")
    a.add_argument("--draft", action="store_true", help="for the writer: like --check, and rows that nobody has checked yet count")
    o = a.parse_args(); o.check |= o.draft
    codes = read(HERE / "towns.json")
    with (ROOT / "sources.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))[1:]
    sources = {r[0]: r for r in rows}
    projects = {p["id"]: p for p in read(OUT / "projects/index.json")}
    known = {}
    for f in (OUT / "search").glob("*.json"):
        if f.name != "fold_test.json":
            for r in read(f).get("rows", []):
                if len(r) > 4 and isinstance(r[3], (int, float)): known[r[0]] = (r[3], r[4])
    guard, left = Guard(), {"unchecked": 0, "guard": 0}
    failed, made, line = 0, [], None
    heights = {**read(HERE / "heights.json"), **(read(HERE / "heights-b.json") if (HERE / "heights-b.json").exists() else {})}
    for slug, tid in codes.items():
        src = HERE / f"{slug}.json"
        if o.slugs and slug not in o.slugs or not src.exists(): continue
        bad, body, target = [], read(OUT / f"towns/{tid[2:]}.json"), OUT / f"cities/{tid[2:]}.json"
        try:
            town, line = only_checked(slug, read(src), guard, left, o.draft), None
            old = read(target) if target.exists() else {}
            check(slug, town, body, {k: v for k, v in known.items() if not k.startswith("c:")}, projects, sources, bad)
            line = ride(town, slug, o.roads, old, bad)
            if line and (n := sum(guard.refused(*p, ROAD) for p in line["line"])):
                if slug in FIRST: bad.append("ride: the way passes a place it must not pass; set other points")
                else: left["guard"] += 1; line = None
        except (KeyError, TypeError, ValueError, IndexError) as e:
            bad.append(f"form: {type(e).__name__} {e}")
        print(f"{slug}: {'fine' if not bad else str(len(bad)) + ' findings'}")
        for b in bad: print("   ", b)
        if bad: failed += 1; continue
        if o.check: continue
        high = heights.get(slug)   # heights.py; the camera needs them until the map knows the land
        line = line and {**line, **({"h": high} if high else {})}
        cite = lambda x: x if isinstance(x, int) else {"src": x}  # noqa: E731
        clean = lambda d, *keys: {k: d[k] for k in keys if d.get(k) not in (None, "", {})}  # noqa: E731
        dump(target, {
            "id": tid, "slug": slug, "name": body["name"], "bbox": body["bbox"],
            "places": [{**clean(p, "id", "en", "te", "k", "at", "about", "from"), **({"page": cite(p["page"])} if "page" in p else {})} for p in town["places"]],
            "quarters": [clean(q, "en", "te", "at") for q in town.get("quarters", [])],
            "tall": [{**clean(t, "en", "te", "at", "floors", "height", "as_of", "measured"), **({"page": cite(t["page"])} if "page" in t else {})} for t in town.get("tall", [])],
            "facts": [{**clean(f, "en", "te", "as_of", "kind"), "page": cite(f["page"])} for f in town.get("facts", [])],
            "projects": town.get("projects", []), "tour": len(town.get("tour", [])), "ride": line, "pages": [clean(p, "title", "publisher", "url", "opened") for p in town.get("pages", [])]})
        def sid(x):  # noqa: E306
            if isinstance(x, str): return x
            p, key = town["pages"][x], f"src:city-{slug}-{x}"
            sources[key] = [key, p["title"], p["publisher"], p["url"], "CC BY-SA 4.0" if "wikipedia.org/" in p["url"] else "link only", "Facts only", p["opened"], "figures"]
            return key
        for k in [k for k in sources if re.fullmatch(rf"src:city-{slug}-\d+", k)]: del sources[k]
        n = len(town.get("tour", [])); tour = OUT / f"tours/city-{slug}.json"
        if not n: tour.unlink(missing_ok=True); made.append(slug); continue
        dump(tour, {
            "id": f"city-{slug}", "title": {"en": f"{body['name']['en']} in {({4: 'four', 5: 'five', 6: 'six'})[n]} stops", "te": f"{body['name']['te']}: {({4: 'నాలుగు', 5: 'ఐదు', 6: 'ఆరు'})[n]} చోట్లు"}, "text": {"en": "", "te": ""},
            "steps": [{"title": t["title"], "text": t["text"], "view": {"at": t["at"], "zoom": t["zoom"], "pitch": t["pitch"], "bearing": t["bearing"]}, "year": "now", "hour": t.get("hour", 12),
                       "layers": {x: x in ("base-names", "towns-buildings", "projects" if t.get("projects") else "") for x in LAYERS}, **({"spot": t["spot"]} if t.get("spot") else {}), "sources": [sid(x) for x in t["pages"]]} for t in town["tour"]]})
        made.append(slug)
    if not o.check: index(codes)
    if not o.draft: print(f"left out: {left['unchecked']} not checked by a second helper, {left['guard']} refused by the guard")
    if o.join: join(codes, sources)
    print(f"{len(made)} written, {failed} with findings")
    return 1 if failed else 0


def index(codes):
    """All towns, also those that have only the part taken from the lists of projects and problems (`places: 0`)."""
    towns, rows = [], []
    for tid in codes.values():
        f, body = OUT / f"cities/{tid[2:]}.json", read(OUT / f"towns/{tid[2:]}.json")
        t = read(f) if f.exists() else None
        if t: towns.append(t)
        slug = next(s for s, i in codes.items() if i == tid)
        rows.append({"id": tid, "slug": slug, "name": body["name"], "bbox": body["bbox"], "district": body["district"], "places": len(t["places"]) if t else 0, "tour": t.get("tour", 6) if t else 0, "ride": int(bool(t and t.get("ride")))})
    dump(OUT / "cities/index.json", {"towns": rows})
    return towns


def join(codes, sources):
    """Files that all towns share, made anew from what lies in out/cities: only the lead calls this, when no helper is writing."""
    towns = index(codes)
    # Lines of other builders stay exactly as they are; ours stand at the end.
    raw = (ROOT / "sources.csv").read_bytes().decode("utf-8")
    end, buf = "\r\n" if "\r\n" in raw else "\n", io.StringIO(newline="")
    csv.writer(buf, lineterminator=end).writerows([sources[k] for k in sorted(sources) if k.startswith("src:city-")])
    (ROOT / "sources.csv").write_bytes(("".join(x + end for x in raw.split(end) if x and not x.startswith("src:city-")) + buf.getvalue()).encode("utf-8"))
    fixes = read(OUT / "towns/fixes.json")
    keep = [b for b in fixes["buildings"] if not b["id"].startswith("c-")]
    for t in towns:
        for b in t["tall"]:
            if b.get("measured"): continue
            where = t["pages"][b["page"]] if isinstance(b["page"], int) else None
            facts = [{"key": k, "value": b[k], "unit": u, "as_of": b["as_of"], "kind": "reported", **({"url": where["url"]} if where else {"source": b["page"]["src"]})} for k, u in (("height", "m"), ("floors", "floors")) if b.get(k)]
            keep.append({"id": f"c-{t['slug']}-" + re.sub(r"[^a-z0-9]+", "-", b["en"].lower()).strip("-"), "name": {"en": b["en"]}, "town": t["id"], "at": b["at"], "position": "exact", "status": "built", "facts": facts, "status_as_of": b["as_of"]})
    dump(OUT / "towns/fixes.json", {**fixes, "buildings": keep})
    # The search finds them by both names. Rows of an earlier run (rank 1.5 exactly) go first.
    shards, ids = defaultdict(list), defaultdict(list)
    for t in towns:
        w, s, e, n = t["bbox"]
        capital = [{"id": t["id"], **t["name"], "at": [(w + e) / 2, (s + n) / 2]}] if t["id"].startswith("t:x-") else []   # no other list knows it
        for p in capital + t["places"]:
            row = [p["id"], p["en"], p.get("te", ""), round(p["at"][0], 5), round(p["at"][1], 5), 1.5, t["id"]]
            ids[p["id"][-2:]].append(row)
            for key in {w[:2] for w in f"{fold(p['en'])} {fold(p.get('te', ''))}".split() if len(w) > 2 and w[:2].isalpha()}: shards[key].append(row)
    for folder, new in ((OUT / "search", shards), (OUT / "search/id", ids)):
        for f in {*folder.glob("*.json"), *(folder / f"{k}.json" for k in new)}:
            if f.name in ("top.json", "fold_test.json", "projects.json") or not f.exists() and not new.get(f.stem): continue
            data = read(f) if f.exists() else {"rows": []}
            if "rows" not in data: continue
            mine = {r[0]: r for r in new.get(f.stem, [])}
            was = [r for r in data["rows"] if len(r) < 6 or r[5] != 1.5]
            # A row of the open map stays as it is in the file `place` pipeline wrote; ours stands before it and the app shows an id once.
            rows = list(mine.values()) + was
            if rows != data["rows"]: dump(f, {**data, "rows": rows})


if __name__ == "__main__":
    sys.exit(main())
