"""Outlines of OpenStreetMap around each candidate (from our own cleaned extract), in metres from its point. One pass.
python -m pipelines.landmarks.outlines CANDIDATES.json AP.osm.pbf OUT"""
import json, math, sys
from pathlib import Path
import osmium

cands = json.load(open(sys.argv[1])); out = Path(sys.argv[3])
KEEP = ("building", "building:part", "historic", "amenity", "barrier", "man_made", "tourism", "bridge", "waterway", "natural", "leisure", "tower:type", "heritage", "religion", "highway", "railway", "landuse", "water")
grid, near = {}, [[] for _ in cands]
for k, c in enumerate(cands):
    r = c["radius"] / 100000
    for i in range(math.floor((c["at"][0] - r) * 50), math.floor((c["at"][0] + r) * 50) + 1):
        for j in range(math.floor((c["at"][1] - r) * 50), math.floor((c["at"][1] + r) * 50) + 1): grid.setdefault((i, j), []).append(k)


class Around(osmium.SimpleHandler):
    def put(self, o, kind, p):
        done, tags = set(), None
        for q in p:
            for k in grid.get((math.floor(q[0] * 50), math.floor(q[1] * 50)), ()):
                if k in done: continue
                c, at = cands[k], cands[k]["at"]; mx = 111320 * math.cos(math.radians(at[1]))
                if math.hypot((q[0] - at[0]) * mx, (q[1] - at[1]) * 110600) > c["radius"]: continue
                done.add(k); tags = tags or {a: b for a, b in dict(o.tags).items() if not a.startswith(("addr", "source", "contact", "wiki"))}
                near[k].append({"id": f"{kind}{o.id}", "tags": tags, "xy": [[round((v[0] - at[0]) * mx, 1), round((v[1] - at[1]) * 110600, 1)] for v in p[:120]]})
    def node(self, o):
        if o.tags and any(k in o.tags for k in KEEP): self.put(o, "n", [(o.location.lon, o.location.lat)])
    def way(self, o):
        if o.tags and any(k in o.tags for k in KEEP): self.put(o, "w", [(n.lon, n.lat) for n in o.nodes if n.location.valid()])


Around().apply_file(sys.argv[2], locations=True)
for k, c in enumerate(cands):
    d = out / c["id"]; d.mkdir(parents=True, exist_ok=True)
    json.dump({"around": [{"origin": c["at"], "features": near[k]}]}, open(d / "osm.json", "w"), ensure_ascii=False, separators=(",", ":"))
