"""Writes out/catalog.d/travel.json.   python pipelines/travel/catalog.py [work/streets.pmtiles]      without the file the entry of the streets stays as it is"""
import json, sys
from pathlib import Path
OUT = Path(__file__).resolve().parents[2] / "out"; OSM = "OpenStreetMap contributors (ODbL 1.0)"
rows = [(f"travel-along-{f.stem}", f, OSM, ["src:osm"]) for f in sorted((OUT / "travel/along").glob("*.json"))]
rows += [("travel-places", OUT / "travel/places.json", OSM, ["src:osm"]),
         ("travel-sights", OUT / "travel/sights.json", OSM + "; Wikidata (CC0); pictures: Wikimedia Commons, author and licence beside each picture", ["src:osm", "src:wikidata", "src:wikipedia", "src:commons"]),
         ("travel-bus", OUT / "travel/bus.json", "Mobility Database, feed mdb-3050 (single figures)", ["src:apsrtc-gtfs"]),
         ("travel-limits", OUT / "travel/limits.json", "as named at each entry", ["src:deccan-chronicle", "src:air-news"]),
         ("travel-trips", OUT / "travel/trips.json", OSM, ["src:osm", "src:wikidata"]),
         ("travel-places-units", OUT / "travel/places-units.json", OSM + "; LGD", ["src:osm", "src:lgd"])]
rows = [r for r in rows if r[1].exists()]
NEW = {"travel-places-units": "2026-12-31"}; target = OUT / "catalog.d/travel.json"
items = [{"id": i, "type": "json", "path": "data/" + f.relative_to(OUT).as_posix(), "bytes": f.stat().st_size, "attribution": a, "sources": s, "built_at": NEW.get(i, "2026-12-23")} for i, f, a, s in rows]
streets = [r for r in json.loads(target.read_text("utf-8")) if r["id"] == "streets"]
if len(sys.argv) > 1:
    streets = [{"id": "streets", "type": "pmtiles", "path": "tiles/streets.pmtiles", "minzoom": 10, "maxzoom": 12, "bytes": Path(sys.argv[1]).stat().st_size, "attribution": OSM + "; heights: produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA; all rights reserved", "sources": ["src:osm", "src:copernicus-dem"], "built_at": "2026-12-31"}]
target.write_text(json.dumps(items + streets, ensure_ascii=False, indent=1), "utf-8")
print(len(items), len(streets))
