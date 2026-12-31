"""One area for each district in the whole atlas: the one inside the outline of today (`out/units/districts.json`), and densities worked out with it."""
import json, sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from check_common import matrix  # noqa: E402

read = lambda f: json.loads((ROOT / "out" / f).read_text("utf-8"))  # noqa: E731
UNITS = {u["id"]: u["area_km2"] for u in read("units/districts.json")["units"]}
TABLE, LESSON = matrix(read("stats/matrix/district.json")), read("play/school/lesson.json")["areas"]
PUZZLE = {f["key"]: f["rows"] for f in read("play/rounds.json")["figures"]}


def test_every_file_names_all_districts():
    assert len(UNITS) == 28 and set(LESSON) == set(PUZZLE["area"]) == set(PUZZLE["density"]) == set(UNITS)


@pytest.mark.parametrize("d", UNITS)
def test_one_area(d):
    """Card and ask (units), class page, worksheet, neighbours on the other worksheets, puzzle."""
    sheet = read(f"play/school/{d[2:]}.json")
    assert LESSON[d]["km2"] == sheet["area"]["km2"] == UNITS[d] and PUZZLE["area"][d] == round(UNITS[d])
    for n in sheet["near"]:
        assert n["id"] not in UNITS or n["area_km2"] == UNITS[n["id"]], n["id"]


@pytest.mark.parametrize("d", UNITS)
def test_densities_belong_to_the_area(d):
    """The figure of the card, of the numbers map and of the puzzle is the same; the printed people divided by the printed (rounded) area give it to less than one."""
    facts = {f["key"]: f["value"] for f in read(f"stats/unit/district/{d[2:]}.json")["facts"]}
    assert facts["density"] == TABLE["density"][d] == PUZZLE["density"][d] == round(facts["population"] / UNITS[d])
    assert abs(facts["population"] / round(UNITS[d]) - facts["density"]) < 1 + facts["density"] * 0.001
    if "road_density" in facts:
        assert facts["road_density"] == TABLE["road_density"][d] == PUZZLE["road_density"][d] == round(facts["roads_length"] / UNITS[d] * 100)


def test_srikakulam():
    facts = {f["key"]: f["value"] for f in read("stats/unit/district/519.json")["facts"]}
    assert (round(UNITS["d:519"]), facts["density"]) == (4442, 534)
