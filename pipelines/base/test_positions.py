"""python -m pytest pipelines/base/test_positions.py"""
import json
from pathlib import Path
from pipelines.base.positions import DATA, FAMILY, ORDER, families, keys, match, one_letter, vote

A, B, C = (80.0, 16.0), (80.005, 16.0), (80.1, 16.0)      # B is half a kilometre from A, C ten


def test_two_families_are_needed():
    assert vote({"apsac": A, "bhuvan": B}) is None               # both are village maps
    assert vote({"soi": A}) is None
    assert vote({"apsac": A, "soi": B}) == (B, ["soi", "apsac"])      # the settlement gives the point
    assert vote({"osm": A, "soi": B}, without="osm") is None


def test_a_far_source_needs_more_near_ones():
    assert vote({"soi": A, "pmgsy": B, "jjm": C}) is None
    assert vote({"soi": A, "pmgsy": B, "apsac": A, "jjm": C})[1] == ["soi", "pmgsy", "apsac"]


def test_names():
    assert keys("Kothapalli (R)") == keys("Kottapalli")
    assert one_letter("narasapuram", "narsapuram") and one_letter("ramanapalem", "ramonapalem")
    assert not one_letter("ramapuram", "bamapuram") and not one_letter("pedapadu", "pedapudi") and not one_letter("kotapadu", "kotapadu"[:-2])


def test_only_the_only_one():
    v = lambda *n: [(str(i), keys(x)) for i, x in enumerate(n)]
    assert match(v("Rampuram"), [(keys("Rampuram"), A), (keys("Rampuram"), C)]) == {}
    assert match(v("Rampuram", "Rampuram"), [(keys("Rampuram"), A)]) == {}
    assert match(v("Narasapuram", "Narsapuram"), [(keys("Narsapuram"), A)]) == {"1": A}      # not the name of another village
    assert match(v("Narasapuram"), [(keys("Narsapuram"), A)]) == {"0": A}


def test_table():
    d = json.loads(DATA.read_text(encoding="utf-8"))
    for c, (x, y, who) in d["at"].items():
        assert c.isdigit() and 76 < x < 85 and 12 < y < 20 and families(who) >= 2 and set(who) <= set(ORDER)
    units = {u["id"][2:]: u for f in (Path(__file__).parents[2] / "out/units/villages").glob("*.json") for u in json.loads(f.read_text(encoding="utf-8"))["units"]}
    for c, (x, y, who) in d["at"].items():
        assert units[c]["centre"] == [x, y] and "approximate" not in units[c] and units[c]["centre_source"] == [d["sources"][s] for s in who]
    assert not any("area_km2" in units[c] for c in d["wrong_outline"])
