"""Asks the public Valhalla and OSRM servers of FOSSGIS for the pairs of the check, one question a second. Runs on a GitHub machine."""
import json, sys, time, urllib.parse, urllib.request

HEAD = {"User-Agent": "bharat-atlas-check/0.1", "X-Client-Id": "bharat-atlas"}
def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=HEAD), timeout=30) as r: return json.load(r)
    except Exception as e: return {"error": str(e)[:120]}

pairs = json.load(open(sys.argv[1], encoding="utf-8"))
for p in pairs:
    (x1, y1), (x2, y2) = p["from"], p["to"]
    ask = {"locations": [{"lon": x1, "lat": y1}, {"lon": x2, "lat": y2}], "costing": "auto", "directions_type": "none"}
    v = get("https://valhalla1.openstreetmap.de/route?json=" + urllib.parse.quote(json.dumps(ask)))
    if "trip" in v: p["valhalla"] = [round(v["trip"]["summary"]["length"], 1), round(v["trip"]["summary"]["time"] / 60, 1)]
    else: p["valhalla_error"] = v.get("error")
    time.sleep(1.1)
    o = get(f"https://routing.openstreetmap.de/routed-car/route/v1/driving/{x1},{y1};{x2},{y2}?overview=false")
    if o.get("routes"): p["osrm"] = [round(o["routes"][0]["distance"] / 1000, 1), round(o["routes"][0]["duration"] / 60, 1)]
    else: p["osrm_error"] = o.get("error") or o.get("code")
    time.sleep(1.1)
json.dump(pairs, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print(sum("valhalla" in p for p in pairs), "and", sum("osrm" in p for p in pairs), "answers of", len(pairs))
