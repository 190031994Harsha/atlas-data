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
    assert r[(160, 320)] == [2, 400, 30000, 90] and r[(175, 335)] == [1, 50, 2000, 40]


def test_skyline(tmp_path, monkeypatch):
    import numpy as np, skyline
    from pmtiles.reader import MmapSource, all_tiles
    import gzip
    # a town of 6 x 6 dense squares, a hamlet of one thin square far away
    x, y = np.meshgrid(np.arange(188000, 188012), np.arange(118000, 118012)); x = np.r_[x.ravel(), 188600]; y = np.r_[y.ravel(), 118600]
    a = np.r_[np.full(144, 6250.), 300.]; np.savez(tmp_path / "g.npz", x=x, y=y, n=np.full(145, 50), a=a, ah=a * 50, p=np.full(145, 90.))
    monkeypatch.setattr(sys, "argv", ["", str(tmp_path / "g.npz"), str(tmp_path / "s.pmtiles")]); skyline.main()
    per = {}
    for (z, _, _), d in all_tiles(MmapSource(open(tmp_path / "s.pmtiles", "rb"))): per.setdefault(z, []).extend(mvt.decode(gzip.decompress(d))["s"]["features"])
    assert set(per) == set(range(7, 14)) and len(per[12]) == 36 and len(per[13]) == 144  # the town is there at every zoom, the hamlet never
    assert all(f["properties"]["h"] == 70 for f in per[12]) and sum(f["properties"]["n"] for f in per[8]) >= 6400  # thin edge cells are left out from far
