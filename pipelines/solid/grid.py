"""Adds up the buildings of buildings.pmtiles (zoom 14, layer b) in small squares of 1/16 tile (about 147 m), each building once.
python pipelines/solid/grid.py buildings.pmtiles grid.npz
Result: x, y (numbers of a tile of zoom 18), n buildings, a roof area m2, ah = sum of area * height in dm, p = height in dm below which 85 % of the roof area lies."""
import gzip, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np

SPLIT = 16


def middle(geometry, extent):
    """Middle of the box around the first ring, in tile units; None if the building belongs to the neighbour tile."""
    x = y = i = 0; x0 = y0 = 1 << 30; x1 = y1 = -x0
    while i < len(geometry):
        c = geometry[i]; i += 1
        if c & 7 == 7: break  # end of the first ring
        for _ in range(c >> 3):
            d = geometry[i]; x += (d >> 1) ^ -(d & 1); d = geometry[i + 1]; y += (d >> 1) ^ -(d & 1); i += 2
            x0 = min(x0, x); x1 = max(x1, x); y0 = min(y0, y); y1 = max(y1, y)
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    return (mx, my) if 0 <= mx < extent and 0 <= my < extent else None


def squares(tx, ty, found):
    """found: (cell, height, area) of one tile -> rows x, y, n, a, ah, p"""
    if not found: return []
    f = np.array(found, float); f = f[np.lexsort((f[:, 1], f[:, 0]))]; rows = []
    for part in np.split(f, np.flatnonzero(np.diff(f[:, 0])) + 1):
        a = part[:, 2]; c = int(part[0, 0]); s = a.cumsum()
        rows.append((tx * SPLIT + c % SPLIT, ty * SPLIT + c // SPLIT, len(a), s[-1], (a * part[:, 1]).sum(), part[np.searchsorted(s, .85 * s[-1]), 1]))
    return rows


def work(chunk):
    from mapbox_vector_tile.Mapbox import vector_tile_pb2 as pb
    out, seen = [], 0
    for (_, tx, ty), d in chunk:
        t = pb.tile(); t.ParseFromString(gzip.decompress(d) if d[:2] == b"\x1f\x8b" else d)
        for l in t.layers:
            if l.name != "b": continue
            keys = list(l.keys); val = [v.int_value or v.uint_value or v.sint_value or v.double_value or v.float_value for v in l.values]
            ih, ia = (keys.index(k) if k in keys else -1 for k in "ha"); found = []; seen += len(l.features)
            for f in l.features:
                m = middle(f.geometry, l.extent)
                if not m: continue
                tags = f.tags; p = {tags[i]: val[tags[i + 1]] for i in range(0, len(tags), 2)}
                if p.get(ia): found.append((int(m[1] * SPLIT / l.extent) * SPLIT + int(m[0] * SPLIT / l.extent), p.get(ih) or 40, p[ia]))
            out += squares(tx, ty, found)
    return out, seen


def main():
    from pmtiles.reader import MmapSource, all_tiles
    jobs, chunk = [], []
    with ProcessPoolExecutor(4) as ex:
        for t, d in all_tiles(MmapSource(open(sys.argv[1], "rb"))):
            if t[0] != 14: continue
            chunk.append((t, d))
            if len(chunk) == 200: jobs.append(ex.submit(work, chunk)); chunk = []
        jobs.append(ex.submit(work, chunk)); R = [j.result() for j in jobs]
    g = np.array([r for rows, _ in R for r in rows], float)
    print("in the tiles", sum(s for _, s in R), "| counted once", int(g[:, 2].sum()), "| squares", len(g), "| roofs km2", round(g[:, 3].sum() / 1e6, 1))
    np.savez_compressed(sys.argv[2], x=g[:, 0].astype("i4"), y=g[:, 1].astype("i4"), n=g[:, 2].astype("i4"), a=g[:, 3].astype("f4"), ah=g[:, 4].astype("f4"), p=g[:, 5].astype("f4"))


if __name__ == "__main__":
    main()
