"""Things that stand in the landscape: power towers, wind turbines, water towers, chimneys, masts, lighthouses, street lamps, traffic lights, boats' piers.

Reads the cleaned OpenStreetMap extract of the release `tiles` (no-label rules already applied by `pipelines/base`), writes points without any
name, operator, voltage or other attribute: only what it is and how high. Lines of the power network are left out on purpose.
  python -m pipelines.scenery.scenery work/ap.osm.pbf work/scenery.pmtiles
"""
from __future__ import annotations
import collections, json, re, subprocess, sys
from pathlib import Path

KINDS = [  # (code, test)
    ("tower", lambda t: t.get("power") == "tower"),
    ("turbine", lambda t: t.get("generator:source") == "wind" or t.get("man_made") == "windpump"),
    ("water", lambda t: t.get("man_made") == "water_tower"),
    ("chimney", lambda t: t.get("man_made") == "chimney"),
    ("light", lambda t: t.get("man_made") == "lighthouse"),
    ("lamp", lambda t: t.get("highway") == "street_lamp"),
    ("signal", lambda t: t.get("highway") == "traffic_signals"),
]


def kind_of(tags: dict[str, str]) -> str | None:
    return next((k for k, test in KINDS if test(tags)), None)


def height_of(tags: dict[str, str]) -> int | None:
    m = re.match(r"^\s*(\d{1,3}(?:\.\d+)?)\s*(?:m|metres?)?\s*$", tags.get("height", "") or tags.get("generator:hub:height", ""))
    return round(float(m[1]) * 10) if m else None


def main(src: str, out: str) -> None:
    import osmium
    count: collections.Counter[str] = collections.Counter()
    lines = Path(out).with_suffix(".ndjson")
    lines.parent.mkdir(parents=True, exist_ok=True)
    with lines.open("w") as f:
        def put(tags, lon: float, lat: float) -> None:
            t = dict(tags)
            k = kind_of(t)
            if not k:
                return
            p = {"k": k}
            if h := height_of(t):
                p["h"] = h
            count[k] += 1
            f.write(json.dumps({"type": "Feature", "properties": p, "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]}}) + "\n")

        for o in osmium.FileProcessor(src).with_locations().with_filter(osmium.filter.KeyFilter("power", "man_made", "generator:source", "highway")):
            tags = {t.k: t.v for t in o.tags}
            if o.is_node():
                put(tags, o.location.lon, o.location.lat)
            elif o.is_way() and "highway" not in tags and kind_of(tags):
                pts = [n.location for n in o.nodes if n.location.valid()]
                if pts:
                    put(tags, sum(p.lon for p in pts) / len(pts), sum(p.lat for p in pts) / len(pts))
    print(dict(count))
    subprocess.run(["tippecanoe", "-q", "-f", "-o", out, "-l", "s", "-Z12", "-z14", "-r1", "--no-feature-limit", "--no-tile-size-limit",
                    "-n", "Scenery", "-A", "© OpenStreetMap contributors", str(lines)], check=True, timeout=900)
    print(Path(out).stat().st_size, "bytes")


if __name__ == "__main__":
    main(*sys.argv[1:3])
