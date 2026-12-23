"""python pipelines/buildings/test_join.py : small checks with invented places."""
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np, shapely
from osm_prep import metres, NoLabel, kind, public_name
from part import join, known_heights
from lines import fill_heights, round_area
r = NoLabel()
for n, ok in [("Surgeon Dr.Invented Person", False), ("Dr Invented Hospital", False), ("Invented General Hospital", True), ("Invented House", False), ("Invented Naval Hospital", False), ("Invented APSP Hospital", False)]:
    assert (public_name({"amenity": "hospital", "name": n}, 7, r) is not None) == ok, n
assert kind({"amenity": "school", "building": "yes"}) == (6, True)
g = np.array([shapely.box(0, 0, .0001, .0001), shapely.box(.001, 0, .0012, .0002), shapely.box(.002, 0, .0021, .0001)])
marks = [(shapely.box(-.01, -.01, .0015, .01), True, False, 6, "Invented School"), (g[0], True, True, 1, None),
         (shapely.Point(.00115, .0001), False, False, 8, "Invented Temple"), (g[2], True, True, 1, None), (shapely.Point(.00205, .00005), False, False, 3, None)]
t, n = join(g, np.array([.00005, .0011, .00205]), np.array([.00005, .0001, .00005]), np.array([100, 400., 100]), marks)
assert t.tolist() == [6, 8, 1] and n.tolist() == [None, "Invented Temple", None], (t, n)
h, e = fill_heights(np.full(8, 80.5001), np.full(8, 16.5001), np.array([3, 4, 5, 3, 4, 0, 3, 4.]))
assert h[5] == 4 and e.sum() == 1 and round_area(np.array([3., 103, 6120])).tolist() == [5, 100, 6000]
h, e = fill_heights(np.full(12, 80.5), np.full(12, 16.5), np.array([9.] * 6 + [3.] * 5 + [0]), np.array([200.] * 6 + [20] * 6)); assert h[-1] == 3
assert [metres(t) for t in ({"height": "20 m"}, {"building:levels": "12"}, {"building:levels": "x"}, {"height": "900"}, {"height": "100", "building:levels": "1"})] == [20, 37, 0, 0, 4]
assert np.isnan(known_heights(g, np.array([.00005, .0011, .00205]), np.array([.00005, .0001, .00005]), [(g[1], 37.0)])).tolist() == [True, False, True]
print("ok")
