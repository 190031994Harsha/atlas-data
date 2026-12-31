"""Takes named points of forbidden groups out of a finished PMTiles file, without building it again.

    python tools/strip_tiles.py IN.pmtiles OUT.pmtiles LAYER [LAYER ...]        prints only counts, never a name

A stopgap for the publication (pages.yml) until the tile files are built again with the repaired filter. The words come from rules/no_label.yaml,
all groups (read by check_common.Labels; settlements, roads and stations keep their names as the rules say), the same that the filter and the checks use. Every other feature keeps its bytes. Needs: pmtiles, mapbox-vector-tile, pyyaml.
"""
import gzip, sys
from functools import lru_cache
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_common import Labels, forgiven
from mapbox_vector_tile.Mapbox import vector_tile_pb2 as pb
from pmtiles.reader import MmapSource, Reader, all_tiles
from pmtiles.tile import Compression, zxy_to_tileid
from pmtiles.writer import Writer

LABELS = Labels()


@lru_cache(1 << 20)
def suspect(name: str) -> bool:
    return bool(LABELS.hit(name)) or LABELS.depends(name)


def strip(raw: bytes, layers: set[str]) -> tuple[bytes, int]:
    """The tile without the forbidden features; texts that nobody uses any more are emptied, else the name would stay in the file."""
    t = pb.tile(); t.ParseFromString(raw); gone = 0
    for l in t.layers:
        if l.name not in layers:
            continue
        text = [v.string_value for v in l.values]
        words = {i for i, v in enumerate(text) if v and suspect(v)}
        if not words:
            continue
        out = []
        for i, f in enumerate(l.features):
            if mine := words & set(f.tags[1::2]):
                tags = {l.keys[k]: text[v] for k, v in zip(f.tags[::2], f.tags[1::2])}
                if any((g := LABELS.hit(text[v], tags)) and not forgiven(g, l.name, tags) for v in mine):
                    out.append(i)
        if not out:
            continue
        dead = {v for i in out for v in l.features[i].tags[1::2]}
        for i in reversed(out):
            del l.features[i]
        for v in dead - {v for f in l.features for v in f.tags[1::2]}:
            l.values[v].Clear(); l.values[v].string_value = ""
        gone += len(out)
    for i in reversed([i for i, l in enumerate(t.layers) if not l.features]):
        if gone:
            del t.layers[i]
    return (t.SerializeToString() if gone else raw), gone


def main(src: str, dst: str, *layers: str) -> int:
    n = tiles = hit = 0
    with open(src, "rb") as f, open(dst, "wb") as o:
        get = MmapSource(f); r = Reader(get); head, w = r.header(), Writer(o)
        packed = head["tile_compression"] == Compression.GZIP
        for zxy, data in all_tiles(get):
            new, gone = strip(gzip.decompress(data) if packed else data, set(layers))
            if gone:
                data = gzip.compress(new, 9, mtime=0) if packed else new
                n += gone; hit += 1
            w.write_tile(zxy_to_tileid(*zxy), data); tiles += 1
        w.finalize({k: v for k, v in head.items() if k in ("tile_type", "tile_compression", "min_lon_e7", "min_lat_e7", "max_lon_e7", "max_lat_e7", "center_zoom", "center_lon_e7", "center_lat_e7")}, r.metadata())
    print(f"{Path(src).name}: {tiles} tiles, {n} features dropped in {hit} tiles")
    return n


if __name__ == "__main__":
    main(*sys.argv[1:])
