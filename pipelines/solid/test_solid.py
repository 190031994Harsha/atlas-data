"""Invented squares only. python -m pytest pipelines/solid"""
import sys
from pathlib import Path
import mapbox_vector_tile as mvt
import numpy as np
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
    import shapely, skyline
    from pmtiles.reader import MmapSource, all_tiles
    import gzip
    # a town of 6 x 6 dense squares, a hamlet of one thin square far away
    x, y = np.meshgrid(np.arange(188000, 188012), np.arange(118000, 118012)); x = np.r_[x.ravel(), 188600]; y = np.r_[y.ravel(), 118600]
    a = np.r_[np.full(144, 6250.), 300.]; np.savez(tmp_path / "g.npz", x=x, y=y, n=np.full(145, 50), a=a, ah=a * 50, p=np.full(145, 90.))
    monkeypatch.setattr(sys, "argv", ["", str(tmp_path / "g.npz"), str(tmp_path / "s.pmtiles"), "extract"])
    sys.path.insert(0, str(Path(__file__).parents[2] / "tools")); import check_cut
    monkeypatch.setattr(check_cut, "areas", lambda extract: ([shapely.box(0, 0, 1, 1)], [True])); skyline.main()
    per = {}
    for (z, _, _), d in all_tiles(MmapSource(open(tmp_path / "s.pmtiles", "rb"))): per.setdefault(z, []).extend(mvt.decode(gzip.decompress(d))["s"]["features"])
    assert set(per) == set(range(7, 14)) and len(per[12]) == 36 and len(per[13]) == 144  # the town is there at every zoom, the hamlet never
    assert all(f["properties"]["h"] == 70 for f in per[12]) and sum(f["properties"]["n"] for f in per[8]) >= 6400  # thin edge cells are left out from far


def test_cells_on_an_empty_area_go():
    import shapely
    from pipelines.solid.skyline import free, squares
    x = np.array([188000, 188001, 188005]); y = np.array([118000] * 3); b = squares(x, y, 18)
    tree = shapely.STRtree([shapely.centroid(b[0]).buffer(1e-5)])
    assert free(b, tree).tolist() == [False, True, True]


def houses(cx, cy, turn, n=6, step=30, w=20):
    """n x n square houses in rows, turned"""
    c, s = np.cos(turn), np.sin(turn); F = []
    for i in range(n):
        for j in range(n):
            u, v = (i - n / 2) * step, (j - n / 2) * step
            p = [(round(cx + (u + a) * c - (v + b) * s), round(cy + (u + a) * s + (v + b) * c)) for a, b in ((0, 0), (w, 0), (w, w), (0, w), (0, 0))]
            F.append((  {"type": "Polygon", "coordinates": [p]}, {"h": 60, "a": 130}))
    return F


def test_bodies_keep_the_street_free_and_turn_with_the_houses():
    import towns_far
    # two quarters of 180 units (about 100 m) with a street of 100 units between them, turned by 0.3
    F = houses(1000, 1000, .3) + houses(1000 + 280 * np.cos(.3), 1000 + 280 * np.sin(.3), .3)
    d = mvt.encode([{"name": "b", "features": [{"geometry": g, "properties": p} for g, p in F]}], default_options={"y_coord_down": True})
    b = towns_far.read(d); assert len(b) == 72 and np.allclose(b[:, 4], .3, atol=.05) and np.allclose(b[:, 2:4], 20, atol=1.5)
    r = towns_far.work([(11800, 7400, d, np.arange(256), towns_far.needs(np.full(256, 1e6), 0), np.zeros(256))]); fine = r[r[:, 0] == 12]
    assert len(fine) == 2 and np.allclose(fine[:, 5], .3, atol=.05) and np.allclose(fine[:, 6], 60) and np.isclose(fine[:, 7].sum(), 72 * 130)
    a, b = fine[:, 1:3] * 2**14 * 4096; assert np.hypot(*(a - b)) > fine[:, 3:5].max() * 2**14 * 4096 + 90  # the street
    assert not len(towns_far.work([(11800, 7400, d, np.arange(256), towns_far.needs(np.zeros(256), 0), np.zeros(256))]))  # squares taken away by the mask bring no body


def test_villages_have_a_few_bodies_and_one_for_the_phone():
    import towns_far
    F = [(g, {"h": 30, "a": 60}) for g, _ in houses(1000, 1000, .3, 9) + houses(1700, 1000, .3, 9)]  # two quarters with 81 small houses each: 9720 m2 of roofs
    d = mvt.encode([{"name": "b", "features": [{"geometry": g, "properties": p} for g, p in F]}], default_options={"y_coord_down": True})
    run = lambda town, village: towns_far.work([(11800, 7400, d, np.arange(256), towns_far.needs(np.full(256, town), village), np.full(256, 5))])
    assert not len(run(3000, 3000)) and set(run(0, 5000)[:, 0]) == {12} and set(run(0, 19500)[:, 0]) == {10, 11, 12}  # a hamlet nowhere, a village from its zoom on
    r = run(0, 19500); r = towns_far.few(r); best = towns_far.rank(r) == 0; assert (r[:, 9] == 5).all() and best.sum() == 3 and np.bincount(r[:, 0].astype(int))[10] == 1
    for z in (10, 11, 12): assert r[best & (r[:, 0] == z), 7] == r[r[:, 0] == z, 7].max()
    t = np.c_[r[:, :9], np.zeros(len(r))]; assert (towns_far.rank(t) == -1).all() and len(towns_far.few(t)) == len(t)  # towns are not touched


def test_towns_far_file(tmp_path, monkeypatch):
    import shapely, towns_far, check_cut
    from pmtiles.reader import MmapSource, all_tiles
    from pmtiles.tile import Compression, TileType, zxy_to_tileid
    from pmtiles.writer import Writer
    import gzip
    F = [f for i in range(4) for j in range(4) for f in houses(300 + i * 280, 300 + j * 280, 0)]
    with open(tmp_path / "b.pmtiles", "wb") as f:
        w = Writer(f); w.write_tile(zxy_to_tileid(14, 11800, 7400), gzip.compress(mvt.encode([{"name": "b", "features": [{"geometry": g, "properties": p} for g, p in F]}], default_options={"y_coord_down": True})))
        w.finalize({"tile_type": TileType.MVT, "tile_compression": Compression.GZIP, "min_zoom": 14, "max_zoom": 14, "min_lon_e7": 0, "min_lat_e7": 0, "max_lon_e7": 1, "max_lat_e7": 1, "center_zoom": 14, "center_lon_e7": 0, "center_lat_e7": 0}, {})
    import skyline
    xy = np.array([(11800 * 16 + i, 7400 * 16 + j) for i in range(6) for j in range(6)]); g = {"x": xy[:, 0], "y": xy[:, 1], "n": np.full(36, 16), "a": np.full(36, 4000.), "ah": np.full(36, 240000.), "p": np.full(36, 60.)}
    np.savez(tmp_path / "g.npz", **g)
    def bodies(area):
        monkeypatch.setattr(check_cut, "areas", lambda extract: ([area], [True])); monkeypatch.setattr(sys, "argv", ["", str(tmp_path / "b.pmtiles"), str(tmp_path / "g.npz"), str(tmp_path / "t.pmtiles"), "extract"]); towns_far.main()
        out = []
        for (z, x, y), d in all_tiles(MmapSource(open(tmp_path / "t.pmtiles", "rb"))):
            l = mvt.decode(gzip.decompress(d), default_options={"y_coord_down": True})["b"]
            if z == 12: out += [skyline.squares((x + np.mean([p[0] for p in f["geometry"]["coordinates"][0][:4]]) / l["extent"]) * 64 - .5, (y + np.mean([p[1] for p in f["geometry"]["coordinates"][0][:4]]) / l["extent"]) * 64 - .5, 18) for f in l["features"]]
        return out
    everything = bodies(shapely.box(0, 0, 1, 1)); assert len(everything) == 16
    hole = shapely.centroid(everything[5]).buffer(1e-5); left = bodies(hole)
    assert 0 < len(left) < 16 and not any(shapely.contains(b, hole) for b in left)
