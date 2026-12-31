"""Files for the app from the raw minutes: out/reach/*.json, out/stats/extra/reach.json.

    PYTHONPATH=.:pipelines/travel python pipelines/reach/build.py
Reads work/reach/raw.{npz,json} (minutes.py), work/reach/coverage.json and places.json (places.py), pipelines/reach/check.json (check.py), out/units, out/stats.
"""
from __future__ import annotations
import json, statistics
from collections import defaultdict
from pathlib import Path
import numpy as np
from pipelines.reach.graph import SPEED
from pipelines.reach.words import FOR_ALL, KINDS, finding, METRICS, METHOD, SMALL, small

ROOT = Path(__file__).resolve().parents[2]; OUT = ROOT / "out/reach"; W = ROOT / "work/reach"
read = lambda p: json.loads(Path(p).read_text("utf-8"))
def write(p, x):
    p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":"), default=lambda v: v.item()), "utf-8"); return p.stat().st_size

raw, z, cover = read(W / "raw.json"), {k: v for k, v in np.load(W / "raw.npz").items()}, read(W / "coverage.json")
cover = cover.get("kinds", cover)
rows, places, day = raw["rows"], raw["kinds"], raw["stamp"][:10]
sources = read(W / "places.json").get("sources") or ["src:osm"]
sources = [s if isinstance(s, str) else s["id"] for s in sources]
districts = {d["id"]: d for d in read(ROOT / "out/units/districts.json")["units"]}; mandals = {m["id"]: m for m in read(ROOT / "out/units/mandals.json")["units"]}
towns = {t["id"]: t for t in read(ROOT / "out/units/towns.json")["units"]}

# people of 2011, villages and towns
people = {}
for f in (ROOT / "out/stats/unit/village").glob("*.json"):
    u = read(f)
    if "population_2011" in u.get("village_metrics", []):
        k = u["village_metrics"].index("population_2011")
        for c, v in u["villages"].items():
            if v[k] is not None: people["v:" + c] = int(v[k])
for t in towns:
    f = ROOT / f"out/stats/unit/town/{t[2:]}.json"
    if f.exists():
        for x in read(f)["facts"]:
            if x["key"] == "population_2011": people[t] = int(x["value"])

# what our map knows of each kind, against the official number
def verdict(k, d=None):
    if k in ("town", "seat", "highway"): return "full", None
    c = cover.get(k) or {}; c = c.get("state", {}) if d is None else c.get("districts", {}).get(d, {})
    return c.get("verdict", "unknown"), c.get("share")
kinds = [k for k in KINDS if (k in places or k in ("seat", "highway")) and verdict(k)[0] != "none"]
print("kinds:", {k: verdict(k) for k in KINDS}, "| in the files:", kinds)

# places beyond the state line say so, and government places get a Telugu name if their settlement has one
import re, shapely
from shapely.geometry import shape
from pipelines.base.fold import fold
ap = shape(read(ROOT / "out/units/ap.geojson")["features"][0]["geometry"]); shapely.prepare(ap)
states = [(shape(f["geometry"]), f["properties"]["id"]) for f in read(ROOT / "out/units/states.geojson")["features"] if f["properties"].get("id") != "s:28"]
state_name = {x["id"]: x["name"] for x in read(ROOT / "out/units/states.json")["units"]}
telugu = {fold(u["name"]["en"].split("(")[0]): u["name"]["te"] for f in sorted((ROOT / "out/units/villages").glob("*.json")) for u in read(f)["units"] if u["name"].get("te")}
telugu |= {fold(u["name"]["en"]): u["name"]["te"] for u in [*mandals.values(), *towns.values()] if u["name"].get("te")}
FORMS = [(r"mother and child hospital", "మాతా శిశు ఆసుపత్రి"), (r"(?:community health cent(?:re|er)|chc)", "సామాజిక ఆరోగ్య కేంద్రం"), (r"(?:primary health cent(?:re|er)|phc)", "ప్రాథమిక ఆరోగ్య కేంద్రం"), (r"area hospital", "ఏరియా ఆసుపత్రి"), (r"district hospital", "జిల్లా ఆసుపత్రి"), (r"government hospital", "ప్రభుత్వ ఆసుపత్రి")]
crossed = 0
for k, l in places.items():
    for q in l:
        q[2], q[3] = re.sub(r"\s*,\s*", ", ", q[2] or ""), q[3] or ""
        if k in ("care", "hospital", "health_centre") and not q[3]:
            for pattern, te in FORMS:
                m = re.fullmatch(pattern + r"\s*, (.+?)( \(position approximate\))?", q[2], re.I)
                if m and fold(m[1]) in telugu: q[3] = f"{te}, {telugu[fold(m[1])]}" + (" (స్థానం సుమారుగా)" if m[2] else ""); break
        if not shapely.contains_xy(ap, q[0], q[1]) and shapely.distance(ap, shapely.points(q[0], q[1])) > 0.01:
            sid = min(states, key=lambda s: shapely.distance(s[0], shapely.points(q[0], q[1])))[1]; n = state_name[sid]; crossed += 1
            if q[2]: q[2] += f" ({n['en']})"
            if q[3]: q[3] += f" ({n.get('te') or n['en']})"
print("beyond the state line:", crossed, "| care with a Telugu name:", sum(bool(q[3]) for q in places["care"]), "of", len(places["care"]))
minutes = {k: z[f"{k}.sec"] / 60 for k in kinds}
for k in kinds:                                              # a position we do not know, or no road within 3 km: no figure
    minutes[k] = np.where([r["known"] for r in rows], minutes[k], np.nan)

by_d, village = defaultdict(list), defaultdict(list)
for i, r in enumerate(rows):
    by_d[r["d"]].append(i)
    if r["id"][0] == "v": village[r["d"]].append(i); village[r["m"]].append(i)

index = {"seats": {m: [round(c, 4) for c in at] for m, at in raw["seat"].items()}, "as_of": day, "sources": sources, "method": METHOD, "spread": [0.88, 1.6], "kinds": [], "districts": {}}
for k in kinds:
    v, s = verdict(k); c = (cover.get(k) or {}).get("state", {})
    index["kinds"].append({"id": k, "label": KINDS[k], "mapped": c.get("mapped", len(places.get(k, []))) if k not in ("highway", "seat") else None, "official": c.get("official"), "share": s, "verdict": v, **({"note": {t: FOR_ALL[t].strip() for t in FOR_ALL}} if k == "care" else {})})

size = 0; far, farthest = [], {}
for d in districts:
    used, out = {}, {}
    mine = [k for k in kinds if k != "fuel" and verdict(k, d)[0] != "none"]      # the map of this district knows less than half of them: no figure
    for i in by_d[d]:
        r = rows[i]
        if not r["known"]: continue
        away = float(z["away"][i]); wet = False; vals = []
        for k in mine:
            m = minutes[k][i]
            if np.isnan(m) or (k == "seat" and r["id"][0] != "v"): vals += [None] * 3; continue
            g, at = int(z[f"{k}.goal"][i]), None
            wet |= bool(z[f"{k}.ford"][i]) and k == "care"
            if g >= 0 and k not in ("seat", "highway"):
                p = places[k][g]; key = (p[2] or "", p[3] or "", p[0], p[1])
                if key[0] or key[1]: at = used.setdefault(key, len(used))
            elif k == "seat":
                m0 = mandals[r["m"]]; key = (m0["name"]["en"], m0["name"].get("te", ""), *raw["seat"][r["m"]]); at = used.setdefault(key, len(used))
            vals += [max(1, int(np.ceil(m - 0.01))), round(float(z[f"{k}.len"][i]) / 1000, 1), at]
        out[r["id"]] = [None if away > 3000 else round(away), (1 if away > 1000 else 0) | (2 if wet else 0), *vals]
    size += write(OUT / f"villages-{d[2:]}.json", {"district": d, "kinds": mine, "places": [list(k) for k in used], "rows": out})
    # the gaps
    V = [i for i in village[d] if people.get(rows[i]["id"]) != 0]; care = minutes["care"]; have = [i for i in V if not np.isnan(care[i])]      # nobody lived in some villages in 2011
    near = lambda i: z["away"][i] <= 1000                    # farther from any road the map, not the land, makes the time
    for i in have:
        if care[i] >= 30: far.append([rows[i]["id"], *rows[i]["at"], people.get(rows[i]["id"]), int(np.ceil(care[i])), rows[i]["m"], d])
    top = sorted((i for i in have if near(i)), key=lambda i: -care[i])[:30]
    farthest[d] = []
    for i in top:
        g = places["care"][int(z["care.goal"][i])]
        farthest[d].append([rows[i]["id"], rows[i]["name"].get("en", ""), rows[i]["name"].get("te", ""), rows[i]["m"], int(np.ceil(care[i])), round(float(z["care.len"][i]) / 1000, 1), people.get(rows[i]["id"]), g[2] or "", g[3] or ""])
    info = {"villages": len(village[d]), "empty_2011": len(village[d]) - len(V), "no_position": sum(not rows[i]["known"] for i in V), "no_road": sum(rows[i]["known"] and np.isnan(care[i]) for i in V), "road_not_in_map": sum(not near(i) for i in have),
            "median": round(statistics.median(care[i] for i in have)), "over30": int(sum(care[i] > 30 for i in have)), "over60": int(sum(care[i] > 60 for i in have)),
            "share": {k: verdict(k, d)[1] for k in kinds if verdict(k, d)[1] is not None}}
    info["finding"] = finding(districts[d]["name"], len(have), info, farthest[d][0] if farthest[d] else None, mandals)
    index["districts"][d] = info
if (Path(__file__).parent / "check.json").exists(): index["check"] = read(Path(__file__).parent / "check.json")
print("villages files", size, "far", len(far), write(OUT / "far.json", {"as_of": day, "rows": far, "farthest": farthest}), "index", write(OUT / "index.json", index))

# what lies inside an area
short = lambda k: [[p[0], p[1], p[2] or "", p[3] or ""] for p in places[k]]
inside = {"as_of": day, "sources": sources + ["src:census-2011"], "villages": [[*r["at"], people.get(r["id"]), r["id"], r["m"]] for r in rows if r["id"][0] == "v" and r["known"]],
          "places": {"town": [[p[0], p[1], p[2], p[3], people.get(p[4]), p[4] if str(p[4]).startswith("t:") else None] for p in places["town"]]}, "partly": {}}
for k in ("care", "hospital", "college_degree", "station"):
    if k in kinds:
        inside["places"][k] = short(k)
        if verdict(k)[0] == "partly": inside["partly"][k] = verdict(k)[1]
print("inside", write(OUT / "inside.json", inside))

# one list of places of care for everybody who needs it (safety): the district and 30 km around it
for d, u in districts.items():
    w0, s0, e0, n0 = u["bbox"]
    write(OUT / f"places-{d[2:]}.json", {"district": d, "as_of": day, "sources": sources, "kinds": {k: [[round(p[0], 5), round(p[1], 5), p[2] or "", p[3] or ""] for p in places[k] if w0 - .28 <= p[0] <= e0 + .28 and s0 - .27 <= p[1] <= n0 + .27]
                                                 for k in ("care", "hospital", "health_centre") if k in places}})

# metrics: middle village, share of village people farther away
def table(level):
    vals = []
    for u in level:
        V = [i for i in village[u] if people.get(rows[i]["id"]) != 0]; d = u if u[0] == "d" else mandals[u]["parent"]; row = []
        for m in METRICS:
            k = m["of"]
            have = [i for i in V if k in minutes and not np.isnan(minutes[k][i])]
            if k not in kinds or verdict(k, d)[0] == "none" or len(have) < 5 or len(have) < 0.5 * len(V): row.append(None); continue
            t = np.array([minutes[k][i] for i in have])
            if m["what"] == "median": row.append(int(round(float(np.median(t))))); continue
            n = np.array([people.get(rows[i]["id"], 0) for i in have]); all_ = sum(people.get(rows[i]["id"], 0) for i in V)
            row.append(round(float(n[t > m["what"]].sum() / n.sum() * 100), 1) if n.sum() > 0 and n.sum() >= 0.5 * all_ else None)
        vals.append(row)
    keep = [i for i, r in enumerate(vals) if any(v is not None for v in r)]
    return {"metrics": [m["key"] for m in METRICS], "units": [level[i] for i in keep], "values": [vals[i] for i in keep]}
# (metrics of kinds that our map knows too badly are left out)
used = [m for m in METRICS if m["of"] in kinds]; METRICS[:] = used
matrix = {"mandal": table(list(mandals)), "district": table(list(districts))}
metrics = []
for m in used:
    v, s = verdict(m["of"]); note = small(m)
    if v == "partly" and s: note = {"en": small(m)["en"] + f" Our map knows {round(s * 100)} % of the official number, so the true time can be shorter.", "te": small(m)["te"] + f" అధికారిక సంఖ్యలో {round(s * 100)}% మా మ్యాప్‌లో ఉన్నాయి; కాబట్టి అసలు సమయం ఇంతకంటే తక్కువ కావచ్చు."}
    if v == "unknown": note = {"en": small(m)["en"] + " No official number to compare our map with, so some may be missing.", "te": small(m)["te"] + " మా మ్యాప్‌ను పోల్చి చూడడానికి అధికారిక సంఖ్య లేదు; కాబట్టి మ్యాప్‌లో కొన్ని లేకపోవచ్చు."}
    metrics.append({"key": m["key"], "label": m["label"], "unit": "min" if m["what"] == "median" else "%", "group": m["group"], "levels": ["district", "mandal"], "as_of": day, "source": "src:osm",
                    "better": "low", "format": "0" if m["what"] == "median" else "0.0", "kind": "estimated", "method": METHOD["en"], "note": note})
print("extra", write(ROOT / "out/stats/extra/reach.json", {"metrics": metrics, "matrix": matrix, "note": SMALL}), {l: len(t["units"]) for l, t in matrix.items()})
names = [s for s in index["sources"] if s != "src:osm"]
files = [(f"reach-{f.stem}", f, ["src:osm", *names] + (["src:census-2011"] if f.stem in ("far", "inside") else [])) for f in sorted(OUT.glob("*.json"))] + [("stats-extra-reach", ROOT / "out/stats/extra/reach.json", ["src:osm", *names, "src:census-2011"])]
(ROOT / "out/catalog.d/reach.json").write_text(json.dumps([{"id": i, "type": "json", "path": "data/" + f.relative_to(ROOT / "out").as_posix(), "bytes": f.stat().st_size,
    "attribution": "OpenStreetMap contributors (ODbL 1.0); Government of India, Open Government Data licence", "sources": s, "built_at": "2026-12-23"} for i, f, s in files], ensure_ascii=False, indent=1), "utf-8")
for d in list(districts)[:3]: print(index["districts"][d]["finding"])
