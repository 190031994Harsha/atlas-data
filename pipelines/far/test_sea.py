import numpy as np
from pipelines.far.sea import colour, fade, mouths, open_sea, relief, tile_of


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


def test_wide_mouths_of_the_delta_fade():
    m = np.zeros((300, 300), bool); m[150:] = True
    m[20:150, 140:150] = True  # a channel of 10 km
    lon, lat = np.linspace(87.5, 90, 300)[None, :], np.linspace(22.4, 21.3, 300)[:, None]
    p = mouths(m, 1000, lon, lat)
    assert p[60, 145] == 0 and p[250, 145] == 1 and p[151, 40] > 0.95 and (np.diff(p[120:200, 145]) > -1e-6).all() and np.abs(np.diff(p[:, 145])).max() < 0.25
    assert (mouths(m, 1000, lon - 7, lat - 5) == 1).all()  # our own coast is not touched


def test_tile():
    assert tile_of(80.3, 13.1, 8) == (185, 118)
