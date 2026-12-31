"""Soft picture of the depth of the sea east of Andhra Pradesh: sea.pmtiles, zoom 4 to 9, transparent on land. Not for navigation.

  python3 -m pipelines.far.sea coast WORK          clips the open water polygons of OpenStreetMap (needs open internet)
  python3 -m pipelines.far.sea build WORK OUT      depths + coast -> OUT
  python3 -m pipelines.far.sea shore BASE OUT      line of the shore from our own base.pmtiles -> out/far/shore.geojson (for the surf in the app)

Depth: ETOPO1 (NOAA, public domain) as it stands in the open terrain tiles on Amazon's store. Only colour comes out: no numbers, no names, no lines.
Only the open sea is painted: inlets narrower than about 1.5 km, river mouths, lagoons and lakes stay as the satellite picture shows them.
The channels of the great delta in the north-east are up to 20 km wide and belong to the sea in OpenStreetMap: there the paint fades out in the mouths (`mouths`).
"""
import io, json, math, sys, time, urllib.request, zipfile
from pathlib import Path

import numpy as np

W, S, E, N = 77.0, 9.5, 91.0, 22.4  # what is drawn; it fades out towards the south, the east and the west edge
HALF = math.pi * 6378137.0
AGENT = {"User-Agent": "bharat-atlas-pipeline"}
WATER = "https://osmdata.openstreetmap.de/download/simplified-water-polygons-split-3857.zip"
HEIGHTS = "https://elevation-tiles-prod.s3.amazonaws.com/terrarium/{}/{}/{}.png"
LOW, HIGH, SIDE = 4, 9, 512
DEPTH_ZOOM = 7  # 1.2 km a pixel; the grid behind it has 1.85 km

# Depth in metres and colour. The deep end is near the blue of NASA's picture, into which the edge fades.
SCALE = [(0, (64, 124, 132)), (12, (49, 109, 125)), (35, (36, 93, 117)), (80, (27, 78, 107)), (200, (21, 63, 96)), (800, (16, 50, 86)),
         (1800, (14, 43, 79)), (2800, (11, 34, 68)), (3600, (9, 28, 60))]


def merc(lon, lat):
    return lon / 180 * HALF, math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) / math.pi * HALF


def tile_of(lon, lat, z):
    n = 2 ** z
    x, y = merc(lon, lat)
    return int((x / HALF + 1) / 2 * n), int((1 - y / HALF) / 2 * n)


def colour(depth):
    """Colour for every depth, soft between the steps. Steps lie even on a scale that gives the shelf as much room as the deep sea."""
    f = lambda d: np.log1p(np.maximum(d, 0) / 25.0)
    at = f(np.array([d for d, _ in SCALE], dtype=np.float32))
    return np.stack([np.interp(f(depth), at, [c[i] for _, c in SCALE]) for i in range(3)], -1).astype(np.float32)


def relief(depth, metres):
    """Light from the north-west on the sea floor: 1 is flat. Slopes are enlarged, but the light stays between 0.8 and 1.2."""
    gy, gx = np.gradient(depth, metres)  # y runs south, depth grows downwards
    return 1 + 0.2 * np.tanh((gx + gy) * -9.0)


def fade(lon, lat):
    """1 inside, 0 at the edges of the drawn area, without a visible corner."""
    s = lambda t: (lambda c: c * c * (3 - 2 * c))(np.clip(t, 0, 1))
    return s((lon - W - 0.2) / 1.2) * s((E - lon - 0.1) / 2.5) * s((lat - S - 0.1) / 2.0) * s((N - lat) / 0.3)


def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as r:
                return r.read()
        except OSError:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))


def coast(work):
    import shapefile
    from shapely.geometry import box, mapping, shape
    file = work / "water.zip"
    if not file.exists():
        file.write_bytes(get(WATER))
    with zipfile.ZipFile(file) as z:
        z.extractall(work / "water")
    frame = box(*merc(W - 0.5, S - 0.5), *merc(E + 0.5, N + 0.5))
    out = []
    for s in shapefile.Reader(str(next((work / "water").rglob("*.shp")))).iterShapes():
        if box(*s.bbox).intersects(frame):
            g = shape(s.__geo_interface__).buffer(0).intersection(frame)
            out += [mapping(p) for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and not p.is_empty]
    (work / "coast.json").write_text(json.dumps([[[[round(x), round(y)] for x, y in ring] for ring in p["coordinates"]] for p in out], separators=(",", ":")))
    print(len(out), "pieces of sea")


def shore(base, out, z=12):
    """The shore as lines with the sea on the right hand. Only edges that sea and land share count: the base map is cut off 30 km outside the
    state, and a line along that cut in the open sea would look like a border."""
    import gzip
    import mapbox_vector_tile, shapely
    from pmtiles.reader import MmapSource, Reader
    from shapely.geometry import LineString, box, shape
    from shapely.ops import linemerge, unary_union
    r = Reader(MmapSource(open(base, "rb"))); size = 2 * HALF / 2 ** z; unit = size / 4096
    x0, y0 = tile_of(79.3, 20.3, z); x1, y1 = tile_of(86.0, 12.4, z)
    seas, lands = [], []
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            raw = r.get(z, x, y)
            if not raw:
                continue
            t = mapbox_vector_tile.decode(gzip.decompress(raw), default_options={"y_coord_down": True})
            sea = [shape(f["geometry"]).buffer(0) for f in t.get("water", {}).get("features", []) if f["properties"].get("kind") == "ocean" and "olygon" in f["geometry"]["type"]]
            if not sea:
                continue
            put = lambda g: shapely.transform(g, lambda c: np.c_[c[:, 0] * unit + x * size - HALF, HALF - y * size - c[:, 1] * unit])
            cell = box(0, 0, 4096, 4096)
            seas.append(put(unary_union(sea).intersection(cell)))
            lands += [put(shape(f["geometry"]).buffer(0).intersection(cell)) for f in t.get("earth", {}).get("features", []) if "olygon" in f["geometry"]["type"]]
    sea = unary_union([g.buffer(unit) for g in seas]); land = unary_union([g.buffer(unit) for g in lands])
    wide = sea.buffer(-600).buffer(640)  # without narrow inlets and river mouths, as in `open_sea`
    edge = sea.boundary.intersection(land.buffer(6 * unit)).intersection(wide.buffer(60))
    lines = linemerge(edge) if edge.geom_type != "LineString" else edge
    features = []
    for line in getattr(lines, "geoms", [lines]):
        if line.length < 1500:
            continue
        line = line.simplify(18)
        a = line.interpolate(0.5, normalized=True); b = line.interpolate(line.project(a) + 5)
        side = LineString([(a.x, a.y), (a.x + (b.y - a.y) * 12, a.y - (b.x - a.x) * 12)]).interpolate(1, normalized=True)  # 60 m to the right
        if not sea.contains(side):
            line = line.reverse()
        features.append([[round(x / HALF * 180, 4), round(math.degrees(2 * math.atan(math.exp(y / HALF * math.pi)) - math.pi / 2), 4)] for x, y in line.coords])
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps({"type": "Feature", "properties": {}, "geometry": {"type": "MultiLineString", "coordinates": features}}, separators=(",", ":")))
    print(len(features), "lines,", sum(map(len, features)), "points,", Path(out).stat().st_size, "bytes")


def depths(z, x0, y0, x1, y1, work):
    from PIL import Image
    store = work / "heights"; store.mkdir(exist_ok=True)
    big = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256), np.float32)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            f = store / f"{z}-{x}-{y}.png"
            if not f.exists():
                f.write_bytes(get(HEIGHTS.format(z, x, y))); time.sleep(0.1)
            p = np.asarray(Image.open(f).convert("RGB"), np.float32)
            big[(y - y0) * 256:(y - y0 + 1) * 256, (x - x0) * 256:(x - x0 + 1) * 256] = 32768 - p[..., 0] * 256 - p[..., 1] - p[..., 2] / 256
    return big


def open_sea(mask, radius):
    """Without narrow inlets, river mouths and closed waters: opened with a circle, then only the largest body."""
    from scipy import ndimage as nd
    core = nd.distance_transform_edt(mask) > radius
    wide = mask & (nd.distance_transform_edt(~core) <= radius + 1.5)
    label, n = nd.label(wide)
    return label == 1 + np.argmax(np.bincount(label.ravel())[1:]) if n else wide


def mouths(sea, pixel, lon, lat, radius=12_000, reach=9_000):
    """Share of the paint, 0 to 1. In the great delta of the north-east only water where a circle of `radius` metres fits is open sea; from there
    the paint fades out within `reach` metres, so that the mouths keep the brown water of the picture without a step. Elsewhere 1."""
    from scipy import ndimage as nd
    soft = lambda t: (lambda c: c * c * (3 - 2 * c))(np.clip(t, 0, 1))
    core = nd.distance_transform_edt(sea) * pixel > radius
    far = np.maximum(nd.distance_transform_edt(~core) * pixel - radius, 0) if core.any() else np.full(sea.shape, np.inf)
    here = soft((lon - 86.9) / 0.5) * soft((lat - 20.9) / 0.3)
    return (1 - here * (1 - soft(1.15 - far / reach))).astype(np.float32)


def build(work, out):
    from PIL import Image, ImageDraw
    from scipy import ndimage as nd
    from pmtiles.tile import Compression, TileType, zxy_to_tileid
    from pmtiles.writer import Writer
    # everything lies on whole tiles of zoom 6, so that all levels are cut without a remainder
    x0, y0 = tile_of(W, N, 6); x1, y1 = tile_of(E, S, 6); k = 2 ** (DEPTH_ZOOM - 6)
    d = depths(DEPTH_ZOOM, x0 * k, y0 * k, (x1 + 1) * k - 1, (y1 + 1) * k - 1, work)
    size = 2 ** (HIGH - 6) * SIDE; high, wide = (y1 - y0 + 1) * size, (x1 - x0 + 1) * size
    metres = 2 * HALF / 2 ** HIGH / SIDE  # on the map; on the ground about 4 % less
    left, top = x0 / 2 ** 6 * 2 * HALF - HALF, HALF - y0 / 2 ** 6 * 2 * HALF

    # Coast at the finest level.
    img = Image.new("1", (wide, high)); pen = ImageDraw.Draw(img)
    for rings in json.loads((work / "coast.json").read_text()):
        for i, ring in enumerate(rings):
            pen.polygon([((x - left) / metres, (top - y) / metres) for x, y in ring], fill=0 if i else 1)
    # the pieces of sea meet at straight cuts: close their hairlines
    sea = nd.binary_closing(np.asarray(img), iterations=1) | np.asarray(img)
    half = open_sea(sea[::4, ::4], 750 / metres / 4)
    sea &= nd.binary_dilation(half, iterations=1).repeat(4, 0).repeat(4, 1)

    q = (np.arange(half.shape[0]) + 0.5) * 4 * metres, (np.arange(half.shape[1]) + 0.5) * 4 * metres
    paint = mouths(half, 4 * metres, ((left + q[1]) / HALF * 180)[None, :], np.degrees(2 * np.arctan(np.exp((top - q[0]) / HALF * math.pi)) - math.pi / 2)[:, None])

    # Heights of the land would pull the colour of the shore up or down: depth is carried from the sea to the shore.
    coarse = nd.zoom(half.astype(np.float32), (d.shape[0] / half.shape[0], d.shape[1] / half.shape[1]), order=1)[:d.shape[0], :d.shape[1]] > 0.6
    good = coarse & (d > 0)
    near = nd.distance_transform_edt(~good, return_distances=False, return_indices=True)
    d = d[tuple(near)]
    # The grid holds grains and ship tracks: smooth on the shelf, a little finer on the slopes.
    d = np.clip(np.where(d < 150, nd.gaussian_filter(d, 3), nd.gaussian_filter(d, 1.6)), 1, None)
    d = nd.gaussian_filter(d, 0.8)
    step = 2 * HALF / 2 ** DEPTH_ZOOM / 256
    # Light only from about 100 m downwards: the flat shelf has nothing to show but errors of the grid.
    light = 1 + (relief(d, step) - 1) * np.clip((d - 60) / 240, 0, 1)
    rgb = np.clip(colour(d) * light[..., None], 0, 255)
    rows = (top - (np.arange(d.shape[0]) + 0.5) * step) / HALF * math.pi
    lat = np.degrees(2 * np.arctan(np.exp(rows)) - math.pi / 2); lon = (left + (np.arange(d.shape[1]) + 0.5) * step) / HALF * 180
    edge = fade(lon[None, :], lat[:, None]).astype(np.float32)

    tiles, total = {}, {}
    rough = np.random.default_rng(7).random((SIDE, SIDE, 1), dtype=np.float32) - 0.5  # against steps in the slow change of colour
    for z in range(HIGH, LOW - 1, -1):
        # `sea` halves with every level; softened by about one pixel
        px = 2 ** (HIGH - z); a = sea * nd.zoom(paint, 4, order=1, grid_mode=True, mode="nearest") if z == HIGH else a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2).mean((1, 3))
        soft = nd.gaussian_filter(a, 1.6 if z == HIGH else 0.8)
        gx, gy = (left + HALF) / (2 * HALF) * 2 ** z, (HALF - top) / (2 * HALF) * 2 ** z
        scale = 2 ** (z - DEPTH_ZOOM) * SIDE / 256  # pixels here for one pixel of depth
        for ty in range(math.floor(gy), math.ceil(gy + a.shape[0] / SIDE)):
            for tx in range(math.floor(gx), math.ceil(gx + a.shape[1] / SIDE)):
                oy, ox = round((ty - gy) * SIDE), round((tx - gx) * SIDE)
                yy, xx = np.mgrid[0:SIDE, 0:SIDE]; yy += oy; xx += ox
                inside = (yy >= 0) & (yy < soft.shape[0]) & (xx >= 0) & (xx < soft.shape[1])
                at = [(yy + 0.5) / scale - 0.5, (xx + 0.5) / scale - 0.5]
                alpha = np.where(inside, soft[np.clip(yy, 0, soft.shape[0] - 1), np.clip(xx, 0, soft.shape[1] - 1)], 0) * nd.map_coordinates(edge, at, order=1, mode="nearest")
                if alpha.max() < 0.01:
                    continue
                c = np.stack([nd.map_coordinates(rgb[..., i], at, order=1, mode="nearest") for i in range(3)], -1)
                full = np.dstack([np.clip(c + rough + 0.5, 0, 255), alpha * 255 + 0.5]).astype(np.uint8)
                buf = io.BytesIO(); Image.fromarray(full, "RGBA").save(buf, "WEBP", quality=72, alpha_quality=80, method=6)
                tiles[zxy_to_tileid(z, tx, ty)] = buf.getvalue(); total[z] = total.get(z, 0) + len(buf.getvalue())
        print("zoom", z, sum(1 for _ in tiles), "tiles so far,", total.get(z, 0) // 1024, "kB", flush=True)
    with open(out, "wb") as f:
        w = Writer(f)
        for i in sorted(tiles):
            w.write_tile(i, tiles[i])
        w.finalize({"tile_type": TileType.WEBP, "tile_compression": Compression.NONE, "min_zoom": LOW, "max_zoom": HIGH,
                    "min_lon_e7": int(W * 1e7), "min_lat_e7": int(S * 1e7), "max_lon_e7": int(E * 1e7), "max_lat_e7": int(N * 1e7),
                    "center_zoom": 6, "center_lon_e7": 840000000, "center_lat_e7": 160000000},
                   {"name": "Soft picture of the depth of the sea, not for navigation", "attribution": "Sea depth: NOAA ETOPO1; coast © OpenStreetMap"})
    print(Path(out).stat().st_size, "bytes")


if __name__ == "__main__":
    if sys.argv[1] == "shore":
        sys.exit(shore(sys.argv[2], sys.argv[3]))
    folder = Path(sys.argv[2]); folder.mkdir(parents=True, exist_ok=True)
    coast(folder) if sys.argv[1] == "coast" else build(folder, sys.argv[3])
