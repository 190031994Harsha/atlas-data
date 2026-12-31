"""Makes a finished vector PMTiles file smaller without losing what one sees.

    python -m pipelines.common.thin IN.pmtiles OUT.pmtiles [--layers roads,water,...] [--drop-keys a,b] [--inside b] [--round h=5]

--layers     only these layers stay                           --drop-keys  attributes that no reader uses (a name ending in * is a beginning)
--inside L   in layer L a feature that lies completely outside its own tile goes. Tile makers put the houses of a 47 m wide rim into the neighbour
             tile as well; a house that crosses the line stays whole in both, so no reader sees a cut wall.
--round K=N  whole numbers of attribute K in steps of N
Then every tile is packed again with libdeflate at its highest level (plain gzip for every browser). Needs: pmtiles, mapbox-vector-tile, deflate.
"""
from __future__ import annotations
import argparse, gzip, json
from collections import Counter, deque
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import deflate
from mapbox_vector_tile.Mapbox import vector_tile_pb2 as pb
from pmtiles.reader import MmapSource, Reader, all_tiles
from pmtiles.tile import Compression, zxy_to_tileid
from pmtiles.writer import Writer


def outside(g, extent: int) -> bool:
    """True if the feature lies completely beyond one side of its tile."""
    x = y = i = 0; x0 = y0 = 1 << 30; x1 = y1 = -x0; n = len(g)
    while i < n:
        c = g[i]; i += 1
        if c & 7 == 7: continue
        for _ in range(c >> 3):
            a, b = g[i], g[i + 1]; i += 2
            x += (a >> 1) ^ -(a & 1); y += (b >> 1) ^ -(b & 1)
            if x < x0: x0 = x
            if x > x1: x1 = x
            if y < y0: y0 = y
            if y > y1: y1 = y
    return x1 < 0 or y1 < 0 or x0 > extent or y0 > extent


def number(v) -> int | None:
    for k in ("uint_value", "int_value", "sint_value"):
        if v.HasField(k): return getattr(v, k)
    return None


def unused(key: str, drop: set[str]) -> bool:
    return key in drop or any(d.endswith("*") and key.startswith(d[:-1]) for d in drop)


def thin(raw: bytes, layers: set[str] | None, drop: set[str], inside: set[str], steps: dict[str, int]) -> tuple[bytes, Counter]:
    old, new, count = pb.tile(), pb.tile(), Counter()
    old.ParseFromString(raw)
    for l in old.layers:
        if layers is not None and l.name not in layers:
            count[f"layer {l.name} left out"] += len(l.features); continue
        out = new.layers.add(); out.name, out.version, out.extent = l.name, l.version, l.extent
        keep_key: dict[int, int] = {}; values: dict = {}; plain: dict[tuple[int, int], int] = {}
        gone = {i for i, k in enumerate(l.keys) if unused(k, drop)}; step = {i: steps[k] for i, k in enumerate(l.keys) if k in steps}
        for f in l.features:
            if l.name in inside and outside(f.geometry, l.extent):
                count[f"{l.name}: outside the tile"] += 1; continue
            g = out.features.add(); g.type = f.type; g.geometry.MergeFrom(f.geometry)
            if f.HasField("id"): g.id = f.id
            t = f.tags; tags = []
            for j in range(0, len(t), 2):
                k, v = t[j], t[j + 1]
                if k in gone: continue
                at = plain.get((k if k in step else -1, v))
                if at is None:
                    val = l.values[v]
                    if k in step and (n := number(val)) is not None:
                        val = pb.tile.value(); val.uint_value = max(step[k], int(n / step[k] + .5) * step[k])
                    mark = val.SerializeToString(); at = values.get(mark)
                    if at is None: at = values[mark] = len(out.values); out.values.add().CopyFrom(val)
                    plain[(k if k in step else -1, v)] = at
                if k not in keep_key: keep_key[k] = len(out.keys); out.keys.append(l.keys[k])
                tags += (keep_key[k], at)
            g.tags.extend(tags); count[f"{l.name}: kept"] += 1
        if not out.features: del new.layers[-1]
    return new.SerializeToString(), count


def bundle(tiles, **how):
    out, total = [], Counter()
    for zxy, data in tiles:
        raw, c = thin(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data, **how); total += c
        if raw: out.append((zxy, bytes(deflate.gzip_compress(raw, 12))))
    return out, total


def main() -> None:
    p = argparse.ArgumentParser(); p.add_argument("src"); p.add_argument("dst"); p.add_argument("--layers"); p.add_argument("--drop-keys", default="")
    p.add_argument("--inside", default=""); p.add_argument("--round", action="append", default=[]); p.add_argument("--workers", type=int, default=4); o = p.parse_args()
    words = lambda s: {x for x in s.split(",") if x}
    how = dict(layers=words(o.layers) if o.layers else None, drop=words(o.drop_keys), inside=words(o.inside), steps={k: int(v) for k, v in (r.split("=") for r in o.round)})
    total, before, after = Counter(), Counter(), Counter()
    with open(o.src, "rb") as f, open(o.dst, "wb") as t, ProcessPoolExecutor(o.workers) as pool:
        get = MmapSource(f); r = Reader(get); head, meta = r.header(), r.metadata(); w = Writer(t); jobs: deque = deque()

        def take():
            tiles, c = jobs.popleft().result(); total.update(c)
            for zxy, data in tiles: w.write_tile(zxy_to_tileid(*zxy), data); after[zxy[0]] += len(data)

        part = []
        for zxy, data in all_tiles(get):
            part.append((zxy, data)); before[zxy[0]] += len(data)
            if len(part) == 250:
                jobs.append(pool.submit(partial(bundle, **how), part)); part = []
                if len(jobs) > 40: take()
        if part: jobs.append(pool.submit(partial(bundle, **how), part))
        while jobs: take()
        lists = meta.get("vector_layers")
        if lists is None and "json" in meta: lists = json.loads(meta["json"]).get("vector_layers")
        if lists:
            lists = [{**l, "fields": {k: v for k, v in l.get("fields", {}).items() if not unused(k, how["drop"])}} for l in lists if how["layers"] is None or l["id"] in how["layers"]]
            meta["vector_layers"] = lists
        head = {k: v for k, v in head.items() if k in ("tile_type", "min_lon_e7", "min_lat_e7", "max_lon_e7", "max_lat_e7", "center_zoom", "center_lon_e7", "center_lat_e7")}
        w.finalize({**head, "tile_compression": Compression.GZIP}, meta)
    for z in sorted(before): print(f"zoom {z}: {before[z] / 1e6:.2f} -> {after[z] / 1e6:.2f} MB")
    print(f"all: {sum(before.values()) / 1e6:.1f} -> {sum(after.values()) / 1e6:.1f} MB")
    for k, n in sorted(total.items()): print(f"{k}: {n}")


if __name__ == "__main__":
    main()
