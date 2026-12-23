"""PYTHONPATH=.:pipelines/travel python -m pytest -q pipelines/reach"""
import numpy as np
from pipelines.reach.graph import KINDS
from pipelines.reach.minutes import Roads


def roads(tmp_path, one):
    """A square of about 5.3 km: 0 - 1 - 2 - 3 - 0; the piece 1 to 2 can be one-way."""
    xy = np.array([[80.0, 16.0], [80.05, 16.0], [80.05, 16.05], [80.0, 16.05]]); a, b = np.array([0, 1, 2, 3]), np.array([1, 2, 3, 0]); n = 4; t = np.linspace(0, 1, 28)
    np.savez(tmp_path / "g.npz", xy=xy, good=np.ones(4, bool), a=a, b=b, len=np.full(n, 5400.0), kind=np.full(n, KINDS.index("tertiary")), one=np.array([False, one, False, False]), lanes=np.zeros(n, int),
             link=np.zeros(n, bool), unpaved=np.zeros(n, bool), up=np.zeros(n), down=np.zeros(n), urban=np.zeros(n), ford=np.array([False, False, True, False]), highway=np.zeros(4, bool), way=np.full(n, 5400.0),
             probe=np.concatenate([xy[i] + (xy[j] - xy[i]) * t[:, None] for i, j in zip(a, b)]), probe_piece=np.repeat(np.arange(n), len(t)), probe_part=np.tile(t, n), stamp="")
    return Roads(tmp_path / "g.npz")


def ask(r, start, goals): return [x.tolist() for x in r.ask(r.snap(start), r.spread(np.array(goals)), None)]


def test_nearest_and_length(tmp_path):
    sec, length, goal, ford = ask(roads(tmp_path, False), [[80.0, 16.0]], [[80.05, 16.05], [80.05, 16.0]])
    assert goal == [1] and abs(length[0] - 5400) < 60 and abs(sec[0] - 5.4 / 33 * 3600) < 10 and ford == [False]


def test_one_way_costs_the_way_round(tmp_path):
    r = roads(tmp_path, True); there, back = ask(r, [[80.05, 16.0]], [[80.05, 16.05]]), ask(r, [[80.05, 16.05]], [[80.05, 16.0]])
    assert abs(there[1][0] - 5400) < 60 and abs(back[1][0] - 3 * 5400) < 120 and back[3] == [True]


def test_both_on_the_same_piece(tmp_path):
    sec, length, *_ = ask(roads(tmp_path, False), [[80.02, 16.0]], [[80.03, 16.0]])
    assert abs(length[0] - 1080) < 260


def test_no_road_no_figure(tmp_path):
    assert np.isnan(ask(roads(tmp_path, False), [[80.0, 15.9]], [[80.05, 16.0]])[0][0])
