"""Invented squares only. python -m pytest pipelines/solid"""
import sys
from pathlib import Path
import mapbox_vector_tile as mvt
sys.path.insert(0, str(Path(__file__).parent))
import grid


def box(x, y, s=20): return {"type": "Polygon", "coordinates": [[(x, y), (x + s, y), (x + s, y + s), (x, y + s), (x, y)]]}


def test_grid():
    F = [(box(100, 100), {"h": 30, "a": 100}), (box(150, 100), {"h": 90, "a": 300}), (box(-30, 100), {"h": 500, "a": 999}), (box(4000, 4000), {"a": 50})]
    d = mvt.encode([{"name": "b", "features": [{"geometry": g, "properties": p} for g, p in F]}], default_options={"y_coord_down": True})
    rows, seen = grid.work([((14, 10, 20), d)])
    assert seen == 4 and sum(r[2] for r in rows) == 3  # the one whose middle lies in the neighbour tile is left out
    r = {(x, y): v for x, y, *v in rows}
    assert r[(80, 160)] == [2, 400, 30000, 90] and r[(87, 167)] == [1, 50, 2000, 40]
