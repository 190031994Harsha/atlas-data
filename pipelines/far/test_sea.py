import numpy as np
from pipelines.far.sea import colour, fade, open_sea, relief, tile_of


def test_deeper_is_darker():
    c = colour(np.array([0, 10, 40, 150, 1000, 2500, 4000])).sum(-1)
    assert (np.diff(c) < 0).all()


def test_flat_floor_has_no_shade():
    assert np.allclose(relief(np.full((9, 9), 500.0), 1000), 1)


def test_edges_fade():
    assert fade(np.array(91.0), np.array(16.0)) == 0 and fade(np.array(84.0), np.array(16.0)) == 1 and fade(np.array(84.0), np.array(9.5)) == 0


def test_only_open_sea():
    m = np.zeros((200, 200), bool); m[:, 100:] = True
    m[95:98, 40:100] = True  # a river
    m[20:60, 10:50] = True  # a lagoon
    s = open_sea(m, 5)
    assert s[96, 150] and s[3, 105] and not s[96, 60] and not s[40, 30]


def test_tile():
    assert tile_of(80.3, 13.1, 8) == (185, 118)
