"""Second opinion for the 20 test routes from two public routers (fair use: one call every three seconds), and what they allow a browser to do."""
import json, time, urllib.parse, urllib.request, urllib.error
from pathlib import Path
OUT = Path("work/out"); H = {"User-Agent": "bharat-atlas-travel/0.1", "X-Client-Id": "bharat-atlas"}
V = "https://valhalla1.openstreetmap.de"


def call(url, method="GET", head=None, body=None):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, method=method, headers={**H, **(head or {})}, data=body), timeout=60)
        return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()
    except Exception as e:  # noqa: BLE001
        return 0, {}, str(e).encode()


pre = {"Origin": "https://example.org", "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "x-client-id"}
s, h, b = call(V + "/route", "OPTIONS", pre)
(OUT / "cors.json").write_text(json.dumps({"options": [s, h], "status": call(V + "/status", head={"Origin": "https://example.org"})[1]}, indent=1))
rows = []
for a, z, x1, y1, x2, y2 in json.load(open("pipelines/travel/routes20.json")):
    row = {"from": a, "to": z}
    for costing in ("auto",):
        q = {"locations": [{"lon": x1, "lat": y1}, {"lon": x2, "lat": y2}], "costing": costing, "units": "km", "elevation_interval": 0}
        s, h, b = call(V + "/route?json=" + urllib.parse.quote(json.dumps(q)))
        if s == 200:
            t = json.loads(b)["trip"]; row["valhalla"] = {"km": t["summary"]["length"], "s": t["summary"]["time"], "shape": t["legs"][0]["shape"], "turns": len(t["legs"][0]["maneuvers"])}
            row["cors"] = h.get("access-control-allow-origin") or h.get("Access-Control-Allow-Origin")
            if len(rows) == 1: (OUT / "valhalla-sample.json").write_bytes(b)
        else: row["valhalla_error"] = [s, b[:200].decode("utf-8", "replace")]
    time.sleep(1.5)
    s, h, b = call(f"https://routing.openstreetmap.de/routed-car/route/v1/driving/{x1},{y1};{x2},{y2}?overview=full&geometries=polyline")
    if s == 200:
        r = json.loads(b)["routes"][0]; row["osrm"] = {"km": r["distance"] / 1000, "s": r["duration"], "shape": r["geometry"]}
    else: row["osrm_error"] = [s, b[:200].decode("utf-8", "replace")]
    rows.append(row); print(a, z, row.get("valhalla", {}).get("km"), row.get("osrm", {}).get("km")); time.sleep(1.5)
(OUT / "routes20.json").write_text(json.dumps(rows))
