import numpy as np
from pipelines.space import rows


def shot(day, clear=1.0, haze=0.0, cloud=0): return {"day": day, "clear": clear, "haze": haze, "cloud": cloud}


def test_cut_out_is_north_up_and_as_wide_as_said():
    w, s, e, n = rows.ground([80.5, 16.5]).bounds
    assert abs((e - w) * 111320 * np.cos(np.radians(16.5)) - 5120) < 15 and abs((n - s) * 110600 - 3840) < 25


def test_days_lie_close_together():
    got = rows.choose({2017: [shot("2017-01-05"), shot("2017-02-12")], 2019: [shot("2019-02-10")], 2026: [shot("2026-03-28"), shot("2026-02-08")], 2021: []})
    assert [got[y]["day"] for y in sorted(got)] == ["2017-02-12", "2019-02-10", "2026-02-08"]


def test_haze_loses_against_a_near_day():
    got = rows.choose({2017: [shot("2017-02-10")], 2023: [shot("2023-02-10", haze=900), shot("2023-02-20", haze=50)]})
    assert got[2023]["day"] == "2023-02-20"


def test_shift_by_whole_pixels():
    a = np.random.default_rng(1).integers(0, 3000, (3, 96, 128)); b = np.roll(a, (1, -2), (1, 2))
    moved, by = rows.move(b, a)
    assert by == (-1, 2) and (moved == a).all()


def test_places_are_unique():
    ids = [p["id"] for p in rows.places()]
    assert len(ids) == len(set(ids)) and all(p["name"].get("en") for p in rows.places())


def test_offset_that_was_already_taken_off(monkeypatch):
    shade = {"SCL": 4, "B02": 520}
    monkeypatch.setattr(rows, "window", lambda path, name, b, w, h: np.full((h, w), shade[name], np.uint16))
    done = {"path": "", "shift": 1000}
    assert rows.clear(done, None) == (1.0, 520.0) and done["shift"] == 0
    shade["B02"] = 1520; open_ = {"path": "", "shift": 1000}
    assert rows.clear(open_, None) == (1.0, 520.0) and open_["shift"] == 1000


def test_even_takes_a_veil_off_and_leaves_the_order():
    rng = np.random.default_rng(3); base = rng.integers(400, 2400, (1, 60, 80)) + np.array([500, 200, 0])[:, None, None]
    raw = {2017: base + 300, 2019: base.copy(), 2021: base.copy(), 2026: base.copy()}
    rows.even(raw)
    assert abs(np.median(raw[2017]) - np.median(raw[2019])) < 15 and (np.argsort(raw[2017][0].ravel()[:50]) == np.argsort(base[0].ravel()[:50])).mean() > 0.9
