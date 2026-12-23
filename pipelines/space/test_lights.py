import numpy as np
from pipelines.space import lights as L


def test_one_instrument_only():
    base = "composites/{s}_202401_ops/DNB_{s}_20240101-20240131_global_ecm-{k}_v10_ops.{e}.tif"
    keys = [base.format(s=s, k=k, e=e) for s in ("j01", "npp") for k in ("slcorr", "slexcl") for e in ("avg_rade9", "n_cf")] + ["F182013/F18201301.tif"]
    got = L.pick(keys, "202401")
    assert got == {"rad": base.format(s="npp", k="slexcl", e="avg_rade9"), "cf": base.format(s="npp", k="slexcl", e="n_cf")}
    assert L.pick(keys, "201403") == {"rad": None, "cf": None}


def test_same_months_each_year():
    assert L.wanted([2013]) == ["201212", "201301", "201302", "201304"]
    assert not [m for m in L.wanted() if m.endswith("03")]


def scene():
    a = np.full((240, 240), 0.3)
    a[100:110, 100:110] = 10.3
    dark = L.dark_cells(a, np.ones_like(a, bool))
    return a, np.full(a.shape, 9), dark


def test_glow_goes_and_one_fire_does_not_count():
    a, c, dark = scene()
    fire = a + 0.4
    fire[10, 10] = 500
    v = L.year_picture([(a, c), (fire, c), (a, c), (a, c)], dark)
    assert v[10, 10] == 0 and v[200, 200] == 0
    assert abs(v[105, 105] - 10) < 1e-6


def test_no_data_is_none_never_zero():
    a, c, dark = scene()
    few = c.copy()
    few[:120] = 1
    v = L.year_picture([(a, few), (a, few), (a, c), (a, c)], dark)
    ix = np.ones(a.shape, "int32")
    assert np.isnan(v[0, 0]) and L.mean_by(v, ix, 2) == [None, None]
    assert L.mean_by(L.year_picture([(a, c)] * 4, dark), ix, 1) == [round(1000 / 240 ** 2, 3)]
