"""Look into a finished buildings.pmtiles: every name against the no-label rules (never printed), attributes, counts, tile sizes.
python pipelines/buildings/check_tiles.py FILE [share of tiles for the counts, default 0.05]"""
import collections, gzip, random, re, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import mapbox_vector_tile as mvt
from pmtiles.reader import MmapSource, Reader, all_tiles
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pipelines.common.no_label import NoLabel


def strings(d: bytes):
    """String values of a tile without decoding the geometry: values are stored once per layer as 0x22 len 0x0a len text."""
    i = 0
    while (i := d.find(b"\x0a", i + 1)) > 0:
        if i >= 2 and d[i - 2] == 0x22 and i + 1 < len(d) and d[i - 1] == d[i + 1] + 2:
            yield d[i + 2:i + 2 + d[i + 1]].decode("utf-8", "replace")


def work(chunk):
    names, cnt, keys = set(), collections.Counter(), collections.Counter()
    for z, d, full in chunk:
        d = gzip.decompress(d); names.update(strings(d))
        if full:
            F = mvt.decode(d)["b"]["features"]; cnt[z] += len(F)
            if z == 14: keys.update(k for f in F for k in f["properties"])
    return names, cnt, keys


def main():
    src = sys.argv[1]; share = float(sys.argv[2]) if len(sys.argv) > 2 else .05; r = random.Random(1); chunk, jobs, big, n = [], [], 0, 0
    with ProcessPoolExecutor(4) as ex:
        for (z, _, _), d in all_tiles(MmapSource(open(src, "rb"))):
            n += 1; big = max(big, len(d)); chunk.append((z, d, r.random() < share))
            if len(chunk) == 400: jobs.append(ex.submit(work, chunk)); chunk = []
        jobs.append(ex.submit(work, chunk)); R = [j.result() for j in jobs]
    names = set().union(*(a for a, _, _ in R)); rules = NoLabel(); bad = sum(not rules.name_ok(x) for x in names)
    print("tiles", n, "| largest", big, "bytes | different names", len(names), "| against the rules:", bad)
    print("in the sample:", dict(sum((b for _, b, _ in R), collections.Counter())), dict(sum((c for _, _, c in R), collections.Counter())))
    sys.exit(bad > 0)


if __name__ == "__main__":
    main()
