"""Straight-line distance of every village to the nearest railway station and the nearest national highway.

python near.py AP.osm.pbf VILLAGES_FOLDER OUT.json      VILLAGES_FOLDER = out/units/villages of the base builder
Only two targets, because only these are mapped nearly completely. Villages whose place is not known are left out.
"""
import json, re, sys
from pathlib import Path
import numpy as np, osmium
from scipy.spatial import cKDTree

pbf, folder, out = sys.argv[1:4]
K = np.array([111.32 * np.cos(np.radians(16.0)), 110.6])  # km per degree in the middle of the state, error below 2 % anywhere in it
stations, ways, date = [], [], ""


class H(osmium.SimpleHandler):
    def node(self, n):
        if n.tags.get("railway") in ("station", "halt") and n.tags.get("station") not in ("subway", "light_rail", "miniature") and not n.tags.get("disused"):
            stations.append((n.location.lon, n.location.lat))

    def way(self, w):
        if w.tags.get("highway") in ("motorway", "trunk", "primary") and re.search(r"\bNH", w.tags.get("ref", "")):
            try:
                ways.append([(n.lon, n.lat) for n in w.nodes])
            except osmium.InvalidLocationError:
                pass
        elif w.tags.get("railway") == "station":
            try:
                p = [(n.lon, n.lat) for n in w.nodes]
                stations.append(tuple(np.mean(p, axis=0)))
            except osmium.InvalidLocationError:
                pass


h = osmium.io.Reader(pbf).header(); date = h.get("osmosis_replication_timestamp") or h.get("timestamp") or ""
H().apply_file(pbf, locations=True)
road = []
for w in ways:  # a point every 100 m or closer
    p = np.array(w) * K
    for a, b in zip(p, p[1:]):
        n = max(1, int(np.hypot(*(b - a)) / 0.1)); road.append(a + (b - a) * np.linspace(0, 1, n, endpoint=False)[:, None])
road = np.vstack(road); st = np.array(stations) * K
ids, xy, skipped = [], [], 0
for f in sorted(Path(folder).glob("*.json")):
    for u in json.loads(f.read_text("utf-8"))["units"]:
        if not u.get("area_km2"):
            skipped += 1; continue
        ids.append(u["id"][2:]); xy.append(u["centre"])
xy = np.array(xy) * K
a, b = cKDTree(st).query(xy)[0], cKDTree(road).query(xy)[0]
print("stations", len(st), "highway pieces", len(ways), "villages", len(ids), "without a known place", skipped, "extract", date)
print("station km: median", round(float(np.median(a)), 1), "max", round(float(a.max()), 1), "| highway km: median", round(float(np.median(b)), 1), "max", round(float(b.max()), 1))
json.dump({"extract": date, "stations": len(st), "villages": {i: [round(float(x), 1), round(float(y), 1)] for i, x, y in zip(ids, a, b)}}, open(out, "w"))
