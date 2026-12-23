"""python -m unittest pipelines.space.change_test"""
import unittest
import numpy as np
import shapely
from pipelines.space.change_cover import cells, lasting
from pipelines.space.change_filter import forbidden, keep_items, keep_map
from pipelines.space.change_grid import lonlat
from pipelines.space.change_index import offset, season
from pipelines.space.change_map import patches, rule


def years(*v): return np.array(v, np.uint8)[:, None, None]


class Cover(unittest.TestCase):
    def one(self, early, late, name): return bool(lasting(years(*early), years(*late))[name][0, 0])

    def test_field_becomes_built(self): self.assertTrue(self.one((5, 11, 5), (7, 7, 8), "bare"))
    def test_one_green_year_is_enough_against(self): self.assertFalse(self.one((5, 5, 5), (7, 5, 7), "bare"))
    def test_bare_once_before(self): self.assertFalse(self.one((5, 8, 5), (7, 7, 7), "bare"))
    def test_tank_that_was_full_before(self): self.assertFalse(self.one((5, 1, 5), (1, 1, 1), "water"))
    def test_tank_that_dries(self): self.assertFalse(self.one((5, 5, 5), (1, 1, 5), "water"))
    def test_trees(self): self.assertTrue(self.one((2, 2, 2), (5, 11, 5), "trees")); self.assertFalse(self.one((2, 5, 2), (5, 5, 5), "trees"))
    def test_cloud_is_no_change(self): self.assertFalse(self.one((5, 10, 5), (7, 7, 7), "bare"))
    def test_cells(self): a = np.zeros((12, 24), bool); a[:, :6] = 1; self.assertEqual(cells(a).tolist(), [[50, 0]])


class Rule(unittest.TestCase):
    def setUp(self):
        self.c = {k: np.zeros((40, 40), np.uint8) for k in ("bare", "water", "trees")}
        self.s = {f"{k}{y}": np.full((40, 40), v) for k, v in (("top", .3), ("mid", .2), ("wetp", 0.), ("red", .15), ("swir", .3)) for y in ("2018", "2019", "2025", "2026", "a2025")}

    def put(self, **v):
        for k, x in v.items(): self.s[k][20, 20] = x
        return int(rule(self.c, self.s)[20, 20])

    def test_nothing(self): self.assertEqual(self.put(), 0)
    def test_bare(self): self.c["bare"][:] = 90; self.assertEqual(self.put(red2025=.22, red2026=.21), 1)
    def test_bare_only_one_year(self): self.c["bare"][:] = 90; self.assertEqual(self.put(red2026=.22), 0)
    def test_field_green_after_the_rain(self): self.c["bare"][:] = 90; self.assertEqual(self.put(red2025=.22, red2026=.21, mida2025=.7), 0)
    def test_river_sand(self): self.c["bare"][:] = 90; self.assertEqual(self.put(red2025=.36, red2026=.35), 0)

    def test_whole_landscape_brighter_is_no_change(self):
        self.c["bare"][:] = 90; self.s["red2025"] += .05; self.s["red2026"] += .05; self.assertEqual(int(rule(self.c, self.s)[20, 20]), 0)

    def test_water(self): self.c["water"][:] = 90; self.assertEqual(self.put(wetp2025=1, wetp2026=.9), 2); self.assertEqual(self.put(wetp2026=.1), 0)
    def test_missing_is_no_change(self): self.c["water"][:] = 90; self.assertEqual(self.put(wetp2025=np.nan, wetp2026=1), 0)

    def test_season_ignores_cloud(self):
        a = np.full((2, 4, 1, 1), np.nan); a[0, :, 0, 0] = (.1, .1, .3, .2); self.assertAlmostEqual(float(season(a)["top"][0, 0]), .5)

    def test_offset(self): self.assertEqual((offset(np.full(9, 500), 1000), offset(np.full(9, 1400), 1000), offset(np.full(9, 500), 0)), (0, 1000, 0))

    def test_small_groups_go(self):
        k = np.zeros((6, 6), np.uint8); k[0, 0] = 1; k[3, 1:4] = 2; self.assertEqual(sorted(set(patches(k).ravel())), [0, 2])


class Filter(unittest.TestCase):
    def test_whole_patch_goes_and_nothing_else(self):
        at = (3, 30, 1, 1); k = np.zeros((500, 500), np.uint8); k[100, 100:140] = 1; k[300, 300] = 2
        x, y = 3 * 60000 + 100 * 120 - 500, 31 * 60000 - 100 * 120
        area = lonlat(shapely.box(x - 100, y - 100, x, y)); bad = forbidden(k.shape, at, [area]); out = keep_map(k, bad)
        self.assertEqual((out == 1).sum(), 0); self.assertEqual((out == 2).sum(), 1)
        far, near = lonlat(shapely.Point(3 * 60000 + 300 * 120, 31 * 60000 - 300 * 120)), lonlat(shapely.Point(x + 3000, y))
        self.assertEqual([i["id"] for i in keep_items([{"id": "a", "at": list(far.coords[0])}, {"id": "b", "at": list(near.coords[0])}], out, bad, at)], ["a"])


if __name__ == "__main__": unittest.main()
