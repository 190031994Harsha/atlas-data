"""Heights for the view from far: land-far.pmtiles, zoom 0 to 6, South Asia. The same heights as Mapterhorn (Copernicus GLO-30), only rounded
(64 m up to zoom 4, 32 m at zoom 5, 16 m at zoom 6: a point on the screen or less) and with a flat sea, so that a phone loads a fraction of the bytes. From zoom 7 on the app takes the original files.
python pipelines/solid/land.py OUT.pmtiles"""
import io, math, sys, time, urllib.request
import numpy as np
from PIL import Image
from pmtiles.tile import Compression, TileType, zxy_to_tileid
from pmtiles.writer import Writer

URL = "https://tiles.mapterhorn.com/{}/{}/{}.webp"
WEST, SOUTH, EAST, NORTH = 52.0, -4.0, 108.0, 44.0


def tile_of(lon: float, lat: float, z: int) -> tuple[int, int]:
    n = 1 << z
    return int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)


def coarse(data: bytes, step: int) -> bytes:
    a = np.asarray(Image.open(io.BytesIO(data)).convert("RGB")).astype(np.int64)
    metres = a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
    v = (np.round(np.maximum(metres, 0) / step) * step).astype(np.int64)
    v[(metres > 1) & (v == 0)] = 0
    v += 32768
    out = np.stack([v >> 8, v & 255, np.zeros_like(v)], -1).astype(np.uint8)
    buffer = io.BytesIO()
    Image.fromarray(out).save(buffer, "WEBP", lossless=True, quality=100, method=6)
    return buffer.getvalue()


def main(path: str) -> None:
    found, before = {}, 0
    for z in range(7):
        x0, y0 = tile_of(WEST, NORTH, z)
        x1, y1 = tile_of(EAST, SOUTH, z)
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                ask = urllib.request.Request(URL.format(z, x, y), headers={"User-Agent": "atlas-build/1.0"})
                try:
                    data = urllib.request.urlopen(ask, timeout=40).read()
                except urllib.error.HTTPError as error:
                    if error.code != 404:
                        raise
                    continue
                before += len(data)
                found[zxy_to_tileid(z, x, y)] = coarse(data, 64 if z < 5 else 32 if z < 6 else 16)
                time.sleep(0.05)
    with open(path, "wb") as f:
        w = Writer(f)
        for i in sorted(found):
            w.write_tile(i, found[i])
        w.finalize({"tile_type": TileType.WEBP, "tile_compression": Compression.NONE, "min_zoom": 0, "max_zoom": 6, "min_lon_e7": int(WEST * 1e7), "min_lat_e7": int(SOUTH * 1e7),
                    "max_lon_e7": int(EAST * 1e7), "max_lat_e7": int(NORTH * 1e7), "center_zoom": 5, "center_lon_e7": 802000000, "center_lat_e7": 159000000},
                   {"attribution": "Terrain: Mapterhorn, Copernicus GLO-30"})
    print(f"{len(found)} tiles, {before / 1e6:.1f} MB before, {sum(map(len, found.values())) / 1e6:.1f} MB after")


if __name__ == "__main__":
    main(sys.argv[1])
