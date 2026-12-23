"""Reads two things from OpenStreetMap (our own `base.pmtiles`, zoom 11) that `out/` does not hold: where the main settlement of a mandal stands,
and which named river is near a place and (from our own `units.pmtiles`) in which mandal it lies. Result: `places_osm.json`, read by places.py.   python pipelines/play/places_osm.py base.pmtiles units.pmtiles
Needs: pmtiles, mapbox_vector_tile, shapely."""
import gzip, json, math, re, sys
from pathlib import Path
import mapbox_vector_tile
from pmtiles.reader import MmapSource, Reader
from shapely import STRtree
from shapely.geometry import Point, shape
sys.path.insert(0, str(Path(__file__).parent))
import places

Z, N = 11, 2 ** 11
# other spellings of the same river in the map -> the key in places.RIVERS
SAME = {"Kundu River": "Kundu", "Munneru River": "Munneru", "Kattaleru River": "Kattaleru", "Sabari River": "Sabari", "Penna River": "Penna", "Suvarnamukhi": None,
        "Gautami Godavari": "branch", "Vasishta Godavari": "branch", "Vainateyam Godavari": "branch", "Vainateya Godavari": "branch"}


def tile(lon, lat):
    return int((lon + 180) / 360 * N), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * N)


def key(s):
    return re.sub(r"[^a-z]", "", s.lower()).replace("th", "t").replace("ee", "i").replace("oo", "u").replace("aa", "a")


def mandals(path, at):
    """Place -> mandal, by the outlines in `units.pmtiles`; left out where several mandals share one outline."""
    reader, out = Reader(MmapSource(open(path, "rb"))), {}
    for i, (lon, lat) in at.items():
        x, y = tile(lon, lat)
        raw = reader.get(Z, x, y)
        layer = raw and mapbox_vector_tile.decode(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw, default_options={"y_coord_down": True}).get("mandal")
        if layer:
            fx = (lon + 180) / 360 * N - x
            fy = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * N - y
            pt = Point(fx * layer["extent"], fy * layer["extent"])
            hit = next((f["properties"] for f in layer["features"] if shape(f["geometry"]).buffer(0).contains(pt)), None)
            if hit and not hit.get("with"):
                out[i] = hit["id"]
    return out


def main(path, units):
    reader, rivers, names, towns = Reader(MmapSource(open(path, "rb"))), [], [], {}
    (x0, y1), (x1, y0) = tile(76.7, 12.5), tile(84.9, 19.2)
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            raw = reader.get(Z, x, y)
            if not raw:
                continue
            layers = mapbox_vector_tile.decode(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw, default_options={"y_coord_down": True})
            def walk(c, e):
                if isinstance(c[0], (int, float)):
                    return [(x + c[0] / e) / N * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + c[1] / e) / N))))]
                return [walk(q, e) for q in c]
            for name in ("water", "places"):
                for f in layers.get(name, {}).get("features", []):
                    p, g = f["properties"], {"type": f["geometry"]["type"], "coordinates": walk(f["geometry"]["coordinates"], layers[name]["extent"])}
                    n = p.get("name:en") or p.get("name")
                    if name == "places" and n:
                        towns.setdefault(key(n), []).append((p.get("population", 0), g["coordinates"]))
                    n = SAME.get(n, n)
                    if name == "water" and p.get("kind") == "river" and n in places.RIVERS:
                        rivers.append(shape(g)); names.append(n)
    ids, at, out, tree = [i for _, i, _ in places.pool()], {}, {"at": {}, "river": {}}, STRtree(rivers)
    for m in places.load("units/mandals.json")["units"]:
        if m["id"] in ids:
            b = m["bbox"]
            c = [t for t in towns.get(key(m["name"]["en"]), []) if b[0] - .03 < t[1][0] < b[2] + .03 and b[1] - .03 < t[1][1] < b[3] + .03]
            out["at"][m["id"]] = [round(v, 4) for v in max(c, key=lambda t: t[0])[1]]
    at = {**places.known(), **{i: {"at": p} for i, p in out["at"].items()}}
    for i in ids:
        pt = Point(at[i]["at"])
        near = [(rivers[k].distance(pt) * 108, names[k]) for k in tree.query(pt.buffer(.025))]
        if near and min(near)[0] < 2.5:
            d, n = min(near)
            out["river"][i] = ["Godavari" if n == "branch" and pt.y > 16.93 else n, round(d, 1)]      # above the barrage it is one river
    out["mandal"] = {i: i for i in ids if i.startswith("m:")} | mandals(units, {i: at[i]["at"] for i in ids if not i.startswith("m:")})
    (Path(__file__).parent / "places_osm.json").write_text(json.dumps(out, separators=(",", ":")), "utf-8")
    print(len(out["at"]), "mandal towns,", len(out["river"]), "places near a named river")


if __name__ == "__main__":
    main(*sys.argv[1:3])
