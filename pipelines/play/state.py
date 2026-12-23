"""Plain drawing of the state for the puzzle: district outlines and the big rivers, small enough for an old phone.

python pipelines/play/state.py TILES/india.pmtiles   ->  out/play/state.json
Form: {"districts": [{"id", "rings": [[lon, lat, dlon, dlat, ...]]}], "rivers": [{"name", "lines": [[...]]}]}, all in 1/1000 degree, first point then steps.
"""
import gzip, json, math, sys
from collections import defaultdict
from pathlib import Path

import mapbox_vector_tile
from pmtiles.reader import MmapSource, Reader
from shapely.geometry import LineString, MultiLineString, Polygon, shape
from shapely.ops import linemerge, unary_union

ROOT = Path(__file__).resolve().parents[2] / "out"
TOL = 0.006  # degrees, about 650 m: one pixel on a phone
RIVERS = {"godavari": ("Godavari", "Godavari River"), "krishna": ("Krishna", "Krishna River"), "penna": ("Penna", "Penna River", "Penneru", "Pennar"),
          "tungabhadra": ("Tungabhadra", "Tungabhadra River"), "vamsadhara": ("Vamsadhara", "Vamsadhara River", "Vamshadhara")}


def pack(line):
    out, x0, y0 = [], 0, 0
    for x, y in line:
        x, y = round(x * 1000), round(y * 1000)
        if not out or (x, y) != (x0, y0):
            out += [x - x0, y - y0]
        x0, y0 = x, y
    return out


def districts():
    """Every ring on its own: neighbours then differ by less than half a pixel, which the drawn line covers."""
    out = []
    for f in json.loads((ROOT / "units/districts.geojson").read_text("utf-8"))["features"]:
        geo, rings = f["geometry"], []
        for poly in geo["coordinates"] if geo["type"] == "MultiPolygon" else [geo["coordinates"]]:
            for ring in poly:
                if Polygon(ring).area < 0.0015:
                    continue  # islets below about 18 km2
                h = len(ring) // 2
                rings.append(pack(list(LineString(ring[:h + 1]).simplify(TOL).coords) + list(LineString(ring[h:]).simplify(TOL).coords)[1:]))
        out.append({"id": f["properties"]["id"], "rings": rings})
    return out


def rivers(tiles, inside):
    reader, z = Reader(MmapSource(open(tiles, "rb"))), 7
    n = 2 ** z
    x_of, y_of = lambda lon: (lon + 180) / 360 * n, lambda lat: (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    found = defaultdict(list)
    for tx in range(int(x_of(76.5)), int(x_of(85)) + 1):
        for ty in range(int(y_of(19.3)), int(y_of(12.4)) + 1):
            body = reader.get(z, tx, ty)
            if not body:
                continue
            layer = mapbox_vector_tile.decode(gzip.decompress(body), default_options={"y_coord_down": True}).get("water")
            for f in layer["features"] if layer else []:
                who = next((k for k, names in RIVERS.items() if f["properties"].get("en") in names), None)
                if not who or "Line" not in f["geometry"]["type"]:
                    continue
                e, c = layer["extent"], f["geometry"]["coordinates"]
                for line in c if f["geometry"]["type"].startswith("Multi") else [c]:
                    pts = [((tx + x / e) / n * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (ty + y / e) / n))))) for x, y in line if -8 <= x <= e + 8 and -8 <= y <= e + 8]
                    if len(pts) > 1:
                        found[who].append(LineString(pts))
    out = []
    for who, lines in sorted(found.items()):
        whole = unary_union(lines).intersection(inside)
        whole = linemerge(whole) if isinstance(whole, MultiLineString) else whole
        parts = [p.simplify(TOL) for p in getattr(whole, "geoms", [whole]) if p.length > 0.05]
        out.append({"name": who, "lines": [pack(p.coords) for p in parts]})
        print(who, len(parts), "lines", round(sum(p.length for p in parts), 2), "degrees")
    return out


units = districts()
state = unary_union([shape(f["geometry"]).buffer(0) for f in json.loads((ROOT / "units/districts.geojson").read_text("utf-8"))["features"]])
body = {"as_of": "2026-12-23", "sources": ["src:osm"], "districts": units, "rivers": rivers(sys.argv[1], state.buffer(0.01))}
assert len(units) == 28
(ROOT / "play").mkdir(exist_ok=True)
(ROOT / "play/state.json").write_text(json.dumps(body, separators=(",", ":")), "utf-8")
print((ROOT / "play/state.json").stat().st_size, "bytes")
