"""Joins the hand-checked inputs of `data/` into `out/india/` and checks them. python -m pipelines.india.build [--check]   (needs shapely, pyyaml)

landmarks.json   one landmark for each state and territory (cards; the models beside it are made by the app: modules/india/models/make.ts)
projects.json    the big projects of the country
states.json      what each state is known for
../search/india.json  rows for the search box (names of landmarks and projects; other spellings: data/search_names.json)
sources.csv      our own sources (ids `src:in-...`) are written anew at its end; all other lines stay as they are
"""
import csv, datetime, io, json, math, re, sys
from pathlib import Path
import shapely
from shapely.geometry import Point, shape
from pipelines.common.no_label import NoLabel
from pipelines.projects.derive import LAST  # month of the newest report of the ministry in out/projects/india.json

ROOT = Path(__file__).resolve().parents[2]
DATA, OUT = ROOT / "pipelines/india/data", ROOT / "out/india"
RIM_KM = 25
SAFE_KM = 30  # for the close view of a landmark: the outline of the units is simplified, so five kilometres more
# Outline of India without neighbours behind it: the sea. Nearest points of the outline inside these boxes do not count as a land border.
COAST = [(68.0, 6.0, 80.4, 22.9), (79.0, 6.0, 87.9, 21.4), (92.0, 6.0, 95.0, 14.0), (71.0, 7.5, 74.5, 12.5)]
rules, bad = NoLabel(), []


def read(name):
    return json.loads((DATA / name).read_text("utf-8"))


def geo(name):
    return json.loads((ROOT / "out/units" / name).read_text("utf-8"))["features"]


india = shapely.union_all([shape(f["geometry"]) for f in geo("india.geojson")])
states = {f["properties"]["id"]: shape(f["geometry"]) for f in geo("states.geojson")}
units = {u["id"]: u for u in json.loads((ROOT / "out/units/states.json").read_text("utf-8"))["units"]}
edge = shapely.segmentize(india.boundary, 0.02)
land = [c for c in shapely.get_coordinates(edge) if not any(w <= c[0] <= e and s <= c[1] <= n for w, s, e, n in COAST)]
tree = shapely.STRtree([Point(c) for c in land])


UNITS = {"acre": "acres", "ha": "hectares", "TMC": "TMC ft", "t/year": "tonnes a year", "TEU/year": "containers (TEU) a year", "passengers/year": "passengers a year", "wafers/month": "wafers a month", "chips/day": "chips a day", "ft2": "square feet", "m2": "square metres"}


def border_km(at):
    near = land[tree.nearest(Point(at))]
    return math.hypot((near[0] - at[0]) * 111.32 * math.cos(math.radians(at[1])), (near[1] - at[1]) * 110.6)


def far(at, ids):  # degrees outside the named states
    return min(states[i].distance(Point(at)) for i in ids)


def texts(node, path=""):
    if isinstance(node, dict):
        if "en" in node or "te" in node:
            yield path, node
        for k, v in node.items():
            yield from texts(v, f"{path}/{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from texts(v, f"{path}/{i}")


def sources_in(node):
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, str) and k.endswith("source"):
                yield v
            elif k.endswith("sources") and isinstance(v, list):
                yield from (s for s in v if isinstance(s, str))
            else:
                yield from sources_in(v)
    elif isinstance(node, list):
        for v in node:
            yield from sources_in(v)


def look(name, node):
    for path, t in texts(node):
        if not t.get("en"): bad.append(f"{name}{path}: no English")
        if not t.get("te"): bad.append(f"{name}{path}: no Telugu")
        if not all(rules.name_ok(x) for x in t.values() if isinstance(x, str)): bad.append(f"{name}{path}: a text touches the no-label rules")
        if "\u2014" in t.get("en", ""): bad.append(f"{name}{path}: long dash")


with (ROOT / "sources.csv").open(encoding="utf-8", newline="") as f:
    known = {r["id"]: r for r in csv.DictReader(f) if not r["id"].startswith("src:in-")}
fields, new, urls = ["id", "title", "publisher", "url", "licence", "terms_note", "retrieved_at", "publish"], {}, {}


def take(name, rows):
    for s in rows:
        s = {k: str(s.get(k, "") or "").strip() for k in fields}
        s = {k: " ".join(v.split()) for k, v in s.items()}
        s["publish"] = s["publish"] or "figures"
        if not s["id"].startswith("src:") or not s["url"].startswith("http") or not s["title"] or not s["publisher"]: bad.append(f"{name}: source {s['id']} is not complete")
        if s["id"] in known: continue
        if s["id"] in new and new[s["id"]]["url"] != s["url"]: bad.append(f"{name}: source id {s['id']} stands for two pages")
        new.setdefault(s["id"], s)


# ---------------------------------------------------------------- landmarks
marks = []
for p in sorted((DATA / "landmarks").glob("m*.json")):
    d = json.loads(p.read_text("utf-8")); take(p.name, d.get("sources", [])); marks += d["items"]
have = [m["state"] for m in marks]
for i in units:
    if i != "s:28" and have.count(i) != 1: bad.append(f"landmarks: {i} has {have.count(i)}")
for m in marks:
    look(m["id"], m)
    if far(m["at"], [m["state"]]) > 0.02: bad.append(f"{m['id']}: lies outside {m['state']}")
    for q in ("", ".lite"):
        if not (OUT / f"models/{m['id']}{q}.glb.gz").exists(): bad.append(f"{m['id']}: no model{q}")
    for s in m.get("sizes") or []:
        if not all(s.get(k) for k in ("label", "value", "unit", "as_of", "kind", "source")): bad.append(f"{m['id']}: size not complete")
    m.pop("rim", None)
    if border_km(m["at"]) < SAFE_KM: m["rim"] = True; print("only from far:", m["id"], round(border_km(m["at"]), 1), "km")
order = {i: n for n, i in enumerate(units)}
marks.sort(key=lambda m: order.get(m["state"], 99))

# ---------------------------------------------------------------- projects
central = {r["id"]: r for r in json.loads((ROOT / "out/projects/india.json").read_text("utf-8"))}
report, projects = f"src:mospi-{LAST}", []
month_end = (datetime.date(int(LAST[:4]) + (LAST[5:7] == "12"), int(LAST[5:7]) % 12 + 1, 1) - datetime.timedelta(1)).isoformat()
for p in sorted((DATA / "projects").glob("*.json")):
    d = json.loads(p.read_text("utf-8")); take(p.name, d.get("sources", []))
    for r in d["items"]:
        r = {"id": f"ip:{r.pop('slug')}", **{k: v for k, v in r.items() if v not in (None, [], "")}}
        projects.append(r); look(r["id"], r)
        for z in r.get("size", []): z["unit"] = UNITS.get(z["unit"], z["unit"])
        if r["status"] not in ("announced", "approved", "preparation", "construction", "partly_operating", "operating", "stalled", "cancelled"): bad.append(f"{r['id']}: status {r['status']}")
        for at in [r["at"], *(r.get("line") or [])]:
            if far(at, r["states"]) > 0.35: bad.append(f"{r['id']}: a point lies outside its states: {at}")
            if border_km(at) < RIM_KM: bad.append(f"{r['id']}: {border_km(at):.0f} km from a land border: {at}")
        m = r.get("mospi")
        if m and m not in central: bad.append(f"{r['id']}: {m} is not in india.json")
        done, now = r.get("percent") or {}, central.get(m, {}).get("percent")
        # A share of work that comes from the ministry's report follows its newest month. One that falls, or carries a note on its month, is for a person to read.
        if now is not None and re.fullmatch(r"src:mospi-\d{4}-\d\d", done.get("source", "")) and done["source"] < report:
            if now < done["value"] or done.get("note") and now != done["value"]: bad.append(f"{r['id']}: percent {done['value']} of {done['source']} against {now} in the report of {LAST}, look at it")
            elif not done.get("note"): r["percent"] = {"value": now, "as_of": month_end, "source": report}
        if r["status"] in ("announced", "approved", "preparation") and (r.get("percent") or {}).get("value", 0) > 20: bad.append(f"{r['id']}: {r['status']} with {r['percent']['value']} per cent")
ids = [r["id"] for r in projects]
bad += [f"{i}: twice" for i in set(ids) if ids.count(i) > 1]
projects.sort(key=lambda r: -max([x["crore"] for x in r.get("money", []) if x["what"] != "spent"] or [0]))

# ---------------------------------------------------------------- states, names, metrics
words = read("states/known.json"); take("known.json", words.get("sources", [])); look("states", words["states"])
bad += [f"states: {i} is missing" for i in units if i != "s:28" and i not in words["states"]]
for extra in ("names_sources.json", "metric_sources.json", "tour_sources.json"):
    if (DATA / extra).exists():
        d = read(extra); take(extra, d["sources"] if isinstance(d, dict) else d)
# ---------------------------------------------------------------- search: [id, en, te, lon, lat, rank, state, other names]
# Rank 9 is behind every row of the state: a name that exists in both opens the place in Andhra Pradesh first.
also = read("search_names.json"); also.pop("about")
rows = [[f"il:{m['id']}", m["name"]["en"], m["name"]["te"], *(round(x, 4) for x in m["at"]), 9, m["state"]] for m in marks]
rows += [[r["id"], r["name"]["en"], r["name"]["te"], *(round(x, 4) for x in r["at"]), 9, r["states"][0] if len(r["states"]) == 1 else ""] for r in projects]
bad += [f"search_names.json: {i} is neither a landmark nor a project" for i in sorted(set(also) - {r[0] for r in rows})]
bad += [f"search_names.json: {i}: a name touches the no-label rules" for i, x in also.items() if not all(map(rules.name_ok, x.split("|")))]
for r in rows:
    r.append(also.get(r[0], ""))
    while r[-1] == "": r.pop()
used = set(sources_in(marks)) | set(sources_in(projects)) | set(sources_in(words["states"]))
bad += [f"source {s} is nowhere listed" for s in sorted(used - set(known) - set(new))]

if "--check" in sys.argv:  # nothing is written
    print(len(marks), "landmarks,", len(projects), "projects,", len(words["states"]), "states"); print("\n".join(f"BAD  {b}" for b in bad) or "0 findings"); sys.exit(1 if bad else 0)
OUT.mkdir(parents=True, exist_ok=True)
today = datetime.date.today().isoformat()
for name, body in (("landmarks", {"as_of": today, "items": marks}), ("projects", {"as_of": today, "items": projects}), ("states", {"as_of": today, "states": words["states"]})):
    (OUT / f"{name}.json").write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":")), "utf-8")
(ROOT / "out/search/india.json").write_text(json.dumps({"rows": rows}, ensure_ascii=False, separators=(",", ":")), "utf-8")
if new:
    path = ROOT / "sources.csv"
    keep = [l for l in path.read_text("utf-8").splitlines(keepends=True) if not l.startswith("src:in-")]
    text = io.StringIO(); w = csv.DictWriter(text, fields, lineterminator="\n"); [w.writerow(new[k]) for k in sorted(new)]
    ours = text.getvalue().splitlines(keepends=True)
    if sorted(ours) != sorted(l for l in path.read_text("utf-8").splitlines(keepends=True) if l.startswith("src:in-")):  # the same lines at another place are no change
        path.write_text("".join(keep) + ("" if keep[-1].endswith("\n") else "\n") + "".join(ours), "utf-8", newline="")
everything = {**{k: v for k, v in known.items()}, **new}
now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
entries = []
for name, title in (("landmarks", "india-landmarks"), ("projects", "india-projects"), ("states", "india-states"), ("names", "india-names")):
    f = OUT / (f"{name}.geojson" if name == "names" else f"{name}.json")
    if not f.exists(): continue
    s = sorted(set(sources_in(json.loads(f.read_text("utf-8")))))
    who = sorted({everything[x]["publisher"] for x in s if x in everything})
    entries.append({"id": title, "type": "geojson" if name == "names" else "json", "path": f"data/india/{f.name}", "bytes": f.stat().st_size, "attribution": "; ".join(who) if len(who) < 5 else "Government of India; Wikipedia contributors; others, named in each card", "sources": s, "built_at": now})
(ROOT / "out/catalog.d/india.json").write_text(json.dumps(entries, ensure_ascii=False, separators=(",", ":")), "utf-8")
print(len(marks), "landmarks,", len(projects), "projects,", len(words["states"]), "states,", len(new), "new sources;", sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file()) // 1000, "KB")
print("\n".join(f"BAD  {b}" for b in bad) or "0 findings")
sys.exit(1 if bad else 0)
