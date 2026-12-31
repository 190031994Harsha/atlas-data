"""Mandal and district of every town in places.json.   PYTHONPATH=. python pipelines/travel/places_units.py work/units.pmtiles (from the release `tiles`)
Writes out/travel/places-units.json: {"units": {id: [English, Telugu]}, "at": {id of the place: [mandal or null, district]}}. The point of the place lies in the outline; towns outside the state are left out."""
import gzip, json, math, sys
from pathlib import Path
import mapbox_vector_tile, shapely
from pmtiles.reader import MmapSource, Reader
OUT = Path(__file__).resolve().parents[2] / "out"; Z = 12
name = {u["id"]: [u["name"].get("en", ""), u["name"].get("te", "")] for f in ("mandals", "districts") for u in json.loads((OUT / f"units/{f}.json").read_text("utf-8"))["units"]}
up = {u["id"]: u["parent"] for u in json.loads((OUT / "units/mandals.json").read_text("utf-8"))["units"]}
at, units = {}, {}
with open(sys.argv[1], "rb") as f:
    r = Reader(MmapSource(f))
    for lon, lat, *_r, ident in json.loads((OUT / "travel/places.json").read_text("utf-8"))["items"]:
        s = math.sin(math.radians(lat)); x, y = (lon + 180) / 360 * 2 ** Z, (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * 2 ** Z
        b = r.get(Z, int(x), int(y))
        if not b: continue
        t = mapbox_vector_tile.decode(gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b, default_options={"y_coord_down": True}); found = {}
        for layer in ("mandal", "district"):
            if layer in t:
                e = t[layer]["extent"]; p = shapely.Point((x % 1) * e, (y % 1) * e)
                found[layer] = next((q["properties"]["id"] for q in t[layer]["features"] if q["geometry"]["type"].endswith("Polygon") and shapely.make_valid(shapely.geometry.shape(q["geometry"])).covers(p)), None)
        m = found.get("mandal"); d = up.get(m) or found.get("district")
        if d: at[ident] = [m, d]; units.update({i: name[i] for i in (m, d) if i in name})
f = OUT / "travel/places-units.json"; f.write_text(json.dumps({"source": "src:osm", "units_source": "src:lgd", "units": dict(sorted(units.items())), "at": at}, ensure_ascii=False, separators=(",", ":")), "utf-8")
print(len(at), "towns", len(units), "units", sum(v[0] is None for v in at.values()), "without mandal", f.stat().st_size, "bytes")
