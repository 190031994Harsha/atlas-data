"""python -m pytest -q pipelines/projects/test_courses.py      the published lines against the index, the state and themselves. Needs no map file."""
import json, math, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
read = lambda p: json.loads((ROOT / p).read_text("utf-8"))  # noqa: E731
ROWS = {r["id"]: r for r in read("out/projects/index.json")}
NEAR, FAR = read("out/projects/lines.geojson")["features"], read("out/projects/lines-far.geojson")["features"]
MARKS = read("pipelines/projects/data/line_marks.json")
LIST = [l.split("\t") for l in (ROOT / "pipelines/projects/data/line_list.tsv").read_text("utf-8").splitlines()[1:]]
KINDS = {"road", "rail", "canal", "metro"}


def parts(f):
    g = f["geometry"]
    return g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]


def km(line):
    return sum(math.hypot((a[0] - b[0]) * math.cos(math.radians(a[1])), a[1] - b[1]) * 111.195 for a, b in zip(line, line[1:]))


def test_every_project_has_a_result_and_a_reason():
    want = {k for k, r in ROWS.items() if r["kind"] in KINDS}
    assert {"p:" + r[0] for r in LIST} == want and len(LIST) == len(want)
    for r in LIST:
        assert r[2] in {"course", "straight", "point", "out"}, r
        assert r[2] == "course" or r[5], f"{r[0]}: no reason"


def test_near_and_far_hold_the_same_projects():
    ids = [f["properties"]["id"] for f in NEAR]
    assert len(set(ids)) == len(ids) and {f["properties"]["id"] for f in FAR} <= set(ids)
    assert set(ids) == {"p:" + r[0] for r in LIST if r[2] in ("course", "straight")}
    assert all(ROWS[i]["kind"] in KINDS for i in ids)


def test_corners_lie_in_the_map_and_make_the_length():
    for f in NEAR:
        for line in parts(f):
            assert len(line) > 1 and all(75.5 < x < 86.5 and 12 < y < 20.2 for x, y in line), f["properties"]
        got = sum(map(km, parts(f)))
        assert abs(got - f["properties"]["km"]) < 0.3 + 0.02 * got, (f["properties"], got)


def test_length_agrees_with_the_paper_or_says_why():
    for r in LIST:
        if r[2] == "course" and r[4]:
            assert abs(float(r[3]) / float(r[4]) - 1) <= 0.15 or r[5], r


def test_courses_have_a_mark_on_the_line_and_dashes_have_none():
    for f in NEAR:
        m = MARKS.get(f["properties"]["id"])
        if f["properties"].get("dash"):
            assert m is None
            continue
        x, y = m["at"]; k = math.cos(math.radians(y))
        near = min(_away((x, y), a, b, k) for l in parts(f) for a, b in zip(l, l[1:]))
        assert near < 0.01, (f["properties"], near)


def _away(p, a, b, k):
    ax, ay, bx, by = ((a[0] - p[0]) * k, a[1] - p[1], (b[0] - p[0]) * k, b[1] - p[1]); dx, dy = bx - ax, by - ay; n = dx * dx + dy * dy
    t = 0 if not n else max(0, min(1, -(ax * dx + ay * dy) / n))
    return math.hypot(ax + t * dx, ay + t * dy) * 111.195


def test_no_doubled_line_back_and_forth():
    """A way that runs somewhere and returns on itself is a wrong stop."""
    for f in NEAR:
        for line in parts(f):
            seen = set(); back = 0.0
            for a, b in zip(line, line[1:]):
                if (tuple(b), tuple(a)) in seen: back += km([a, b])
                seen.add((tuple(a), tuple(b)))
            assert back < 0.5, (f["properties"]["id"], round(back, 1))


def test_size():
    import gzip
    assert len(gzip.compress((ROOT / "out/projects/lines.geojson").read_bytes())) < 500_000
    assert len(gzip.compress((ROOT / "out/projects/lines-far.geojson").read_bytes())) < 60_000


def test_no_address_or_number_of_a_person_in_the_words():
    for r in LIST:
        assert not re.search(r"\b\d{10}\b|@", " ".join(r)), r[0]
