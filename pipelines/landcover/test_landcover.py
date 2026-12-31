import numpy as np
from pipelines.landcover import landcover as l


def field(value: int, n: int = 256) -> np.ndarray:
    return np.full((n, n), value, np.uint8)


def test_classes_of_the_source():
    assert l.CLASS[10] == l.TREE and l.CLASS[40] == l.CROP and l.CLASS[95] == l.MANGROVE
    assert l.CLASS[50] == 0 and l.CLASS[60] == 0  # built-up and bare land say nothing


def test_cells_give_share_and_class():
    a = field(l.CROP); a[:, :128] = l.TREE
    g = l.cells(a)
    assert g.shape == (32, 32) and (g[:, :16] >> 3 == 4).all() and (g[:, 16:] == l.CROP).all()
    b = field(l.CROP); b[0:4, 0:8] = l.TREE  # half of the first cell of 8 x 8 points
    assert l.cells(b)[0, 0] == 3 * 8 + l.CROP


def test_noise_follows_the_neighbour():
    a = field(l.CROP); a[0:8, 8:12] = l.GRASS; a[0, 12] = l.GRASS  # second cell: 33 of 64 points are grass
    assert l.cells(a)[0, 1] & 7 == l.CROP


def test_bytes_come_back():
    g = (np.arange(l.SIDE ** 2) % 40).astype(np.uint8).reshape(l.SIDE, l.SIDE)
    assert l.encode(g) == l.encode(g) and (l.decode(l.encode(g)) == g).all()
    r = np.random.default_rng(3).integers(0, 40, (l.SIDE, l.SIDE)).astype(np.uint8)
    assert (l.decode(l.encode(r)) == r).all()
    calm = np.full((l.SIDE, l.SIDE), 12, np.uint8)
    assert len(l.encode(calm)) < 700 and (l.decode(l.encode(calm)) == calm).all()


def test_tile_box():
    w, s, e, n = l.tile_box(0, 0, 2 ** l.ZOOM)
    assert max(abs(w + l.WORLD), abs(n - l.WORLD), abs(e - l.WORLD), abs(s + l.WORLD)) < 1e-3
