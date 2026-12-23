"""Writes out/catalog.d/travel.json."""
import json
from pathlib import Path
OUT = Path(__file__).resolve().parents[2] / "out"; OSM = "OpenStreetMap contributors (ODbL 1.0)"
rows = [(f"travel-along-{f.stem}", f, OSM, ["src:osm"]) for f in sorted((OUT / "travel/along").glob("*.json"))]
rows += [("travel-places", OUT / "travel/places.json", OSM, ["src:osm"]),
         ("travel-sights", OUT / "travel/sights.json", OSM + "; Wikidata (CC0); pictures: Wikimedia Commons, author and licence beside each picture", ["src:osm", "src:wikidata", "src:wikipedia", "src:commons"]),
         ("travel-bus", OUT / "travel/bus.json", "Mobility Database, feed mdb-3050 (single figures)", ["src:apsrtc-gtfs"]),
         ("travel-limits", OUT / "travel/limits.json", "as named at each entry", ["src:deccan-chronicle", "src:air-news"]),
         ("travel-trips", OUT / "travel/trips.json", OSM, ["src:osm", "src:wikidata"])]
rows = [r for r in rows if r[1].exists()]
(OUT / "catalog.d/travel.json").write_text(json.dumps([{"id": i, "type": "json", "path": "data/" + f.relative_to(OUT).as_posix(), "bytes": f.stat().st_size, "attribution": a, "sources": s, "built_at": "2026-12-23"} for i, f, a, s in rows], ensure_ascii=False, indent=1), "utf-8")
print(len(rows))
