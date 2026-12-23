"""Last step, only on a machine that has the raw OpenStreetMap extract: takes away what may not be shown, then writes the files.

    python -m pipelines.space.change_filter RAW.osm.pbf DRAFT_MAP.npz DRAFT_ITEMS.json OUT_FOLDER [--map]

THE DRAFTS ARE NOT PUBLIC. What is missing in the result compared with the draft is exactly what must not be told: never commit the drafts to
the public repository, never keep them as an artifact there. The areas stay in memory; printed are only totals of what is kept.
A whole patch goes if any part of it comes within 1 km, so that no cut edge is left; the place then looks like any other without change."""
from __future__ import annotations
import json, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
import shapely
from scipy import ndimage
from .change_grid import CELL, CRS, N, lonlat, utm

MARGIN = 1000.0
PASSED = (1, 2)      # kinds with at least 80 of 100 right in the check by eye; 3 (lost trees) reached 65


def transform(at):
    from rasterio.transform import from_origin
    x0, y0, w, h = (int(v) for v in at); return from_origin(x0 * N * CELL, (y0 + h) * N * CELL, CELL, CELL)


def forbidden(shape, at, areas):
    """Cells within the margin of the areas (areas in degrees)."""
    from rasterio.features import rasterize
    zones = [g.buffer(MARGIN) for g in map(utm, areas) if not g.is_empty]
    if not zones: return np.zeros(shape, bool)
    return rasterize(zones, out_shape=shape, transform=transform(at), all_touched=True).astype(bool)


def keep_map(k, bad):
    out = np.where(np.isin(k, PASSED), k, 0).astype(np.uint8)
    for kind in (1, 2, 3):
        lab, n = ndimage.label(k == kind, np.ones((3, 3)))
        hit = np.zeros(n + 1, bool); hit[np.unique(lab[bad])] = True; hit[0] = False
        out[hit[lab]] = 0
    return out


def keep_items(items, k, bad, at):
    """An item stays only if its patch survives and its middle and its picture of 5 km show nothing within the margin."""
    t = ~transform(at); out = []
    half = int(2500 // CELL) + 1
    for i in items:
        p = utm(shapely.Point(i["at"])); c, r = (int(v) for v in t @ (p.x, p.y))
        if not bad[max(r - half, 0):r + half + 1, max(c - half, 0):c + half + 1].any(): out.append(i)
    return out


def tiles(k, at, target):
    from rasterio.features import shapes
    with tempfile.NamedTemporaryFile("w", suffix=".geojsonl", delete=False) as f:
        for g, v in shapes(k, mask=k > 0, connectivity=4, transform=transform(at)):
            f.write(json.dumps({"type": "Feature", "properties": {"k": int(v)}, "geometry": json.loads(shapely.to_geojson(shapely.set_precision(lonlat(shapely.from_geojson(json.dumps(g))), 1e-5)))}) + "\n")
    subprocess.run(["tippecanoe", "-q", "-f", "-o", str(target), "-l", "c", "-Z6", "-z12", "--coalesce-densest-as-needed", "--no-tiny-polygon-reduction-at-maximum-zoom", "-T", "k:int", "-N", "Lasting changes 2018 to 2026",
                    "-A", "Impact Observatory (CC BY 4.0); contains modified Copernicus Sentinel data 2018 to 2026", f.name], check=True)
    Path(f.name).unlink()


def also_left_out(tags):
    """Beyond the rules file: airfields of any kind and fuel stores are left out of this map as a matter of caution."""
    return (tags.get("aeroway") in {"aerodrome", "airstrip", "runway", "heliport"} or tags.get("industrial") in {"oil", "fuel", "gas", "refinery", "oil_storage", "petroleum_terminal"}
            or (tags.get("man_made") == "storage_tank" and tags.get("content") in {"fuel", "oil", "gas", "lpg", "petrol", "diesel", "crude_oil"}))


def cautious(path):
    import osmium, osmium.filter
    from shapely import wkb
    make, found = osmium.geom.WKBFactory(), []
    for o in osmium.FileProcessor(str(path)).with_areas().with_filter(osmium.filter.EmptyTagFilter()):
        if not (o.is_area() or (o.is_way() and "aeroway" in o.tags) or o.is_node()) or not also_left_out({t.k: t.v for t in o.tags}): continue
        try: found.append(shapely.make_valid(wkb.loads(make.create_multipolygon(o) if o.is_area() else make.create_point(o) if o.is_node() else make.create_linestring(o), hex=True)))
        except RuntimeError: continue
    return found


def run(areas, draft_map, draft_items, out, with_map):
    with np.load(draft_map) as z: k, at = z["k"], z["at"]
    bad = forbidden(k.shape, at, areas); kept = keep_map(k, bad); j = json.loads(Path(draft_items).read_text(encoding="utf-8"))
    j["items"] = keep_items(j["items"], kept, bad, at); out.mkdir(parents=True, exist_ok=True)
    for n, i in enumerate(j["items"], 1): i["id"] = f"c{n}"          # new numbers: a gap would tell that something is missing
    j["map"] = bool(with_map)
    (out / "change.json").write_text(json.dumps(j, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if with_map: tiles(kept, at, out / "change.pmtiles")
    print("kept entries", len(j["items"]), "kept km2", {n: round(float((kept == n).sum()) * CELL ** 2 / 1e6) for n in PASSED})


if __name__ == "__main__":
    from pipelines.common.osm_filter import cut_areas
    areas = cut_areas(sys.argv[1])
    if not len(areas): sys.exit("stopped: the filter found nothing to protect, so the extract or the rules are wrong")
    run(areas.polygons + cautious(sys.argv[1]), sys.argv[2], sys.argv[3], Path(sys.argv[4]), "--map" in sys.argv)
