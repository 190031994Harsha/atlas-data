"""Land cover of Andhra Pradesh for the view close up: where trees, crops, wetland and mangrove really are.

    python -m pipelines.landcover.landcover fetch out/units/ap.geojson work/landcover      (reads the public bucket, about 10 minutes, can go on after a stop)
    python -m pipelines.landcover.landcover pack out/units/ap.geojson work/landcover work/cover.pmtiles

Source: ESA WorldCover 10 m 2021 v200 (CC BY 4.0), "© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium".
`cover.pmtiles` has zoom 12 only and its own bytes (tile type "unknown", no other compression), see `encode`: 128 x 128 cells of about 73 m. (Zoom 14 with 64 x 64 cells of 37 m was estimated from a sample: 19 to 20 MB with gzip, three times the limit of 6 MB.) Built-up and bare land are not told apart from "nothing to say":
the picture must never show buildings that the map leaves out.
"""
from __future__ import annotations
import json, math, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np

URL = "/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{}_Map.tif"
ZOOM, META, PX = 14, 16, 256  # a piece of work is 16 x 16 tiles of 256 points (about 9 m)
N = 32  # cells along a tile of zoom 14 (about 73 m)
FILE_ZOOM, SIDE = 12, 128  # four by four of them make one tile of the file
WORLD = 20037508.342789244
# classes of the source -> ours
TREE, SHRUB, GRASS, CROP, WET, MANGROVE, WATER = 1, 2, 3, 4, 5, 6, 7
CLASS = np.zeros(256, np.uint8)
for theirs, ours in {10: TREE, 20: SHRUB, 30: GRASS, 40: CROP, 80: WATER, 90: WET, 95: MANGROVE}.items(): CLASS[theirs] = ours
SHARES = (0.0, 0.06, 0.16, 0.36, 0.7)  # lower edges of the steps 0 to 4 of the share of trees
STICKY = 0.12  # a cell keeps the class or the step of its western or northern neighbour if it is that close: less noise, smaller file
CREDIT = "ESA WorldCover 10 m 2021 v200, CC BY 4.0. © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium"


def tile_box(x: int, y: int, n: int = 1) -> tuple[float, float, float, float]:
    s = 2 * WORLD / 2 ** ZOOM
    return x * s - WORLD, WORLD - (y + n) * s, (x + n) * s - WORLD, WORLD - y * s


def outline(path: str):
    from shapely.geometry import shape
    from shapely.ops import transform
    g = shape(json.loads(Path(path).read_text())["features"][0]["geometry"])
    return transform(lambda x, y: (np.asarray(x) * WORLD / 180, np.log(np.tan(np.pi / 4 + np.radians(y) / 2)) * WORLD / np.pi), g)


def tiles_of(area) -> list[tuple[int, int]]:
    from shapely.geometry import box
    from shapely.prepared import prep
    s, (a, b, c, d), p = 2 * WORLD / 2 ** ZOOM, area.bounds, prep(area)
    return [(x, y) for x in range(int((a + WORLD) / s), int((c + WORLD) / s) + 1) for y in range(int((WORLD - d) / s), int((WORLD - b) / s) + 1) if p.intersects(box(*tile_box(x, y)))]


def fetch(units: str, work: str) -> None:
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.transform import from_bounds
    from rasterio.vrt import WarpedVRT
    metas = sorted({(x // META, y // META) for x, y in tiles_of(outline(units))})
    out = Path(work); out.mkdir(parents=True, exist_ok=True)
    env = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_TIMEOUT="60", GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES", GDAL_CACHEMAX=512, GDAL_HTTP_USERAGENT="landcover-pipeline")

    def one(m: tuple[int, int]) -> str:
        f = out / f"{m[0]}_{m[1]}.npz"
        if f.exists(): return "kept"
        w, s, e, n = tile_box(m[0] * META, m[1] * META, META)
        lon = lambda x: x / WORLD * 180
        lat = lambda y: math.degrees(2 * math.atan(math.exp(y / WORLD * math.pi)) - math.pi / 2)
        a = np.zeros((META * PX, META * PX), np.uint8)
        with rasterio.Env(**env):
            for q in range(math.floor(lat(s) / 3) * 3, math.floor(lat(n) / 3) * 3 + 1, 3):
                for p in range(math.floor(lon(w) / 3) * 3, math.floor(lon(e) / 3) * 3 + 1, 3):
                    try: src = rasterio.open(URL.format(f"N{q:02d}E{p:03d}"))
                    except rasterio.errors.RasterioIOError as err:
                        if "404" in str(err) or "does not exist" in str(err) or "not recognized" in str(err): continue  # open sea
                        raise
                    with src, WarpedVRT(src, crs="EPSG:3857", transform=from_bounds(w, s, e, n, META * PX, META * PX), width=META * PX, height=META * PX, resampling=Resampling.nearest, nodata=0) as v:
                        a = np.maximum(a, v.read(1))
        np.savez_compressed(f.with_suffix(".tmp.npz"), a=a)
        f.with_suffix(".tmp.npz").rename(f)
        return "new"

    with ThreadPoolExecutor(8) as pool:
        for i, r in enumerate(pool.map(one, metas)):
            if i % 10 == 0 or i == len(metas) - 1: print(f"{i + 1}/{len(metas)} {r}", flush=True)


def cells(a: np.ndarray) -> np.ndarray:
    """Our classes (0 to 7) of a square of points -> one byte for each cell: step of the share of trees * 8 + the class that covers most of the rest (0 = nothing to say, 2 scrub or grass, 4 crops, 5 wetland, 6 mangrove, 7 water)."""
    k = PX // N
    n = a.shape[0] // k
    b = a.reshape(n, k, n, k).transpose(0, 2, 1, 3).reshape(n, n, k * k)
    part = np.stack([(b == i).mean(2) for i in range(8)], 2).astype(np.float32)
    rest = part.copy(); rest[..., TREE] = 0; rest[..., SHRUB] += rest[..., GRASS]; rest[..., GRASS] = 0
    tree, best, top, rest = part[..., TREE].tolist(), rest.argmax(2).tolist(), rest.max(2).tolist(), rest.tolist()
    edges = SHARES + (1.01,)
    out = [[0] * n for _ in range(n)]
    for y in range(n):
        for x in range(n):
            t, c, r = tree[y][x], best[y][x], rest[y][x]
            s = sum(t >= e for e in SHARES[1:])
            for j, i in ((y, x - 1), (y - 1, x)):
                if j < 0 or i < 0: continue
                o = out[j][i]; oc, os = o & 7, o >> 3
                if oc != c and 0 < r[oc] >= top[y][x] - STICKY: c = oc
                if os != s and edges[os] * 0.8 <= t < edges[os + 1] * 1.2: s = os
            out[y][x] = s * 8 + c
    return np.array(out, np.uint8)


class _Odds:
    """Chances of the bits, learnt while reading or writing: 16-bit numbers that move fast at first (step 1/2 ... 1/32) and slower later. app/src/modules/towns/near/landCover.ts does the same."""
    __slots__ = ("p", "n")

    def __init__(self) -> None: self.p, self.n = [32768] * 8192, [1] * 8192


def _places(g: list[int], i: int) -> tuple[int, int]:
    """Where the odds of cell i start: for its step of trees and, 4096 further, for its class. Both look at the cell to the west and the one to the north."""
    w, n = g[i - 1] if i % SIDE else 0, g[i - SIDE] if i >= SIDE else 0
    return (w >> 3) << 6 | (n >> 3) << 3, 4096 | (w & 7) << 7 | (n & 7) << 4


def encode(grid: np.ndarray) -> bytes:
    """SIDE x SIDE bytes, first row = north, first column = west, as a binary arithmetic code: 3 bits for the step of trees, 3 for the class, high bit first. A third smaller than gzip."""
    assert grid.shape == (SIDE, SIDE) and grid.dtype == np.uint8
    g, o, out, lo, hi = grid.ravel().tolist(), _Odds(), bytearray(), 0, 0xFFFFFFFF
    P, N = o.p, o.n
    for i, v in enumerate(g):
        a, b = _places(g, i)
        for at, d in ((a, v >> 3), (b | (v > 15) << 3, v & 7)):
            k = 1
            for q in (d >> 2 & 1, d >> 1 & 1, d & 1):
                j = at | k; mid = lo + ((hi - lo) >> 16) * P[j]
                if q: hi = mid; P[j] += (65472 - P[j]) >> N[j]
                else: lo = mid + 1; P[j] -= (P[j] - 64) >> N[j]
                if N[j] < 5: N[j] += 1
                k = k << 1 | q
                while (lo ^ hi) < 0x1000000: out.append(hi >> 24); lo = lo << 8 & 0xFFFFFFFF; hi = (hi << 8 & 0xFFFFFFFF) | 255
    out += bytes([hi >> 24, 0])
    return bytes(out)


def decode(data: bytes) -> np.ndarray:
    o, lo, hi, g = _Odds(), 0, 0xFFFFFFFF, [0] * SIDE ** 2
    P, N, at_byte = o.p, o.n, 4
    x = int.from_bytes((data + bytes(4))[:4], "big")
    for i in range(SIDE ** 2):
        a, b = _places(g, i)
        v = 0
        for turn in (0, 1):
            at, k = a if not turn else b | (v > 1) << 3, 1
            for _ in range(3):
                j = at | k; mid = lo + ((hi - lo) >> 16) * P[j]; q = x <= mid
                if q: hi = mid; P[j] += (65472 - P[j]) >> N[j]
                else: lo = mid + 1; P[j] -= (P[j] - 64) >> N[j]
                if N[j] < 5: N[j] += 1
                k = k << 1 | q
                while (lo ^ hi) < 0x1000000:
                    lo = lo << 8 & 0xFFFFFFFF; hi = (hi << 8 & 0xFFFFFFFF) | 255
                    x = (x << 8 & 0xFFFFFFFF) | (data[at_byte] if at_byte < len(data) else 0); at_byte += 1
            v = v << 3 | (k & 7)
        g[i] = v
    return np.array(g, np.uint8).reshape(SIDE, SIDE)


def _piece(job: tuple[str, int, int, list[tuple[int, int]]]) -> dict[tuple[int, int], np.ndarray]:
    work, mx, my, tiles = job
    g, out = cells(CLASS[np.load(Path(work) / f"{mx}_{my}.npz")["a"]]), {}
    for x, y in tiles:  # outside the state nothing is said
        i, j = x - mx * META, y - my * META
        out[x, y] = g[j * N:(j + 1) * N, i * N:(i + 1) * N]
    return out


def pack(units: str, work: str, target: str) -> None:
    from multiprocessing import Pool
    from pmtiles.tile import Compression, TileType, zxy_to_tileid
    from pmtiles.writer import Writer
    jobs: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for x, y in tiles_of(outline(units)): jobs.setdefault((x // META, y // META), []).append((x, y))
    big: dict[tuple[int, int], np.ndarray] = {}
    with Pool(3) as pool:
        for part in pool.imap_unordered(_piece, [(work, mx, my, t) for (mx, my), t in jobs.items()]):
            for (x, y), g in part.items():
                f = big.setdefault((x // 4, y // 4), np.zeros((SIDE, SIDE), np.uint8))
                f[(y % 4) * N:(y % 4 + 1) * N, (x % 4) * N:(x % 4 + 1) * N] = g
    order = sorted(big, key=lambda t: zxy_to_tileid(FILE_ZOOM, *t))
    with open(target, "wb") as h, Pool(3) as pool:
        w = Writer(h)
        for (x, y), code in zip(order, pool.imap(encode, [big[t] for t in order], 16)): w.write_tile(zxy_to_tileid(FILE_ZOOM, x, y), code)
        s, xs, ys = 360 / 2 ** FILE_ZOOM, [t[0] for t in big], [t[1] for t in big]
        lat = lambda v: math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * v / 2 ** FILE_ZOOM))))
        w.finalize({"tile_type": TileType.UNKNOWN, "tile_compression": Compression.NONE, "min_zoom": FILE_ZOOM, "max_zoom": FILE_ZOOM,
                    "min_lon_e7": int((min(xs) * s - 180) * 1e7), "min_lat_e7": int(lat(max(ys) + 1) * 1e7), "max_lon_e7": int(((max(xs) + 1) * s - 180) * 1e7), "max_lat_e7": int(lat(min(ys)) * 1e7),
                    "center_zoom": FILE_ZOOM, "center_lon_e7": 806000000, "center_lat_e7": 165000000},
                   {"name": "cover", "attribution": CREDIT, "year": 2021, "side": SIDE, "shares": list(SHARES), "classes": {"0": "nothing said", "2": "scrub or grass", "4": "crops", "5": "wetland", "6": "mangrove", "7": "water"}})
    print(f"{len(big)} tiles, {Path(target).stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    {"fetch": fetch, "pack": pack}[sys.argv[1]](*sys.argv[2:])
