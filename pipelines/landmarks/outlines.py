"""Outlines of OpenStreetMap around each candidate and all places with its name (from our own cleaned extract).
python -m pipelines.landmarks.outlines CANDIDATES.json AP.osm.pbf OUT"""
import json, math, re, sys
from pathlib import Path
import osmium

cands = json.load(open(sys.argv[1])); out = Path(sys.argv[3])

# two passes, first names anywhere, then everything around the places
class Names(osmium.SimpleHandler):
    def __init__(self):
        super().__init__(); self.hit = {c["id"]: [] for c in cands}; self.rx = [(c["id"], re.compile(c["osm"], re.I)) for c in cands]
    def see(self, o, kind, at):
        n = " ".join(filter(None, (o.tags.get("name"), o.tags.get("name:en"), o.tags.get("alt_name"))))
        if not n or not at: return
        for i, rx in self.rx:
            if rx.search(n) and len(self.hit[i]) < 60 and not (o.tags.get("highway") and "bridge" not in o.tags): self.hit[i].append({"id": f"{kind}{o.id}", "at": at, "tags": dict(o.tags)})
    def node(self, o): self.see(o, "n", [round(o.location.lon, 6), round(o.location.lat, 6)] if o.tags else None)
    def way(self, o):
        if not o.tags.get("name"): return
        p = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
        self.see(o, "w", [round(sum(a) / len(p), 6) for a in zip(*p)] if p else None)


names = Names(); names.apply_file(sys.argv[2], locations=True)
KEEP = ("building", "building:part", "historic", "amenity", "barrier", "man_made", "tourism", "bridge", "waterway", "natural", "leisure", "tower:type", "heritage", "religion", "highway", "railway", "landuse", "water")
spots = []
for c in cands:
    pts = [c["at"]] if c["at"] else [h["at"] for h in names.hit[c["id"]][:6]]
    spots += [(c, p) for p in pts]
grid = {}
for k, (c, p) in enumerate(spots):
    r = c["radius"] / 111000
    for i in range(math.floor((p[0] - r) * 50), math.floor((p[0] + r) * 50) + 1):
        for j in range(math.floor((p[1] - r) * 50), math.floor((p[1] + r) * 50) + 1): grid.setdefault((i, j), []).append(k)
near = [[] for _ in spots]


class Around(osmium.SimpleHandler):
    def put(self, o, kind, p):
        if not any(k in o.tags for k in KEEP): return
        done = set()
        for q in p:
            for k in grid.get((math.floor(q[0] * 50), math.floor(q[1] * 50)), ()):
                if k in done: continue
                c, at = spots[k]; mx = 111320 * math.cos(math.radians(at[1]))
                if math.hypot((q[0] - at[0]) * mx, (q[1] - at[1]) * 110600) <= c["radius"]:
                    done.add(k)
                    near[k].append({"id": f"{kind}{o.id}", "tags": {a: b for a, b in dict(o.tags).items() if not a.startswith(("addr", "source", "contact", "wiki"))},
                                    "xy": [[round((v[0] - at[0]) * mx, 1), round((v[1] - at[1]) * 110600, 1)] for v in p[:80]]})
    def node(self, o):
        if o.tags: self.put(o, "n", [(o.location.lon, o.location.lat)])
    def way(self, o):
        if o.tags: self.put(o, "w", [(n.lon, n.lat) for n in o.nodes if n.location.valid()])


Around().apply_file(sys.argv[2], locations=True)

for c in cands:
    d = out / c["id"]; d.mkdir(parents=True, exist_ok=True)
    json.dump({"names": names.hit[c["id"]], "around": [{"origin": p, "features": near[k]} for k, (x, p) in enumerate(spots) if x is c]}, open(d / "osm.json", "w"), ensure_ascii=False, separators=(",", ":"))
