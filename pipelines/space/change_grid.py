"""The common grid of the change map: UTM zone 44 for the whole state, cells of 120 m, blocks of 500 x 500 cells (60 km)."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import shapely
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[2]
CRS, CELL, N = 32644, 120, 500
SIDE = CELL * N
TO, BACK = Transformer.from_crs(4326, CRS, always_xy=True), Transformer.from_crs(CRS, 4326, always_xy=True)


def utm(geometry): return shapely.transform(geometry, lambda c: np.column_stack(TO.transform(c[:, 0], c[:, 1])))
def lonlat(geometry): return shapely.transform(geometry, lambda c: np.column_stack(BACK.transform(c[:, 0], c[:, 1])))


def state(): return shapely.make_valid(shapely.from_geojson(json.dumps(json.loads((ROOT / "out/units/ap.geojson").read_text())["features"][0]["geometry"])))


def box(bx, by): return shapely.box(bx * SIDE, by * SIDE, (bx + 1) * SIDE, (by + 1) * SIDE)


def blocks():
    s = utm(state()); x0, y0, x1, y1 = s.bounds; shapely.prepare(s)
    return [(x, y) for x in range(int(x0 // SIDE), int(x1 // SIDE) + 1) for y in range(int(y0 // SIDE), int(y1 // SIDE) + 1) if s.intersects(box(x, y))]


def inside(bx, by):
    """Cells of the block whose middle lies in the state."""
    from rasterio.features import rasterize
    from rasterio.transform import from_bounds
    return rasterize([utm(state())], out_shape=(N, N), transform=from_bounds(*box(bx, by).bounds, N, N)).astype(bool)
