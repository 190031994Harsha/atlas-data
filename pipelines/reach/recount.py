"""Changes single places of care in the published files, without building everything again.

    PYTHONPATH=.:pipelines/travel python pipelines/reach/recount.py OLD NEW graph.npz [OUT]
OLD, NEW: places.json written by places.py before and after a change of its rules, from the same inputs. graph.npz: graph.py. OUT: folder `out` (default: of this repository).
Only villages that a change touches get new minutes: the nearest place is gone, or a new one is nearer. All others keep their figures, also where the roads of OpenStreetMap have moved on since.
"""
from __future__ import annotations
import json, re, statistics, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import shape
from pipelines.base.fold import fold
from pipelines.reach.minutes import Roads
from pipelines.reach.words import FOR_ALL, METRICS, finding, small

KINDS = ("care", "hospital", "health_centre")
FORMS = [(r"mother and child hospital", "మాతా శిశు ఆసుపత్రి"), (r"area hospital", "ఏరియా ఆసుపత్రి")]      # as in build.py, for the names that are new here
STAFF = re.compile(r"railway|\besi\b|\be\.s\.i|steel plant|\bjail|prison|\bpolice\b|\bport hosp|\bntpc|dispen", re.I)      # as in minutes.py


def main(old: str, new: str, graph: str, out: str | None = None) -> None:
    ROOT = Path(out) if out else Path(__file__).resolve().parents[2] / "out"; O = ROOT / "reach"
    read = lambda p: json.loads(Path(p).read_text("utf-8"))
    def write(p, x): p.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":"), default=lambda v: v.item()), "utf-8")
    a, b = read(old)["kinds"], read(new)["kinds"]
    cover = {n: read(Path(f).with_name("coverage.json")) for n, f in (("old", old), ("new", new))}
    U = lambda n: read(ROOT / "units" / n)["units"]
    mandals, districts, towns = {m["id"]: m for m in U("mandals.json")}, {d["id"]: d for d in U("districts.json")}, {t["id"]: t for t in U("towns.json")}
    villages = [v for f in sorted((ROOT / "units/villages").glob("*.json")) for v in read(f)["units"]]
    unit = {u["id"]: u for u in [*villages, *mandals.values(), *towns.values()]}
    index, inside, far, extra = read(O / "index.json"), read(O / "inside.json"), read(O / "far.json"), read(ROOT / "stats/extra/reach.json")
    at = {k: u["centre"] for k, u in unit.items()} | index["seats"]
    people = {v[3]: v[2] for v in inside["villages"]}                    # villages with a known position
    for f in (ROOT / "stats/unit/village").glob("*.json"):
        u = read(f)
        if "population_2011" in u.get("village_metrics", []):
            j = u["village_metrics"].index("population_2011"); people |= {"v:" + c: v[j] for c, v in u["villages"].items() if v[j] is not None}

    # names as build.py shows them
    ap = shape(read(ROOT / "units/ap.geojson")["features"][0]["geometry"]); telugu = {fold(u["name"]["en"]): u["name"]["te"] for u in [*mandals.values(), *towns.values()] if u["name"].get("te")}
    states = [(shape(f["geometry"]), f["properties"]["id"]) for f in read(ROOT / "units/states.geojson")["features"] if f["properties"].get("id") != "s:28"]; state = {x["id"]: x["name"] for x in U("states.json")}
    def shown(q):
        en, te = re.sub(r"\s*,\s*", ", ", q[2] or ""), q[3] or ""
        for pattern, word in FORMS:
            m = re.fullmatch(pattern + r"\s*, (.+)", en, re.I)
            if m and not te and fold(m[1]) in telugu: te = f"{word}, {telugu[fold(m[1])]}"
        p = shapely.points(q[0], q[1])
        if not ap.contains(p) and shapely.distance(ap, p) > 0.01:
            n = state[min(states, key=lambda s: shapely.distance(s[0], p))[1]]; en, te = en and f"{en} ({n['en']})", te and f"{te} ({n.get('te') or n['en']})"
        return [q[0], q[1], en, te]

    R = Roads(graph); files = {f: read(f) for f in sorted(O.glob("villages-*.json"))}
    ids = [(f, k) for f, x in files.items() for k in x["rows"]]; start = R.snap(np.array([at[k] for _, k in ids]))
    exact = {}
    for k in KINDS:
        key = lambda q: (q[0], q[1], q[2]); A, B = {key(q) for q in a[k]}, {key(q) for q in b[k]}
        gone, added = [shown(q) for q in a[k] if key(q) not in B], [shown(q) for q in b[k] if key(q) not in A and not (k == "hospital" and STAFF.search(q[2] or ""))]
        print(f"\n{k}: gone", [q[2] for q in gone], "new", [q[2] for q in added])
        # the published list of the kind
        parts = {f: read(f) for f in sorted(O.glob("places-*.json"))}
        was = inside["places"][k] if k in inside["places"] else sorted({tuple(q) for x in parts.values() for q in x["kinds"][k]})
        was = [list(q) for q in was]; drop = {tuple(q) for q in gone}; missing = drop - {tuple(q) for q in was}
        if missing: print("  not in the published list:", missing); gone = [q for q in gone if tuple(q) not in missing]; drop -= missing
        now = sorted([q for q in was if tuple(q) not in drop] + added)
        if k in inside["places"]: inside["places"][k] = now
        for f, x in parts.items():
            w0, s0, e0, n0 = districts[x["district"]]["bbox"]
            x["kinds"][k] = [q for q in now if w0 - .28 <= q[0] <= e0 + .28 and s0 - .27 <= q[1] <= n0 + .27]; write(f, x)
        base = R.ask(start, R.spread(np.array([q[:2] for q in was])), None); sec, metres, goal, ford = R.ask(start, R.spread(np.array([q[:2] for q in now])), None)
        up = lambda s: None if np.isnan(s) else max(1, int(np.ceil(s / 60 - .01)))
        same = both = moved = 0; exact[k] = {}
        added_at = {tuple(q[:2]) for q in added}; swap = {tuple(g): q for g in gone for q in added if g[:2] == q[:2]}      # another hospital at the same address: only the name changes
        swap |= {g: next((q for q in added if q[:2] == list(g[:2]) and q[2].startswith("Area")), q) for g, q in swap.items()}
        for i, (f, u) in enumerate(ids):
            x = files[f]
            if k not in x["kinds"]: continue
            j = 2 + 3 * x["kinds"].index(k); r = x["rows"][u]; place = x["places"][r[j + 2]] if r[j + 2] is not None else None
            both += 1; same += up(base[0][i]) == r[j]
            before = base[0][i] / 60 if up(base[0][i]) == r[j] else np.nan if r[j] is None else float(r[j])
            hit = place is not None and (place[2], place[3], place[0], place[1]) in drop
            nearer = goal[i] >= 0 and tuple(now[goal[i]][:2]) in added_at and (r[j] is None or sec[i] < base[0][i])
            if hit and (place[2], place[3], place[0], place[1]) in swap:
                q = swap[place[2], place[3], place[0], place[1]]; x["places"].append([q[2], q[3], q[0], q[1]]); r[j + 2] = len(x["places"]) - 1; moved += 1
            elif hit or nearer:
                q = now[goal[i]]; x["places"].append([q[2], q[3], q[0], q[1]]); r[j:j + 3] = [up(sec[i]), round(float(metres[i]) / 1000, 1), len(x["places"]) - 1]; moved += 1
                if k == "care": r[1] = r[1] & 1 | (2 if ford[i] else 0)
                before = sec[i] / 60
            exact[k][u] = before
        print(f"  the old list with these roads gives the published minutes for {same} of {both}; changed rows {moved}")
        n = {t: cover[t][k]["state"]["mapped"] for t in cover}
        for z in index["kinds"]:
            if z["id"] == k:
                z["mapped"] += n["new"] - n["old"]
                if z["official"]: z["share"] = round(z["mapped"] / z["official"], 3)
                if k == "care": z["note"] = {t: FOR_ALL[t].strip() for t in ("en", "te")}
        for d, info in index["districts"].items():
            if k in info["share"] and cover["old"][k]["districts"][d] != cover["new"][k]["districts"][d]: info["share"][k] = cover["new"][k]["districts"][d]["share"]

    touched = set()
    for f, x in files.items():
        order, rows = {}, x["rows"]
        for r in rows.values():
            for j in range(4, len(r), 3):
                if r[j] is not None: r[j] = order.setdefault(tuple(x["places"][r[j]]), len(order))
        x["places"] = [list(q) for q in order]
        if x != read(f): touched.add(x["district"]); write(f, x)
    print("\ndistricts with changed rows:", sorted(touched))

    # gaps, sentence of the district, metrics: only care changes them
    care = exact["care"]; by, of = defaultdict(list), {}
    for f, x in files.items(): of |= {u: (x, x["rows"][u]) for u in x["rows"]}
    for v in villages:
        if people.get(v["id"]) != 0: by[v["parent"]].append(v["id"]); by[mandals[v["parent"]]["parent"]].append(v["id"])
    have = lambda u: [v for v in by[u] if v in care and not np.isnan(care[v])]
    row = {r[0]: r for r in far["rows"]}
    def level(kind, key, u):
        t = extra["matrix"][kind]; return t["values"][t["units"].index(u)], t["metrics"].index(key)
    for d in districts:
        if d not in touched: continue
        V = have(d); info = index["districts"][d]
        for v in V:
            m = int(np.ceil(care[v]))
            if v in row and care[v] < 30: del row[v]
            elif care[v] >= 30: row[v] = row.get(v) or [v, *at[v], people.get(v), m, unit[v]["parent"], d]; row[v][4] = m
        top = sorted((v for v in V if (of[v][1][0] or 0) <= 1000), key=lambda v: -care[v])[:30]; far["farthest"][d] = []
        for v in top:
            x, r = of[v]; j = 2 + 3 * x["kinds"].index("care"); p = x["places"][r[j + 2]]
            far["farthest"][d].append([v, unit[v]["name"].get("en", ""), unit[v]["name"].get("te", ""), unit[v]["parent"], int(np.ceil(care[v])), r[j + 1], people.get(v), p[0], p[1]])
        info |= {"median": round(statistics.median(care[v] for v in V)), "over30": int(sum(care[v] > 30 for v in V)), "over60": int(sum(care[v] > 60 for v in V))}
        info["finding"] = finding(districts[d]["name"], len(V), info, far["farthest"][d][0], mandals)
        for u, kind in [(d, "district")] + [(m, "mandal") for m in mandals if mandals[m]["parent"] == d]:
            W = have(u)
            if u not in extra["matrix"][kind]["units"] or not W: continue
            t = np.array([care[v] for v in W]); n = np.array([people.get(v) or 0 for v in W])
            for m in METRICS[:3]:
                values, j = level(kind, m["key"], u)
                if values[j] is None: continue
                w = int(round(float(np.median(t)))) if m["what"] == "median" else round(float(n[t > m["what"]].sum() / n.sum() * 100), 1)
                if w != values[j]: print("  ", u, unit.get(u, districts.get(u))["name"]["en"], m["key"], values[j], "->", w); values[j] = w
    far["rows"] = [row[r[0]] for r in far["rows"] if r[0] in row] + [r for k, r in row.items() if k not in {q[0] for q in far["rows"]}]
    for m in extra["metrics"]:
        if m["key"].startswith("reach_care"): m["note"] = small(next(x for x in METRICS if x["key"] == m["key"]))
    for p, x in ((O / "index.json", index), (O / "inside.json", inside), (O / "far.json", far), (ROOT / "stats/extra/reach.json", extra)): write(p, x)
    c = ROOT / "catalog.d/reach.json"; items = read(c)
    for i in items: i["bytes"] = (ROOT / i["path"].removeprefix("data/")).stat().st_size
    c.write_text(json.dumps(items, ensure_ascii=False, indent=1), "utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:5])
