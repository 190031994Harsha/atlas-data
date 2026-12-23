"""Decodes a finished PMTiles file and looks for things that may not be labelled, and for boundary layers.

    python -m pipelines.common.tiles_check FILE.pmtiles [--forbid-layer boundaries] [--max-zoom 15]

Prints totals only. Exit code 1 if anything is found.
"""
from __future__ import annotations
import argparse, gzip, sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pmtiles.reader import MmapSource, Reader, all_tiles
from .no_label import BORDER_NAME, NoLabel

FORBIDDEN_KINDS = {"military", "naval_base", "barracks", "bunker", "range", "danger_area", "launchpad", "spaceport", "radar", "ammunition", "storage_tank", "airfield"}


def varint(b, i):
    n = s = 0
    while True:
        c = b[i]; i += 1
        n |= (c & 127) << s
        if c < 128:
            return n, i
        s += 7


def fields(b):
    i = 0
    while i < len(b):
        key, i = varint(b, i)
        wire = key & 7
        if wire == 0:
            v, i = varint(b, i)
        elif wire == 2:
            n, i = varint(b, i); v = b[i:i + n]; i += n
        elif wire == 5:
            v = b[i:i + 4]; i += 4
        else:
            v = b[i:i + 8]; i += 8
        yield key >> 3, v


def layers(tile: bytes):
    """(layer name, keys, string values or None, features as raw bytes)"""
    for no, layer in fields(tile):
        if no != 3:
            continue
        name, keys, values, feats = "", [], [], []
        for f, v in fields(layer):
            if f == 1: name = v.decode()
            elif f == 2: feats.append(v)
            elif f == 3: keys.append(v.decode())
            elif f == 4: values.append(next((x.decode("utf-8", "replace") for n, x in fields(v) if n == 1), None))
        yield name, keys, values, feats


def attributes(feature: bytes, keys, values):
    for f, v in fields(feature):
        if f == 2:
            i, ids = 0, []
            while i < len(v):
                n, i = varint(v, i); ids.append(n)
            return {keys[ids[k]]: values[ids[k + 1]] for k in range(0, len(ids), 2) if isinstance(values[ids[k + 1]], str)}
    return {}


def as_osm(layer: str, a: dict) -> dict:
    """Gives the filter the context it needs: a road name or a settlement name is allowed."""
    tags = {k: v for k, v in a.items() if k.startswith("name") or k in {"en", "te", "name", "kind", "kind_detail", "k"}}
    kind = a.get("kind_detail") or a.get("kind") or ""
    if layer in {"roads", "road"} and a.get("kind") not in {"rail", "ferry", "aeroway"}: tags["highway"] = "road"
    if layer in {"places", "place", "district", "mandal", "village", "town", "state"}: tags["place"] = "village"
    if layer == "pois" and kind in {"station", "train_station"} or a.get("k") == "rail": tags["railway"] = "station"
    if layer == "pois" and kind == "fuel" or a.get("k") == "fuel": tags["amenity"] = "fuel"
    return tags


RULES = None


def check(chunk):
    global RULES
    RULES = RULES or NoLabel()
    bad, seen, count = Counter(), set(), Counter()
    for tile in chunk:
        if tile[:2] == b"\x1f\x8b":
            tile = gzip.decompress(tile)
        count["tiles"] += 1
        for name, keys, values, feats in layers(tile):
            count[f"layer {name}"] += len(feats)
            if name not in {"roads", "places", "pois", "p", "village", "mandal", "town"}:
                border = {i for i, v in enumerate(values) if isinstance(v, str) and BORDER_NAME.search(v)}
                if border: bad["names of borders"] += len(border)
            suspect = {i for i, v in enumerate(values) if isinstance(v, str) and (v in FORBIDDEN_KINDS or RULES.depends(v) or not RULES.name_ok(v))}
            if not suspect:
                continue
            for f in feats:
                a = attributes(f, keys, values)
                if {a.get("kind"), a.get("kind_detail"), a.get("k")} & FORBIDDEN_KINDS or RULES.verdict(as_osm(name, a)).drop:
                    bad[f"{name}"] += 1
    return bad, count


def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("file"); p.add_argument("--forbid-layer", action="append", default=[])
    p.add_argument("--max-zoom", type=int, default=99)
    o = p.parse_args()
    bad, count = Counter(), Counter()
    with open(o.file, "rb") as f:
        source = MmapSource(f)
        chunk, jobs = [], []
        with ProcessPoolExecutor() as pool:
            for (z, x, y), data in all_tiles(source):
                if z > o.max_zoom: continue
                chunk.append(data)
                if len(chunk) == 400: jobs.append(pool.submit(check, chunk)); chunk = []
            jobs.append(pool.submit(check, chunk))
            for j in jobs:
                b, c = j.result(); bad += b; count += c
        head = Reader(source).header()
    for k, n in sorted(count.items()): print(f"{k}: {n}")
    print("zoom", head["min_zoom"], "to", head["max_zoom"])
    for layer in o.forbid_layer:
        if count[f"layer {layer}"]: bad[f"forbidden layer {layer}"] += 1
    print("features that may not be labelled:", sum(bad.values()), dict(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
