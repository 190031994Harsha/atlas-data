"""Features per zoom of a point tile file; fails if much is missing: count_features.py FILE EXPECTED"""
import collections, gzip, sys
import mapbox_vector_tile as mvt
from pmtiles.reader import MmapSource, all_tiles
c, big = collections.Counter(), 0
for (z, _, _), d in all_tiles(MmapSource(open(sys.argv[1], "rb"))):
    big = max(big, len(d))
    for l in mvt.decode(gzip.decompress(d)).values(): c[z] += len(l["features"])
print("features per zoom:", dict(c), "| largest tile", big, "bytes"); sys.exit(sum(c.values()) < .98 * int(sys.argv[2]))
