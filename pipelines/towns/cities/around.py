"""Outline of each town and of its mandal, so that the card can say by itself what lies in the town, in its mandal and near it: out/cities/around/<code>.json

    python pipelines/towns/cities/around.py FOLDER_WITH_TILES      (units.pmtiles of the release `tiles`; for all towns of out/units/towns.json; run it after a new build of the units or of out/towns)
{"id", "name", "district", "mandal"?: {"id", "en", "te"}, "town": [rings], "land": [rings of the mandal]}; a ring is a flat list of whole numbers, 1/10000 degree: first point, then steps. Holes are left out.
`town` = municipal limit and connected built-up area together.
"""
import gzip, json, math, sys
from collections import defaultdict
from pathlib import Path
import mapbox_vector_tile as mvt
import shapely
from pmtiles.reader import MmapSource, Reader
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[3]
OUT, Z = ROOT / "out/cities/around", 10
read = lambda p: json.loads((ROOT / "out" / p).read_text("utf-8"))  # noqa: E731
r = Reader(MmapSource((Path(sys.argv[1]) / "units.pmtiles").open("rb")))
N = 2 ** Z


def tile(lon, lat): return int((lon + 180) / 360 * N), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * N)


parts, group = {"mandal": defaultdict(list), "town": defaultdict(list)}, {}
(x0, y1), (x1, y0) = tile(76.7, 12.6), tile(84.85, 19.25)
for x in range(x0, x1 + 1):
    for y in range(y0, y1 + 1):
        raw = r.get(Z, x, y)
        if not raw: continue
        for name, layer in mvt.decode(gzip.decompress(raw), default_options={"y_coord_down": True}).items():
            if name not in parts: continue
            e = layer["extent"]
            for f in layer["features"]:
                g = shape(f["geometry"])
                if g.geom_type not in ("Polygon", "MultiPolygon"): continue
                g = shapely.transform(g, lambda p: [[(x + a / e) / N * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + b / e) / N))))] for a, b in p])
                p = f["properties"]; parts[name][p["id"]].append(shapely.make_valid(g))
                for m in str(p.get("with") or "").split(","):
                    if m: group[m.strip()] = p["id"]


def whole(name, i):
    got = parts[name].get(i) or parts[name].get(group.get(i, ""))
    return shapely.union_all(got).buffer(.0002).buffer(-.0002) if got else None


def rings(g, tolerance):
    out = []
    for p in getattr(g.simplify(tolerance), "geoms", [g.simplify(tolerance)]):
        if p.geom_type != "Polygon" or p.is_empty: continue
        pts, was, flat = [(round(a * 1e4), round(b * 1e4)) for a, b in p.exterior.coords], (0, 0), []
        for q in pts:
            if flat and q == was: continue
            flat += [q[0] - was[0], q[1] - was[1]]; was = q
        if len(flat) >= 8: out.append(flat)
    return sorted(out, key=len, reverse=True)[:12]


built = {f["properties"]["id"]: shapely.make_valid(shape(f["geometry"])) for f in read("towns/areas.geojson")["features"]}
mandals = {m["id"]: m for m in read("units/mandals.json")["units"]}
OUT.mkdir(parents=True, exist_ok=True)
missing, total = [], 0
extra = [{"id": t["id"], "name": t["name"], "parent": t["district"], "mandal": None, "centre": t["at"]} for t in read("towns/index.json") if t["id"].startswith("t:x-")]   # no municipal body: only the built-up area counts
for t in read("units/towns.json")["units"] + extra:
    limit, area, land = whole("town", t["id"]), built.get(t["id"]), t["mandal"] and whole("mandal", t["mandal"])
    town = shapely.union_all([g for g in (limit, area) if g is not None])
    if t["mandal"] and (limit is None or area is None or land is None): missing.append((t["name"]["en"], "limit" * (limit is None), "area" * (area is None), "mandal" * (land is None)))
    if town.is_empty: continue
    m = mandals.get(t["mandal"])
    s = json.dumps({"id": t["id"], "name": t["name"], "district": t["parent"], **({"mandal": {"id": m["id"], **m["name"]}} if m else {}), "town": rings(town, .0004), "land": rings(land, .0012) if land is not None else []}, ensure_ascii=False, separators=(",", ":"))
    (OUT / f"{t['id'][2:]}.json").write_text(s + "\n", "utf-8"); total += len(s)
    if land is not None and not land.buffer(.003).contains(shapely.Point(t["centre"])): print("centre outside its mandal:", t["name"]["en"])
print(len(list(OUT.glob("*.json"))), "towns,", total // 1024, "KB; not found:", missing)
