"""buildings.pmtiles + grid.npz -> towns-far.pmtiles, zoom 9 to 12, layer b: towns as many small bodies and villages as a few, for the view from zoom 10 to 13.7.
python pipelines/solid/towns_far.py buildings.pmtiles grid.npz towns-far.pmtiles EXTRACT.osm.pbf        (extract: a fresh one, see skyline.py)
The buildings of a tile are split again and again along the widest free line near the middle, seen in the main direction of their walls: such lines are the
real streets, canals and parks. What is left is one body: the box around its buildings, turned like them, a little smaller where little is built.
A village shows its bodies from smaller sizes on (VILLAGES); its largest body at each zoom has at least size class 1, so that a phone, which leaves out class 0, shows it, too.
h height in dm (as in skyline.py, whole metres), k tone + 8 * size class: tone 0 to 5 roofs of houses, 6 and 7 one large roof; size class by roof area 0 to 3.
The layer has the name `b` so that tools/check_cut.py looks at it as at buildings."""
import gzip, json, math, os, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import grid, skyline

EXTENT = 4096  # of the source
OUT = 2048  # of the result: 4.6 m at zoom 12; coarser numbers make a smaller file
# zoom of the tile: longest side of a body in m, roofs (m2) its place needs, roof (m2) a body needs, most bodies in a tile
LEVELS = {9: (560, 150_000, 13000, 1000), 10: (330, 60_000, 5000, 2000), 11: (195, 50_000, 2000, 3000), 12: (106, 34_000, 800, 4500)}
# villages (dense from the share THIN on): longest side of a body, roofs (m2) the place needs, roof (m2) its largest body needs, most bodies of one village, roof (m2) of the others
VILLAGES = {10: (330, 19_000, 2500, 1, 0), 11: (240, 9000, 1000, 2, 2500), 12: (150, 4000, 420, 3, 1000)}; THIN = .06
LARGE = {10: 1, 11: 4}  # most bodies of a place that counts as a town only from zoom 12 on
# a town with less than SMALL m2 of roofs shows its thinner edge, too: roof (m2) a body needs there
SMALL, EDGE = 500_000, {12: 640}
SIZES = {9: (30_000, 60_000, 110_000), 10: (11_000, 20_000, 38_000), 11: (3800, 7000, 12_000), 12: (1000, 1800, 3200)}


def read(d):
    """Buildings of one tile: middle x, y, long side, short side, angle, roof m2, height dm. Lengths in tile units; each building once."""
    from mapbox_vector_tile.Mapbox import vector_tile_pb2 as pb
    t = pb.tile(); t.ParseFromString(gzip.decompress(d) if d[:2] == b"\x1f\x8b" else d); xs, ys, first, a, h = [], [], [], [], []
    for l in t.layers:
        if l.name != "b": continue
        keys = list(l.keys); val = [v.int_value or v.uint_value or v.sint_value or v.double_value or v.float_value for v in l.values]
        ih, ia = (keys.index(k) if k in keys else -1 for k in "ha")
        for f in l.features:
            if not grid.middle(f.geometry, l.extent): continue
            tags = f.tags; p = {tags[i]: val[tags[i + 1]] for i in range(0, len(tags), 2)}
            if not p.get(ia): continue
            g = f.geometry; x = y = i = 0; n = len(xs)
            while i < len(g):
                c = g[i]; i += 1
                if c & 7 == 7: break
                for _ in range(c >> 3):
                    dx, dy = g[i], g[i + 1]; i += 2; x += (dx >> 1) ^ -(dx & 1); y += (dy >> 1) ^ -(dy & 1); xs.append(x); ys.append(y)
            first.append(n); a.append(p[ia]); h.append(p.get(ih) or 40)
    if not first: return None
    x, y, first = np.array(xs, float), np.array(ys, float), np.array(first); last = np.r_[first[1:], len(x)] - 1; which = np.repeat(np.arange(len(first)), last - first + 1)
    nx, ny = np.r_[x[1:], 0], np.r_[y[1:], 0]; nx[last], ny[last] = x[first], y[first]; dx, dy = nx - x, ny - y
    # directions of walls repeat every quarter turn: add them up with four times the angle, long walls count more
    w = dx * dx + dy * dy; t4 = 4 * np.arctan2(dy, dx); angle = np.arctan2(np.add.reduceat(w * np.sin(t4), first), np.add.reduceat(w * np.cos(t4), first)) / 4
    c, s = np.cos(angle)[which], np.sin(angle)[which]; u, v = x * c + y * s, y * c - x * s
    u0, u1, v0, v1 = (f.reduceat(q, first) for f, q in ((np.minimum, u), (np.maximum, u), (np.minimum, v), (np.maximum, v)))
    c, s = np.cos(angle), np.sin(angle); mu, mv = (u0 + u1) / 2, (v0 + v1) / 2
    return np.c_[mu * c - mv * s, mu * s + mv * c, u1 - u0, v1 - v0, angle, a, h]


def seen(b, angle):
    """Boxes of the buildings along the direction `angle` and across: low and high edges"""
    c, s = math.cos(angle), math.sin(angle); u, v = b[:, 0] * c + b[:, 1] * s, b[:, 1] * c - b[:, 0] * s
    d = b[:, 4] - angle; cd, sd = np.abs(np.cos(d)), np.abs(np.sin(d)); hu, hv = (b[:, 2] * cd + b[:, 3] * sd) / 2, (b[:, 2] * sd + b[:, 3] * cd) / 2
    return (u - hu, u + hu), (v - hv, v + hv)


def best_line(lo, hi):
    """Widest gap near the middle -> (worth, order, buildings before the line)"""
    o = np.argsort(lo + hi); l, h = lo[o], np.maximum.accumulate(hi[o]); low = np.minimum.accumulate(l[::-1])[::-1]
    a, b = l[0] if len(l) == 1 else low[0], h[-1]; gap = low[1:] - h[:-1]; at = (low[1:] + h[:-1]) / 2
    worth = np.minimum(gap, .12 * (b - a)) - .45 * np.abs(at - (a + b) / 2); i = int(worth.argmax())
    return worth[i], o, i + 1


def needs(town, village, official=False):
    """Roof area a body needs at each zoom, by the roof area of its place; endless where the place is not shown. One row for each square."""
    t, v = np.broadcast_arrays(np.asarray(town, float), np.asarray(village, float)); rows = []
    for z, (_, place, roof, _) in LEVELS.items():
        _, size, least, *_ = VILLAGES.get(z, (0, np.inf, np.inf))
        rows.append(np.where((t >= place) | official, np.where(t < SMALL, EDGE.get(z, roof), roof), np.where(np.maximum(t, v) < size, np.inf, np.where(t >= LEVELS[12][1], roof, least))))
    return np.stack(rows, -1)


def split(b, m, out, levels, need, village):
    """b: buildings, m: metres of a tile unit, need: roof area a body needs at each zoom (see `needs`), village: number of the village of each building, below 0 = place of LARGE, 0 = town.
    Adds (zoom, x, y, long, short, angle, h, roof, largest roof, village)."""
    todo = [(np.arange(len(b)), levels)]
    while todo:
        i, left = todo.pop(); q = b[i]; w = q[:, 5]
        angle = math.atan2((w * np.sin(4 * q[:, 4])).sum(), (w * np.cos(4 * q[:, 4])).sum()) / 4
        (u0, u1), (v0, v1) = seen(q, angle); a, e, c, f = u0.min(), u1.max(), v0.min(), v1.max(); L, W = e - a, f - c; long = max(L, W) * m
        side = VILLAGES if left[0] in VILLAGES and (village[i] > 0).all() else LEVELS
        while left and (len(i) == 1 or long <= side.get(left[0], LEVELS[left[0]])[0]):
            z = left[0]; left = left[1:]; roof = w.sum()
            if roof < need[i, levels.index(z)].min(): continue
            o = np.argsort(q[:, 6]); s = w[o].cumsum(); h = (q[o[np.searchsorted(s, .85 * s[-1])], 6] + (w * q[:, 6]).sum() / roof) / 2
            shrink = min(.95, .12 + math.sqrt(1.35 * roof / max(1, L * W * m * m))) if len(i) > 1 else 1
            mu, mv = ((a + e) / 2 + ((u0 + u1) / 2 * w).sum() / roof) / 2, ((c + f) / 2 + ((v0 + v1) / 2 * w).sum() / roof) / 2
            mu = min(max(mu, a + L * shrink / 2), e - L * shrink / 2); mv = min(max(mv, c + W * shrink / 2), f - W * shrink / 2)  # never beyond its own buildings
            cs, sn = math.cos(angle), math.sin(angle); out.append((z, mu * cs - mv * sn, mu * sn + mv * cs, L * shrink, W * shrink, angle, h, roof, w.max(), village[i[w.argmax()]]))
        if not left: continue
        lines = [best_line(*r) for r, n, o in (((u0, u1), L, W), ((v0, v1), W, L)) if n >= .62 * o]
        _, o, n = max(lines, key=lambda x: x[0]); todo += [(i[o[:n]], left), (i[o[n:]], left)]


def work(chunk):
    """[(x, y, bytes, cells, what they need, their village)] -> rows zoom, x, y of the middle in the world (0 to 1), long, short (world), angle, h, roof, largest roof, village"""
    rows = []
    for tx, ty, d, cell, need, village in chunk:
        b = read(d)
        if b is None: continue
        at = (b[:, 1] * 16 // EXTENT).astype(int) * 16 + (b[:, 0] * 16 // EXTENT).astype(int); at = np.clip(at, 0, 255)
        of, name = np.full((256, len(LEVELS)), np.inf), np.zeros(256); of[cell] = need; name[cell] = village; of, name = of[at], name[at]
        keep = np.isfinite(of).any(1); b, of, name = b[keep], of[keep], name[keep]
        if not len(b): continue
        lat = math.atan(math.sinh(math.pi * (1 - 2 * (ty + .5) / 2**14))); m = 40075016.686 * math.cos(lat) / 2**14 / EXTENT; out = []
        split(b, m, out, tuple(LEVELS), of, name); r = np.array(out).reshape(-1, 10); w = 2**14 * EXTENT
        r[:, 1] = r[:, 1] / w + tx / 2**14; r[:, 2] = r[:, 2] / w + ty / 2**14; r[:, 3:5] /= w; rows.append(r)
    return np.concatenate(rows) if rows else np.zeros((0, 10))


def corners(r):
    """n x 4 x 2 corners in the world (0 to 1)"""
    c, s, l, w = np.cos(r[:, 5]), np.sin(r[:, 5]), r[:, 3] / 2, r[:, 4] / 2
    return np.stack([np.stack([r[:, 1] + a * l * c - b * w * s, r[:, 2] + a * l * s + b * w * c], 1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 1)


def tones(r):
    """Colours are only drawing, not a fact: a steady mixture of roofs by the place of the body; one large roof looks like a hall."""
    dice = (np.floor(r[:, 1] * 2**26) * 73856093 + np.floor(r[:, 2] * 2**26) * 19349663) % 1000 / 1000
    k = np.searchsorted([.27, .5, .7, .84, .95], dice, side="right")
    hall = (r[:, 8] > 700) & (r[:, 8] > .6 * r[:, 7])
    return np.where(hall, np.where(dice < .3, 7, 6), k)


def rank(r):
    """0 for the largest body of every village at every zoom, 1 for the next one ...; -1 for towns"""
    at = np.full(len(r), -1); o = np.lexsort((-r[:, 7], r[:, 9], r[:, 0])); o = o[r[o, 9] != 0]
    if len(o): first = np.flatnonzero(np.r_[True, (np.diff(r[o][:, [0, 9]], axis=0) != 0).any(1)]); at[o] = np.arange(len(o)) - np.repeat(first, np.diff(np.r_[first, len(o)]))
    return at


def few(r):
    """Without the smaller bodies of large villages"""
    at, z, keep = rank(r), r[:, 0], np.ones(len(r), bool)
    for q, (_, _, _, most, more) in VILLAGES.items(): i = (z == q) & (r[:, 9] > 0); keep[i] = (at[i] == 0) | (at[i] < most) & (r[i, 7] >= more)
    for q, most in LARGE.items(): i = (z == q) & (r[:, 9] < 0); keep[i] = at[i] < most
    return r[keep]


def write(path, r):
    import mapbox_vector_tile as mvt
    from pmtiles.tile import Compression, TileType, zxy_to_tileid
    from pmtiles.writer import Writer
    out = {}; k = tones(r); c = corners(r); best = rank(r) == 0
    for z in LEVELS:
        i = np.flatnonzero(r[:, 0] == z)
        if not len(i): continue
        t = np.floor(r[i, 1:3] * 2**z).astype(int)
        size = np.searchsorted(SIZES[z], r[i, 7], side="right"); size = np.maximum(size, best[i] & (r[i, 9] > 0)); o = np.lexsort((-r[i, 7], t[:, 1], t[:, 0])); i, t, size = i[o], t[o], size[o]
        ids, first, count = np.unique(t, axis=0, return_index=True, return_counts=True)
        for (x, y), f, n in zip(ids, first, count):
            F = []
            js = np.arange(f, f + min(n, LEVELS[z][3])); q = ((r[i[js], 1:3] * 2**z - (x, y)) * 32).astype(int)
            for j in js[np.lexsort((q[:, 0], q[:, 1]))]:  # neighbours beside each other: smaller files
                p = np.rint((c[i[j]] * 2**z - (x, y)) * OUT).astype(int).tolist()
                F.append({"geometry": {"type": "Polygon", "coordinates": [p + p[:1]]}, "properties": {"h": max(30, int(round(r[i[j], 6] / 10) * 10)), "k": int(k[i[j]] + 8 * size[j])}})
            out[zxy_to_tileid(z, int(x), int(y))] = gzip.compress(mvt.encode([{"name": "b", "features": F}], default_options={"y_coord_down": True, "extents": OUT}), mtime=0)
        print("zoom", z, "| bodies", len(i), "| tiles", len(ids), "| fullest", count.max(), "| cut off", int(np.maximum(0, count - LEVELS[z][3]).sum()), "| size classes", np.bincount(size), "| of villages", int((r[i, 9] > 0).sum()), "| villages", int(best[i].sum()), flush=True)
    lon = lambda x: int((x * 360 - 180) * 1e7); lat = lambda y: int(math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y)))) * 1e7)
    b = [lon(c[..., 0].min()), lat(c[..., 1].max()), lon(c[..., 0].max()), lat(c[..., 1].min())]
    with open(path, "wb") as f:
        w = Writer(f)
        for i in sorted(out): w.write_tile(i, out[i])
        w.finalize({"tile_type": TileType.MVT, "tile_compression": Compression.GZIP, "min_zoom": 9, "max_zoom": 12, "min_lon_e7": b[0], "min_lat_e7": b[1], "max_lon_e7": b[2], "max_lat_e7": b[3],
                    "center_zoom": 9, "center_lon_e7": (b[0] + b[2]) // 2, "center_lat_e7": (b[1] + b[3]) // 2},
                   {"name": "Towns from far", "attribution": "Buildings: Google Open Buildings; types and names © OpenStreetMap contributors (ODbL)",
                    "vector_layers": [{"id": "b", "minzoom": 9, "maxzoom": 12, "fields": {"h": "Number", "k": "Number"}}]})


def main():
    import shapely
    from pmtiles.reader import MmapSource, all_tiles
    sys.path.insert(0, str(Path(__file__).parents[2] / "tools"))
    from check_cut import areas
    source, cells, target, extract = sys.argv[1:5]; g = {k: v for k, v in np.load(cells).items()}
    if extract == "TRIAL": tree = None; print("trial without the mask: never publish this file")  # the published buildings are masked already
    else:
        found = areas(Path(extract))[0]
        if not found: sys.exit("no area found in the extract: is it complete? Nothing is built.")
        tree = shapely.STRtree(found); ok = skyline.free(skyline.squares(g["x"], g["y"], skyline.B), tree); g = {k: v[ok] for k, v in g.items()}  # the same mask as skyline.py
    p, size = skyline.places(g["x"], g["y"], g["a"])
    towns = json.loads((Path(__file__).parents[2] / "out/units/towns.json").read_text("utf-8"))["units"]
    official = skyline.official(g["x"], g["y"], p, size, [t["centre"] for t in towns if t.get("centre")])[p]  # a municipal town is shown at every zoom
    s = size[p]; town = official | (s >= LEVELS[12][1]); rest = np.flatnonzero(~town); v, name = np.zeros(len(s)), np.zeros(len(s), int)
    if len(rest): q, size = skyline.places(g["x"][rest], g["y"][rest], g["a"][rest], THIN); v[rest], name[rest] = size[q], q
    large = ~official & (s >= LEVELS[12][1]) & (s < LEVELS[10][1]); name[large] = -p[large]
    need = needs(s, v, official); use = np.flatnonzero(np.isfinite(need).any(1)); key = (g["x"][use] // 16).astype("i8") << 32 | g["y"][use] // 16
    o = np.argsort(key, kind="stable"); use, key = use[o], key[o]; ks, first = np.unique(key, return_index=True); part = dict(zip(ks.tolist(), np.split(use, first[1:])))
    jobs, chunk = [], []
    with ProcessPoolExecutor(int(os.environ.get("CORES", 4))) as ex:
        for (z, x, y), d in all_tiles(MmapSource(open(source, "rb"))):
            i = part.get(x << 32 | y) if z == 14 else None
            if i is None: continue
            chunk.append((x, y, d, g["y"][i] % 16 * 16 + g["x"][i] % 16, need[i], name[i]))
            if len(chunk) == 40: jobs.append(ex.submit(work, chunk)); chunk = []
        jobs.append(ex.submit(work, chunk)); r = np.concatenate([j.result() for j in jobs])
    if tree is not None:
        c = corners(r); lon = c[..., 0] * 360 - 180; lat = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * c[..., 1]))))
        r = r[skyline.free(shapely.polygons(np.stack([lon, lat], -1)), tree)]  # and no body may touch such an area either
    r = few(r); write(target, r); print("bytes", os.path.getsize(target))


if __name__ == "__main__":
    main()
