"""Runs the no-label filter over a whole OpenStreetMap file.

    python -m pipelines.common.osm_filter IN.osm.pbf OUT.osm.pbf

Three passes: (1) find what the rules hit and the areas that must be cleared, (2) find what lies inside those areas,
(3) write the rest. Needs: osmium (pyosmium 4), shapely.

Other builders: `areas = cut_areas(raw_pbf)` gives the areas to be cleared, `areas.hit(geometry)` tells whether something
(a building footprint, a point) lies in one. KEEP THEM IN MEMORY. Never write them to a file, artifact, cache or log:
a list of these areas is exactly what must not be published. Take the raw extract again in the same job instead.
"""
from __future__ import annotations
import sys
from collections import Counter
from pathlib import Path
import osmium
import osmium.filter
import shapely
from shapely import STRtree, wkb
from .no_label import NoLabel, NAME_KEYS, SETTLEMENTS, without_border_names, without_contacts, without_home_names

BUFFER_M = {"nuclear": 1000.0}      # entry 28 of the official list asks for 1 km around these deposits
DEFAULT_BUFFER_M = 25.0             # gates and walls
KEPT_ROADS = {"motorway", "trunk", "primary", "secondary", "tertiary", "motorway_link", "trunk_link", "primary_link",
              "secondary_link", "tertiary_link"}
NAMED_LINES = ("highway", "railway", "waterway")


class Areas:
    def __init__(self, polygons: list):
        self.polygons = polygons
        self.tree = STRtree(polygons)

    def __len__(self) -> int:
        return len(self.polygons)

    def points_inside(self, lons, lats):
        """Boolean array: which of these points lie in an area."""
        import numpy as np
        inside = np.zeros(len(lons), bool)
        if self.polygons and len(lons):
            inside[self.tree.query(shapely.points(lons, lats), predicate="intersects")[0]] = True
        return inside

    def hit(self, geometry) -> bool:
        """True if the middle of the geometry, or more than half of it, lies in one of the areas."""
        if not self.polygons:
            return False
        if len(self.tree.query(geometry.representative_point(), predicate="intersects")):
            return True
        near = self.tree.query(geometry, predicate="intersects")
        return bool(len(near)) and geometry.area > 0 and sum(geometry.intersection(self.polygons[i]).area for i in near) > geometry.area / 2


def cut_areas(path: str | Path, rules: NoLabel | None = None) -> Areas:
    rules = rules or NoLabel()
    make, found = osmium.geom.WKBFactory(), []
    for a in osmium.FileProcessor(str(path)).with_areas().with_filter(osmium.filter.EmptyTagFilter()):
        if not a.is_area():
            continue
        v = rules.verdict({t.k: t.v for t in a.tags})
        if not v.cut:
            continue
        try:
            g = shapely.make_valid(wkb.loads(make.create_multipolygon(a), hex=True))
        except RuntimeError:
            continue
        metres = max((BUFFER_M.get(x, DEFAULT_BUFFER_M) for x in v.groups), default=DEFAULT_BUFFER_M) if v.by_tag else DEFAULT_BUFFER_M
        found.append(g.buffer(metres / 109_000))
    return Areas(found)


def _inside(tags: dict[str, str]) -> dict[str, str] | None:
    """What remains of a feature that lies in a cleared area: only land, water and through roads, without names."""
    if tags.get("boundary") == "administrative" and "admin_level" in tags:
        return tags                                     # a district line is not a feature of the place
    keep = (tags.get("highway") in KEPT_ROADS or (tags.get("railway") == "rail" and "service" not in tags)
            or tags.get("natural") in {"water", "coastline", "beach", "wetland"} or tags.get("waterway") in {"river", "stream", "canal"})
    if not keep:
        return None
    return {k: v for k, v in tags.items() if not NAME_KEYS.match(k)}


def _keeps_name(tags: dict[str, str]) -> bool:
    """Settlements, districts and waters keep their name when only a part of them touches a cleared area."""
    return (tags.get("place") in SETTLEMENTS or tags.get("boundary") == "administrative"
            or tags.get("natural") in {"water", "coastline", "beach", "wetland"} or "waterway" in tags)


def touching(path: str, areas: Areas) -> set[tuple[str, int]]:
    """Named ways and relations that touch a cleared area anywhere, also when no corner of them lies inside. They lose their names:
    a tile shows a name in the middle of a piece, and that middle can lie inside although most of the way does not."""
    make, found = osmium.geom.WKBFactory(), set()
    if not len(areas):
        return found
    for o in osmium.FileProcessor(path).with_areas().with_filter(osmium.filter.EmptyTagFilter()):
        if o.is_area():
            key = ("w" if o.from_way() else "r", o.orig_id())
        elif o.is_way():
            key = ("w", o.id)
        else:
            continue
        tags = {t.k: t.v for t in o.tags}
        if key in found or _keeps_name(tags) or not any(NAME_KEYS.match(k) for k in tags):
            continue
        try:
            g = wkb.loads(make.create_multipolygon(o) if o.is_area() else make.create_linestring(o), hex=True)
        except RuntimeError:
            continue
        if len(areas.tree.query(g, predicate="intersects")):
            found.add(key)
    return found


def run(source: str, target: str) -> Counter:
    rules, count = NoLabel(), Counter()
    areas = cut_areas(source, rules)
    count["areas"] = len(areas)
    # nodes inside
    import numpy as np
    inside_nodes: set[int] = set()
    ids, lon, lat = [], [], []

    def flush():
        if ids:
            hit = areas.points_inside(np.array(lon), np.array(lat))
            inside_nodes.update(np.array(ids)[hit].tolist())
            ids.clear(); lon.clear(); lat.clear()
    if len(areas):
        for n in osmium.FileProcessor(source, osmium.osm.NODE):
            ids.append(n.id); lon.append(n.lon); lat.append(n.lat)
            if len(ids) >= 500_000:
                flush()
        flush()
    inside_ways: set[int] = set()
    if inside_nodes:
        for w in osmium.FileProcessor(source, osmium.osm.WAY):
            refs = [r.ref for r in w.nodes]
            if refs and 2 * sum(r in inside_nodes for r in refs) > len(refs):
                inside_ways.add(w.id)

    touched = touching(source, areas)

    Path(target).unlink(missing_ok=True)
    gone: set[tuple[str, int]] = set()
    with osmium.SimpleWriter(target) as out:
        # what has no tags goes straight to the file, without Python
        for o in osmium.FileProcessor(source).with_filter(osmium.filter.EmptyTagFilter()).handler_for_filtered(out):
            kind = o.type_str()
            tags = {t.k: t.v for t in o.tags}
            is_inside = (kind == "n" and o.id in inside_nodes) or (kind == "w" and o.id in inside_ways)
            if kind == "r" and tags.get("type") in {"multipolygon", "site", "boundary", "building"}:
                ways = [m.ref for m in o.members if m.type == "w"]
                is_inside = bool(ways) and 2 * sum(w in inside_ways for w in ways) > len(ways)
            if not tags and not (kind != "n" and is_inside):
                out.add(o)
                continue
            v = rules.verdict(tags, f"{kind}{o.id}")
            for g in v.groups:
                count[f"rule {g}"] += 1
            if v.drop:
                new = None
            else:
                new = without_home_names(without_border_names(without_contacts({k: x for k, x in tags.items() if k not in v.strip})))
                if is_inside:
                    count["inside an area"] += 1
                    new = _inside(new)
                elif (kind, o.id) in touched:
                    new = {k: x for k, x in new.items() if not NAME_KEYS.match(k)}
            if new is None:
                if kind == "n":
                    out.add(o.replace(tags={}))         # the point may be a corner of a road
                elif kind == "w":
                    gone.add(("w", o.id))
                    out.add(o.replace(tags={}))         # may be part of a coast or of a district line
                continue
            out.add(o if len(new) == len(tags) else o.replace(tags=new))
    count["written"] = 1
    return count


def leaks(path: str | Path) -> Counter:
    """Second look at a finished file with the same rules. Must be empty."""
    rules, bad = NoLabel(), Counter()
    for o in osmium.FileProcessor(str(path)).with_filter(osmium.filter.EmptyTagFilter()):
        v = rules.verdict({t.k: t.v for t in o.tags})
        if v.drop or v.strip:
            bad.update(v.groups or {"attributes"})
    return bad


def again(src: str | Path, dst: str | Path) -> int:
    """Quick pass over a file that was cleaned with older rules: an object that the rules of today refuse loses all its tags (one to two minutes)."""
    rules, n = NoLabel(), 0
    with osmium.SimpleWriter(str(dst), overwrite=True) as w:
        for o in osmium.FileProcessor(str(src)).with_filter(osmium.filter.EmptyTagFilter()).handler_for_filtered(w):
            if ((v := rules.verdict({t.k: t.v for t in o.tags})).drop or v.strip): o, n = o.replace(tags={}), n + 1
            w.add(o)
    return n


if __name__ == "__main__":
    totals = run(sys.argv[1], sys.argv[2])
    for k, n in sorted(totals.items()):
        if k.startswith("rule"):
            print(f"{k}: {'some' if n else 'none'}")   # totals per group could hint at places: say only that the rule worked
    left = leaks(sys.argv[2])
    print("left over after filtering:", sum(left.values()))
    sys.exit(1 if left else 0)
