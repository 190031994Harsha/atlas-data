"""Own picture mosaic from Sentinel-2 L2A: the middle value of the clearest dry-season scenes, one tone curve for the whole state.

    python -m pipelines.base.imagery plan  YEAR AREA.geojson              prints the squares (zoom 8 tiles) as JSON for the job matrix
    python -m pipelines.base.imagery block YEAR AREA.geojson X Y OUT      writes OUT/<z>_<x>_<y>.webp, zoom 13 (512 px, about 9 m)
    python -m pipelines.base.imagery join  YEAR IN_FOLDER OUT.pmtiles [MAXZOOM]     builds the smaller zooms 7 to 12 and one PMTiles file

Scenes come straight from the public bucket `sentinel-cogs` (Element 84), listed by grid square and month: no search service needed.
"""
from __future__ import annotations
import io, json, math, os, re, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import shapely
from PIL import Image

BUCKET = "https://sentinel-cogs.s3.us-west-2.amazonaws.com"
R = 6378137 * math.pi
Z, TOP, PX = 13, 7, 512
SCENES_PER_ORBIT = 4
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_MULTIRANGE="YES", GDAL_HTTP_MAX_RETRY="5", GDAL_HTTP_RETRY_DELAY="3", VSI_CACHE="TRUE", GDAL_CACHEMAX="512")


def bounds3857(z, x, y):
    s = 2 * R / 2 ** z
    return -R + x * s, R - (y + 1) * s, -R + (x + 1) * s, R - y * s


def lonlat(mx, my): return math.degrees(mx / 6378137), math.degrees(2 * math.atan(math.exp(my / 6378137)) - math.pi / 2)


def tile_box(z, x, y):
    a, b, c, d = bounds3857(z, x, y)
    return shapely.box(*lonlat(a, b), *lonlat(c, d))


def area(path): return shapely.from_geojson(json.dumps(json.loads(Path(path).read_text())["features"][0]["geometry"]))


def tiles_over(poly, z):
    w, s, e, n = poly.bounds
    f = lambda lon, lat: ((lon + 180) / 360 * 2 ** z, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * 2 ** z)
    x0, y0 = f(w, n); x1, y1 = f(e, s); shapely.prepare(poly)
    return [(x, y) for x in range(int(x0), int(x1) + 1) for y in range(int(y0), int(y1) + 1) if poly.intersects(tile_box(z, x, y))]


def get(url):
    for n in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bharat-atlas-build/0.1"}), timeout=60) as r: return r.read()
        except Exception:
            if n == 3: raise


def squares(box) -> list[str]:
    """Names of the 100 km squares of the Sentinel grid that touch a box, found from the corners and inner points."""
    from pyproj import Transformer
    out = set(); w, s, e, n = box.bounds
    for lon in np.linspace(w - .1, e + .1, 9):
        for lat in np.linspace(s - .1, n + .1, 9):
            for zone in {int((lon + 180) // 6) + 1, int((lon + 180 - .4) // 6) + 1, int((lon + 180 + .4) // 6) + 1}:
                E, N = Transformer.from_crs(4326, 32600 + zone, always_xy=True).transform(lon, lat)
                col = "ABCDEFGHJKLMNPQRSTUVWXYZ"[((zone - 1) % 3) * 8 + int(E // 1e5) - 1] if 1 <= E // 1e5 <= 8 else None
                row = "ABCDEFGHJKLMNPQRSTUV"[(int(N // 1e5) + (0 if zone % 2 else 5)) % 20]
                for band in {int((lat + 80) // 8), int((lat + 79) // 8), int((lat + 81) // 8)}:      # a square on the edge of a band has only one of the letters
                    if col: out.add(f"{zone}/{'CDEFGHJKLMNPQRSTUVWX'[band]}/{col}{row}")
    return sorted(out)


def scenes(square: str, year: int) -> list[dict]:
    found = []
    for month in (1, 2, 3):
        body = get(f"{BUCKET}/?list-type=2&delimiter=/&prefix={urllib.parse.quote(f'sentinel-s2-l2a-cogs/{square}/{year}/{month}/')}").decode()
        for p in re.findall(r"<Prefix>([^<]+L2A/)</Prefix>", body):
            try: j = json.loads(get(f"{BUCKET}/{p}{p.split('/')[-2]}.json"))
            except Exception: continue
            q = j["properties"]
            orbit = (re.search(r"_R(\d{3})_", q.get("s2:product_uri", "")) or [0, "0"])[1]
            if q.get("s2:nodata_pixel_percentage", 0) > 97: continue
            old = float(q.get("s2:processing_baseline", "0") or 0) >= 4 and not q.get("earthsearch:boa_offset_applied", False)
            found.append({"path": f"{BUCKET}/{p}", "cloud": q["eo:cloud_cover"] + 3 * q.get("s2:thin_cirrus_percentage", 0), "orbit": orbit, "shift": 1000 if old else 0, "shape": shapely.from_geojson(json.dumps(j["geometry"])), "day": q["datetime"][:10]})
    use = []
    for o in {s["orbit"] for s in found}:
        mine = sorted((s for s in found if s["orbit"] == o), key=lambda s: s["cloud"])
        limit = next((c for c in (2, 8, 25, 60) if sum(s["cloud"] <= c for s in mine) >= 2), 101)
        mine = [s for s in mine if s["cloud"] <= limit][:SCENES_PER_ORBIT * 2]
        with ThreadPoolExecutor(8) as pool: list(pool.map(level, mine))
        good = [s for s in mine if s["lost"] < 0.02] or sorted(mine, key=lambda s: s["lost"])[:1]
        use += good[:SCENES_PER_ORBIT]
    return use


DARK = np.array([300, 480, 330])        # usual darkest land (5 of 100 points) in red, green, blue


def level(scene) -> None:
    """The air correction of the provider goes wrong on coastal squares (blue near zero) and leaves haze on others. The darkest land is
    nearly the same everywhere: what differs by more than 60 from it is taken off. `lost`: share of land points cut off at zero."""
    import rasterio
    scene["level"], scene["lost"] = np.zeros(3, int), 1.0
    try:
        got = []
        for name in ("SCL", "B04", "B03", "B02"):
            with rasterio.open(scene["path"] + name + ".tif") as d: got.append(d.read(1, out_shape=(343, 343)))
    except Exception: return
    land = np.isin(got[0], (4, 5)) & (got[1] > 0)
    if land.sum() < 300: scene["lost"] = 0.0; return
    v = np.stack(got[1:])[:, land].astype(int) - scene["shift"]
    diff = np.percentile(v, 5, axis=1) - DARK
    scene["level"] = (np.sign(diff) * np.maximum(np.abs(diff) - 60, 0)).astype(int); scene["lost"] = float((v <= 5).any(0).mean())


def read(scene, box, size):
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.transform import from_bounds
    from rasterio.vrt import WarpedVRT
    grid = dict(crs="EPSG:3857", transform=from_bounds(*box, size, size), width=size, height=size)
    bands = []
    for name in ("SCL", "B04", "B03", "B02"):
        for n in range(3):
            try:
                with rasterio.open(scene["path"] + name + ".tif") as src, WarpedVRT(src, resampling=Resampling.nearest if name == "SCL" else Resampling.cubic, **grid) as v:
                    bands.append(v.read(1)); break
            except Exception:
                if n == 2: return None
        if name == "SCL":
            ok = ~np.isin(bands[0], (0, 1, 3, 8, 9, 10))
            if not ok.any(): return None
            # the edge of clouds as well
            from scipy.ndimage import binary_dilation
            ok &= ~binary_dilation(np.isin(bands[0][::8, ::8], (3, 8, 9)), iterations=2).repeat(8, 0).repeat(8, 1)[:size, :size]
    rgb = np.stack(bands[1:]).astype(np.int32) - scene["shift"] - scene["level"][:, None, None]
    ok &= bands[1] > 0
    return np.where(ok, np.clip(rgb, 1, 32000), 32767).astype(np.int16)


def tone(rgb: np.ndarray) -> np.ndarray:
    """Reflectance x 10000 to 8 bit: takes off a little haze, lifts the dark land, keeps bright sand below white. Same curve everywhere."""
    x = np.clip((rgb.astype(np.float32) - np.array([190, 240, 300], np.float32)[:, None, None]) / 3000, 0, 1.6)
    grey = x.mean(0, keepdims=True); x = np.clip(grey + (x - grey) * 1.02, 0, None)
    y = x ** 0.62; y = y * 1.18 / (1 + 0.18 * y ** 2.2)
    return (np.clip(y, 0, 1) * 255 + 0.5).astype(np.uint8)


def mosaic(use, z, x, y, n):
    """Middle value of the valid scenes for the square z/x/y at n x n pixels, and which pixels have any."""
    box = bounds3857(z, x, y); here = tile_box(z, x, y)
    near = [s for s in use if s["shape"].intersects(here)]
    with ThreadPoolExecutor(6) as pool: layers = [a for a in pool.map(lambda s: read(s, box, n), near) if a is not None]
    if not layers: return None, None
    stack = np.sort(np.stack(layers), axis=0); k = (stack[:, 0] != 32767).sum(0)
    out = np.take_along_axis(stack, np.maximum(k - 1, 0)[None, None].repeat(3, 1) // 2, axis=0)[0]
    return out, k > 0


def near_land(z, x, y, n) -> np.ndarray:
    """255 on land and up to about 2 km out to sea, then softly to 0: waves, haze and sun glint differ from day to day and would show as squares."""
    from pyproj import Transformer
    from rasterio.features import rasterize
    from rasterio.transform import from_bounds
    from scipy.ndimage import uniform_filter
    g = json.loads((Path(__file__).resolve().parents[2] / "out/units/india.geojson").read_text())["features"][0]["geometry"]
    here = tile_box(z, x, y).buffer(0.2)
    land = shapely.intersection(shapely.make_valid(shapely.from_geojson(json.dumps(g))), here).buffer(0.022)
    if land.contains(tile_box(z, x, y).buffer(0.02)): return np.full((n, n), 255, np.uint8)
    if land.is_empty: return np.zeros((n, n), np.uint8)
    to = Transformer.from_crs(4326, 3857, always_xy=True)
    land = shapely.transform(land, lambda c: np.column_stack(to.transform(c[:, 0], c[:, 1])))
    m = n // 4
    mask = rasterize([land], out_shape=(m, m), transform=from_bounds(*bounds3857(z, x, y), m, m), fill=0, default_value=255).astype(np.float32)
    # the outside of the square is unknown to the filter: soft edge only inwards from the coast line, same width everywhere
    w = max(3, int(1500 / ((bounds3857(z, x, y)[2] - bounds3857(z, x, y)[0]) / m)))
    return uniform_filter(mask, w, mode="nearest").repeat(4, 0).repeat(4, 1).astype(np.uint8)[:n, :n]


def save(img: np.ndarray, ok: np.ndarray, path: Path):
    a = np.moveaxis(img, 0, -1)
    im = Image.fromarray(a) if (ok == 255).all() else Image.fromarray(np.dstack([a, ok]))
    im.save(path, "WEBP", quality=74, method=4)


def block(year, area_file, X, Y, out):
    out.mkdir(parents=True, exist_ok=True); poly = area(area_file)
    want = {t for t in tiles_over(shapely.intersection(poly, tile_box(8, X, Y)).buffer(-1e-9), Z) if t[0] >> 5 == X and t[1] >> 5 == Y}
    use = [s for q in squares(tile_box(8, X, Y)) for s in scenes(q, year)]
    print("scenes", len(use), "days", sorted({s["day"] for s in use}), "tiles", len(want), flush=True)
    done = 0
    for bx in range(X * 4, X * 4 + 4):
        for by in range(Y * 4, Y * 4 + 4):
            mine = [t for t in want if t[0] >> 3 == bx and t[1] >> 3 == by]
            if not mine: continue
            raw, ok = mosaic(use, 10, bx, by, PX * 8)
            if raw is None: continue
            img = tone(raw); ok = np.where(ok, near_land(10, bx, by, PX * 8), 0).astype(np.uint8)
            for x, y in mine:
                r, c = (y - by * 8) * PX, (x - bx * 8) * PX
                o = ok[r:r + PX, c:c + PX]
                if o.any(): save(img[:, r:r + PX, c:c + PX], o, out / f"{Z}_{x}_{y}.webp"); done += 1
    print("written", done)


def smaller(parent, kids):
    big = Image.new("RGBA", (PX * 2, PX * 2))
    for (x, y), data in kids: big.paste(Image.open(io.BytesIO(data)).convert("RGBA"), ((x & 1) * PX, (y & 1) * PX))
    im = np.asarray(big, np.float32); a = im[..., 3:]; s = im.reshape(PX, 2, PX, 2, 4)
    w = s[..., 3:].sum((1, 3)); rgb = (s[..., :3] * s[..., 3:]).sum((1, 3)) / np.maximum(w, 1)
    b = io.BytesIO(); alpha = (w[..., 0] / 4 + .5).astype(np.uint8); rgb = (rgb + .5).astype(np.uint8)
    (Image.fromarray(rgb) if (alpha == 255).all() else Image.fromarray(np.dstack([rgb, alpha]))).save(b, "WEBP", quality=76, method=4)
    return parent, b.getvalue()


def join(year, folder, target, maxzoom):
    from pmtiles.tile import Compression, TileType, zxy_to_tileid
    from pmtiles.writer import Writer
    level = {tuple(map(int, f.stem.split("_")[1:])): f.read_bytes() for f in folder.rglob(f"{Z}_*.webp")}
    print("tiles at zoom", Z, len(level)); assert level
    lon = [tile_box(Z, *t).bounds for t in level]; box = [min(b[0] for b in lon), min(b[1] for b in lon), max(b[2] for b in lon), max(b[3] for b in lon)]
    every = {}
    for z in range(Z, TOP - 1, -1):
        if z <= maxzoom: every |= {zxy_to_tileid(z, x, y): d for (x, y), d in level.items()}
        print("zoom", z, len(level), "tiles", sum(map(len, level.values())) // 1_000_000, "MB", flush=True)
        up = {}
        for (x, y), d in level.items(): up.setdefault((x >> 1, y >> 1), []).append(((x, y), d))
        with ThreadPoolExecutor(4) as pool: level = dict(pool.map(lambda i: smaller(*i), up.items()))
    with open(target, "wb") as f:
        w = Writer(f)
        for i in sorted(every): w.write_tile(i, every[i])
        w.finalize({"tile_type": TileType.WEBP, "tile_compression": Compression.NONE, "min_lon_e7": int(box[0] * 1e7), "min_lat_e7": int(box[1] * 1e7), "max_lon_e7": int(box[2] * 1e7), "max_lat_e7": int(box[3] * 1e7),
                    "center_zoom": 8, "center_lon_e7": int(80.6e7), "center_lat_e7": int(16.3e7)}, {"name": f"Sentinel-2 dry season {year}", "attribution": f"Contains modified Copernicus Sentinel data {year}"})
    print(target, os.path.getsize(target) // 1_000_000, "MB")


def soften(data: bytes, t, inside, width: int) -> bytes:
    """Lets a tile fade out towards those of its eight neighbours that are not in the set."""
    y, x = np.mgrid[0:PX, 0:PX] + 0.5
    away = np.full((PX, PX), float(width))
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            if (a or b) and (t[0] + a, t[1] + b) not in inside:
                dx = x if a < 0 else PX - x if a > 0 else 0 * x; dy = y if b < 0 else PX - y if b > 0 else 0 * y
                away = np.minimum(away, np.hypot(dx, dy))
    im = np.asarray(Image.open(io.BytesIO(data)).convert("RGBA")).copy()
    f = away / width; im[..., 3] = (im[..., 3] * (f * f * (3 - 2 * f)) + 0.5).astype(np.uint8)
    b = io.BytesIO(); Image.fromarray(im).save(b, "WEBP", quality=76, method=4)
    return b.getvalue()


def cut(source: str, target: str, maxzoom: int):
    """The same file without its deepest zooms."""
    from pmtiles.reader import MmapSource, Reader, all_tiles
    from pmtiles.tile import zxy_to_tileid
    from pmtiles.writer import Writer
    with open(source, "rb") as f, open(target, "wb") as g:
        r, w, n = Reader(MmapSource(f)), Writer(g), 0
        for (z, x, y), data in all_tiles(MmapSource(f)):
            if z <= maxzoom: w.write_tile(zxy_to_tileid(z, x, y), data); n += 1
        head = {k: v for k, v in r.header().items() if k.endswith("_e7") or k in ("tile_type", "tile_compression", "center_zoom")}
        w.finalize(head, r.metadata())
    print(target, n, "tiles", round(os.path.getsize(target) / 1e6, 1), "MB")


FIRST = [("Amaravati and Vijayawada", (80.35, 16.36, 80.80, 16.68)), ("Visakhapatnam", (83.08, 17.58, 83.44, 17.92)), ("Tirupati and Tirumala", (79.27, 13.55, 79.56, 13.75))]


def towns(year, folder, target, towns_json, limit_mb):
    """Zoom 12 and 13 for the towns only: named areas first, then cities, then the other towns, while the file stays below the limit."""
    from pmtiles.tile import Compression, TileType, zxy_to_tileid
    from pmtiles.writer import Writer
    have = {tuple(map(int, f.stem.split("_")[1:])): f for f in folder.rglob(f"{Z}_*.webp")}
    units = json.loads(Path(towns_json).read_text(encoding="utf-8"))["units"]
    units.sort(key=lambda u: ("orporation" not in u["type"]["en"], -u.get("area_km2", 0) if "orporation" in u["type"]["en"] else u["id"]))
    wish = FIRST + [(u["name"]["en"], (u["bbox"][0] - .01, u["bbox"][1] - .01, u["bbox"][2] + .01, u["bbox"][3] + .01)) for u in units]
    every, used, size, names, boxes = {}, set(), 0, [], []
    for name, box in wish:
        add = {}
        for (px, py) in {(x >> 1, y >> 1) for x, y in tiles_over(shapely.box(*box), Z)} - used:
            kids = [((x, y), have[(x, y)].read_bytes()) for x in (px * 2, px * 2 + 1) for y in (py * 2, py * 2 + 1) if (x, y) in have]
            if not kids: continue
            add[(px, py)] = kids
        more = sum(len(d) for kids in add.values() for _, d in kids) * 1.25
        if size + more > limit_mb * 1e6: continue
        size += more; used |= set(add); names.append(name); boxes.append([round(b, 3) for b in box])
        for parent, kids in add.items():
            every[zxy_to_tileid(Z - 1, *parent)] = smaller(parent, kids)[1]
            for t, d in kids: every[zxy_to_tileid(Z, *t)] = d
    # Outside these areas lies the older picture: a soft edge of about 1.2 km instead of a straight line between two colours.
    for z, inside in ((Z, {(x * 2 + i, y * 2 + j) for x, y in used for i in (0, 1) for j in (0, 1)}), (Z - 1, used)):
        for t in inside:
            i = zxy_to_tileid(z, *t)
            if i in every and any((t[0] + a, t[1] + b) not in inside for a in (-1, 0, 1) for b in (-1, 0, 1)): every[i] = soften(every[i], t, inside, 128 if z == Z else 64)
    with open(target, "wb") as f:
        w = Writer(f)
        for i in sorted(every): w.write_tile(i, every[i])
        w.finalize({"tile_type": TileType.WEBP, "tile_compression": Compression.NONE, "min_lon_e7": int(min(b[0] for b in boxes) * 1e7), "min_lat_e7": int(min(b[1] for b in boxes) * 1e7), "max_lon_e7": int(max(b[2] for b in boxes) * 1e7),
                    "max_lat_e7": int(max(b[3] for b in boxes) * 1e7), "center_zoom": 12, "center_lon_e7": int(80.6e7), "center_lat_e7": int(16.5e7)}, {"name": f"Sentinel-2 dry season {year}, towns", "attribution": f"Contains modified Copernicus Sentinel data {year}"})
    print(len(names), "areas,", len(every), "tiles,", os.path.getsize(target) // 1_000_000, "MB; left out:", len(wish) - len(names))
    print("in:", ", ".join(names))
    Path("hand").mkdir(exist_ok=True); Path("hand/boxes.json").write_text(json.dumps(boxes))


if __name__ == "__main__":
    what, year = sys.argv[1], int(sys.argv[2])
    if what == "plan": print(json.dumps([f"{x} {y}" for x, y in tiles_over(area(sys.argv[3]), 8)]))
    elif what == "block": block(year, sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), Path(sys.argv[6]))
    elif what == "cut": cut(sys.argv[3], sys.argv[4], int(sys.argv[5]))
    elif what == "towns": towns(year, Path(sys.argv[3]), sys.argv[4], sys.argv[5], float(sys.argv[6]))
    else: join(year, Path(sys.argv[3]), sys.argv[4], int(sys.argv[5]) if len(sys.argv) > 5 else Z)
