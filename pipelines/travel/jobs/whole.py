"""python pipelines/travel/jobs/whole.py IN.osm.pbf OUT.osm.pbf      takes corners out of ways whose points are not in the file (extracts of states end somewhere); the no-label filter needs whole lines"""
import sys
import osmium
from osmium.osm import WAY
mended = 0
with osmium.SimpleWriter(sys.argv[2], overwrite=True) as out:
    for w in osmium.FileProcessor(sys.argv[1]).with_locations().with_filter(osmium.filter.EntityFilter(WAY)).handler_for_filtered(out):
        good = [n.ref for n in w.nodes if n.location.valid()]
        if len(good) == len(w.nodes): out.add(w); continue
        mended += 1
        if len(good) > 1: out.add(w.replace(nodes=good))
print("ways without some of their points:", mended)
