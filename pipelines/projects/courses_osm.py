"""Roads, railways, canals, stations and settlements of the cleaned map extract as one small file for courses.py.

    python -m pipelines.projects.courses_osm work/ap.osm.pbf work/net.pkl.gz        (ap.osm.pbf: release `tiles`)

A way: (id, sort, tags, [(lon, lat) ...]) with corners in millionths of a degree, so that two ways that share a corner share the pair.
"""
from __future__ import annotations
import gzip, pickle, sys
from collections import Counter
import osmium
import osmium.filter

ROAD = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified"}
ROAD |= {f"{r}_link" for r in ROAD}
RAIL = {"rail", "construction", "proposed", "light_rail", "subway"}
KEEP = ("ref", "name", "name:en", "alt_name", "official_name", "old_ref", "int_ref", "highway", "railway", "waterway", "construction", "proposed", "oneway", "bridge", "junction", "service", "usage",
        "electrified", "tracks", "gauge", "lanes", "tunnel", "ref:old", "network", "intermittent")


def run(source: str, target: str) -> None:
    ways, points, routes, areas = [], [], [], []
    seen = Counter()
    for o in osmium.FileProcessor(source).with_locations().with_filter(osmium.filter.KeyFilter("highway", "railway", "waterway", "place", "barrier", "water", "natural", "man_made", "route")):
        t = {x.k: x.v for x in o.tags}
        if not t:
            continue
        if o.is_node():
            if "place" in t or t.get("railway") in {"station", "halt", "junction", "yard", "stop"} or t.get("highway") == "milestone" or t.get("barrier") == "toll_booth":
                points.append((o.id, (round(o.lon * 1e6), round(o.lat * 1e6)), {k: v for k, v in t.items() if k.startswith(("name", "place", "railway", "ref", "alt_name", "highway", "barrier", "distance"))}))
        elif o.is_way():
            h, r, w = t.get("highway"), t.get("railway"), t.get("waterway")
            sort = "road" if h in ROAD or h in {"construction", "proposed"} else "rail" if r in RAIL else "water" if w in {"canal", "river", "ditch", "drain", "stream"} and (w in {"canal", "river"} or "name" in t) else None
            pts = [(round(n.lon * 1e6), round(n.lat * 1e6)) for n in o.nodes if n.location.valid()]
            if sort and len(pts) > 1:
                ways.append((o.id, sort, {k: t[k] for k in KEEP if k in t}, pts)); seen[sort] += 1
            elif pts and (t.get("railway") == "station" or "place" in t or w == "dam" or t.get("water") == "reservoir" or t.get("natural") == "water" and "name" in t or t.get("man_made") == "pumping_station"):
                lon, lat = (sum(p[i] for p in pts) // len(pts) for i in (0, 1))
                areas.append((o.id, (lon, lat), {k: v for k, v in t.items() if k.startswith(("name", "place", "railway", "waterway", "water", "natural", "man_made"))}))
        elif o.is_relation() and (t.get("type") == "waterway" or t.get("route") in {"road", "railway"}):
            routes.append((o.id, {k: v for k, v in t.items() if k in KEEP or k in ("type", "route")}, [m.ref for m in o.members if m.type == "w"]))
    with gzip.open(target, "wb", 4) as f:
        pickle.dump({"ways": ways, "points": points, "routes": routes, "areas": areas}, f, protocol=5)
    print(dict(seen), len(points), "points", len(routes), "routes", len(areas), "areas")


if __name__ == "__main__":
    run(*sys.argv[1:3])
