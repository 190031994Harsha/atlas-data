"""grid.npz -> skyline.pmtiles, zoom 7 to 13, layer s: one square per cell of a town or dense village, with a gap to its neighbours.
python pipelines/solid/skyline.py grid.npz skyline.pmtiles EXTRACT.osm.pbf
The extract must be a fresh one, not the cleaned one of the release: squares that touch an area which must stay empty are left out (rules/no_label.yaml, `cut`).
r roof share of the cell in percent, h height in dm (half the mean by roof area, half the height below which 85 % of the roofs lie), n buildings."""
import gzip, json, sys
from pathlib import Path
import numpy as np

EXTENT = 4096
B = 18       # the squares of grid.npz are tiles of this zoom, 147 m wide
DENSE = .10   # roof share from which a square of 290 m belongs to a town or dense village
# zoom: cells along a tile, roofs (m2) a place needs, roof share a cell needs, most cells in a tile
ZOOMS = {7: (128, 700_000, .08, 150), 8: (128, 400_000, .08, 150), 9: (64, 150_000, .08, 260), 10: (64, 40_000, .04, 380), 11: (32, 20_000, .04, 380), 12: (32, 12_000, .04, 400), 13: (32, 12_000, .04, 700)}


def places(x, y, a, dense=DENSE):
    """Number of the connected dense place of every square (0 = none) and the roof area of each place. Judged in squares of 290 m."""
    from scipy.ndimage import label
    y, x = y // 2, x // 2; y0, x0 = y.min(), x.min(); m = np.zeros((y.max() - y0 + 1, x.max() - x0 + 1)); np.add.at(m, (y - y0, x - x0), a)
    p = label(m / ground((np.arange(len(m)) + y0 + .5) * 2)[:, None] / 4 >= dense, np.ones((3, 3)))[0][y - y0, x - x0]
    size = np.bincount(p, a); size[0] = 0
    return p, size


def ground(y):
    """m2 of a square of zoom B in row y"""
    lat = np.arctan(np.sinh(np.pi * (1 - 2 * (y + .5) / 2**B)))
    return (40075016.686 * np.cos(lat) / 2**B) ** 2


def official(x, y, p, size, centres):
    """The largest dense place within 5 km of the centre of each municipal town: shown at every zoom, however small."""
    keep = np.zeros(len(size), bool)
    for lon, lat in centres:
        cx = (lon + 180) / 360 * 2**B; cy = (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * 2**B
        near = np.unique(p[np.hypot(x - cx, y - cy) * ground(cy) ** .5 < 5000])
        if len(near): keep[near[size[near].argmax()]] = True
    keep[0] = False
    return keep


def cells(g, z, p, size, town_place):
    """Kept cells of one zoom: columns x, y (cell numbers), r, h, n"""
    div, need, share, most = ZOOMS[z]; s = 2 ** (B - z) // div
    town = (size[p] >= need) | town_place[p]; key, back = np.unique((g["y"] // s).astype("i8") << 32 | g["x"] // s, return_inverse=True)
    add = lambda v: np.bincount(back, v, len(key))
    a, km = add(g["a"]), ground(((key >> 32) + .5) * s) * s * s
    inside = add(g["a"] * town); h = (add(g["ah"]) + add(g["p"] * g["a"])) / 2 / a
    # the fullest cell of a place always stays, so that no town is missing
    best = np.zeros(len(key), bool); i = np.flatnonzero(town); o = i[np.lexsort((-inside[back[i]], p[i]))]
    best[back[o[np.unique(p[o], return_index=True)[1]]]] = True
    keep = best | (inside / km >= share); cx, cy = key & 0xFFFFFFFF, key >> 32
    k = np.flatnonzero(keep); tile = (cy[k] // div) << 32 | cx[k] // div
    o = np.lexsort((-(inside[k] + best[k] * 1e12), tile)); _, first, count = np.unique(tile[o], return_index=True, return_counts=True)
    k = k[o[np.arange(len(o)) - np.repeat(first, count) < most]]
    return np.c_[cx[k], cy[k], np.clip(np.rint(100 * a[k] / km[k]), 1, 100), np.rint(h[k]), add(g["n"])[k]].astype("i8")


def squares(x, y, z):
    """Boxes in degrees of cells x, y (whole-world numbers) when the world is 2**z cells wide"""
    import shapely
    lon = lambda v: v / 2.0**z * 360 - 180; lat = lambda v: np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * v / 2.0**z))))
    return shapely.box(lon(x), lat(y + 1), lon(x + 1), lat(y))


def free(boxes, tree):
    """True for every box that touches none of the areas"""
    keep = np.ones(len(boxes), bool); keep[tree.query(boxes, predicate="intersects")[0]] = False
    return keep


def tile_bytes(rows, z):
    import mapbox_vector_tile as mvt
    div = ZOOMS[z][0]; c = EXTENT // div; F = []; least = .78 if z < 10 else .5  # from far a cell is 4 to 8 points wide: narrower it would look like a pin
    for x, y, r, h, n in rows:
        half = c * min(.92, max(least, 1.25 * (r / 100) ** .5)) / 2; mx, my = (x % div + .5) * c, (y % div + .5) * c
        x0, x1, y0, y1 = round(mx - half), round(mx + half), round(my - half), round(my + half)
        F.append({"geometry": {"type": "Polygon", "coordinates": [[(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]]}, "properties": {"r": int(r), "h": int(h), "n": int(n)}})
    return gzip.compress(mvt.encode([{"name": "s", "features": F}], default_options={"y_coord_down": True, "extents": EXTENT}), mtime=0)


def main():
    from pmtiles.tile import Compression, TileType, zxy_to_tileid
    from pmtiles.writer import Writer
    g = {k: v for k, v in np.load(sys.argv[1]).items()}
    import shapely
    sys.path.insert(0, str(Path(__file__).parents[2] / "tools"))
    from check_cut import areas
    found = areas(Path(sys.argv[3]))[0]
    if not found: sys.exit("no area found in the extract: is it complete? Nothing is built.")
    tree = shapely.STRtree(found); ok = free(squares(g["x"], g["y"], B), tree); g = {k: v[ok] for k, v in g.items()}
    p, size = places(g["x"], g["y"], g["a"]); out = {}
    towns = json.loads((Path(__file__).parents[2] / "out/units/towns.json").read_text("utf-8"))["units"]; tp = official(g["x"], g["y"], p, size, [t["centre"] for t in towns if t.get("centre")]); print("municipal towns", len(towns), "| with a dense place", tp.sum())
    for z, (div, need, _, _) in ZOOMS.items():
        c = cells(g, z, p, size, tp); q = squares(c[:, 0], c[:, 1], z + int(np.log2(div)))
        c = c[free(q if z >= 11 else shapely.centroid(q), tree)]; t = c[:, :2] // div; ids, back, count = np.unique(t, axis=0, return_inverse=True, return_counts=True)
        for i, (x, y) in enumerate(ids): out[zxy_to_tileid(z, int(x), int(y))] = tile_bytes(c[back.ravel() == i], z)
        print("zoom", z, "| cells", len(c), "| tiles", len(ids), "| fullest", count.max(), "| places", int((size >= need).sum()), "| h", np.percentile(c[:, 3], [5, 50, 95, 100]).astype(int), "| r", np.percentile(c[:, 2], [5, 50, 95]).astype(int))
    lon = lambda x: int((x / 2**B * 360 - 180) * 1e7); lat = lambda y: int(np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * y / 2**B)))) * 1e7)
    box = [lon(g["x"].min()), lat(g["y"].max() + 1), lon(g["x"].max() + 1), lat(g["y"].min())]
    with open(sys.argv[2], "wb") as f:
        w = Writer(f)
        for i in sorted(out): w.write_tile(i, out[i])
        w.finalize({"tile_type": TileType.MVT, "tile_compression": Compression.GZIP, "min_zoom": 7, "max_zoom": 13, "min_lon_e7": box[0], "min_lat_e7": box[1], "max_lon_e7": box[2], "max_lat_e7": box[3],
                    "center_zoom": 7, "center_lon_e7": (box[0] + box[2]) // 2, "center_lat_e7": (box[1] + box[3]) // 2},
                   {"name": "Skyline", "attribution": "Buildings: Google Open Buildings; types and names © OpenStreetMap contributors (ODbL)",
                    "vector_layers": [{"id": "s", "minzoom": 7, "maxzoom": 13, "fields": {"r": "Number", "h": "Number", "n": "Number"}}]})


if __name__ == "__main__":
    main()
