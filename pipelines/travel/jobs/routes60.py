"""Second opinion for 60 routes (26 between towns, 24 inside nine towns, 10 between villages) from two public routers: way, km, seconds and every turn with its road names.
Fair use: one call every three seconds, each route once. The ends are public places or village centres, never a home."""
import json, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
OUT = Path("work/out"); OUT.mkdir(parents=True, exist_ok=True)
V, O = "https://valhalla1.openstreetmap.de/route?json=", "https://routing.openstreetmap.de/routed-car/route/v1/driving/"


def call(url):
    """One try, a second one after a minute if the server is busy; then the gap stays a gap."""
    for wait in (60, 0):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "route-comparison/1.0"}), timeout=60) as r: return json.loads(r.read()), None
        except urllib.error.HTTPError as e:
            err = [e.code, e.read()[:200].decode("utf-8", "replace")]
            if e.code not in (429, 502, 503, 504): return None, err
        except Exception as e:  # noqa: BLE001
            err = [0, str(e)[:200]]
        time.sleep(wait)
    return None, err


rows = []
for a, z, x1, y1, x2, y2 in json.load(open("pipelines/travel/routes60.json")):
    row = {"from": a, "to": z, "ends": [x1, y1, x2, y2]}
    q = {"locations": [{"lon": x1, "lat": y1}, {"lon": x2, "lat": y2}], "costing": "auto", "units": "km"}
    d, err = call(V + urllib.parse.quote(json.dumps(q)))
    if d:
        leg = d["trip"]["legs"][0]; s = d["trip"]["summary"]
        # `at` is the number of the point in the shape (six digits)
        row["valhalla"] = {"km": s["length"], "s": s["time"], "shape": leg["shape"],
                           "turns": [{"type": m["type"], "at": m["begin_shape_index"], "km": m["length"], "names": m.get("street_names", []), "begin": m.get("begin_street_names", [])} for m in leg["maneuvers"]]}
    else: row["valhalla_error"] = err
    time.sleep(3)
    d, err = call(f"{O}{x1},{y1};{x2},{y2}?overview=full&geometries=polyline&steps=true")
    if d and d.get("routes"):
        r = d["routes"][0]
        row["osrm"] = {"km": r["distance"] / 1000, "s": r["duration"], "shape": r["geometry"], "snap": [w["location"] + [round(w["distance"], 1)] for w in d["waypoints"]],
                       "turns": [{"type": t["maneuver"]["type"], "side": t["maneuver"].get("modifier"), "lon": t["maneuver"]["location"][0], "lat": t["maneuver"]["location"][1], "km": t["distance"] / 1000, "name": t.get("name", ""), "ref": t.get("ref", "")}
                                 for l in r["legs"] for t in l["steps"]]}
    else: row["osrm_error"] = err or [0, str(d)[:200]]
    rows.append(row); print(a, "to", z, row.get("valhalla", {}).get("km"), row.get("osrm", {}).get("km"), flush=True); time.sleep(3)
(OUT / "routes60.json").write_text(json.dumps(rows))
