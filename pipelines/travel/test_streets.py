"""python -m pytest -q pipelines/travel/test_streets.py      small invented streets: cutting, attaching, connectivity, turns, writing and reading back"""
import gzip, json
from collections import defaultdict
from types import SimpleNamespace
import numpy as np
from pipelines.travel import graph as g, streets as s

A = (6, 0, 0, 0, ("", "Lotus Street", "లోటస్ వీధి"), 0, ())
def attrs(**k): return tuple({**dict(cls=A[0], one=0, flags=0, lanes=0, name=A[4], speed=0, limits=()), **k}.values())


class Flat:
    def at(self, lon, lat): return np.asarray((lat - 16.5) * 10_000, np.float32)


def world(ways, restrict=(), blocked=()):
    """One main road 1 - 2 - 3 - 4 - 5 to the east (edges 1-3 and 3-5); point n lies at column n % 10, row n // 10, about 100 m apart."""
    where = {n: (80.5 + (n % 10) * 0.001, 16.5 + (n // 10) * 0.001) for n in range(1, 100)}
    main = attrs(cls=4, name=("SH 1", "", "")); nid = {1: 0, 3: 1, 5: 2}
    core = SimpleNamespace(pieces=[([1, 2, 3], main, 900, 900), ([3, 4, 5], main, 901, 901)], nid=nid, where={n: where[n] for n in range(1, 6)}, nh={1: 10.0, 3: 20.0, 5: 30.0},
                           q=np.round(np.array([where[r] for r in nid]) * 1e5).astype(int), smooth=[np.linspace(10, 20, 9), np.linspace(20, 30, 9)], restrict=list(restrict), blocked=set(blocked), dem=Flat())
    tiles, info, _ = s.build(core, [(r, a, i, i) for i, (r, a) in enumerate(ways)], where)
    return [s.decode(b) for b in tiles.values()], info


def test_attached_and_connected():
    (t,), info = world([([3, 13, 23], attrs()), ([2, 12, 13], attrs(cls=7, name=("", "", ""))), ([50, 51], attrs()), ([4, 14], attrs(one=1))])
    nodes, edges, bans, limits, names = t
    assert info["edges"] == 3 and info["on core nodes"] == 1 and info["on core edges"] == 1            # the island 50-51 and the one-way dead end are gone
    kinds = {n[2]: n for n in nodes}
    assert kinds[1][3] == 1 and kinds[2][3] == 0 and abs(kinds[2][4] - 50_000) < 100
    assert names[0] == ["", "", ""] and ["", "Lotus Street", "లోటస్ వీధి"] in names
    assert sorted(e[3] & 7 for e in edges) == [6, 6, 7]
    assert all(e[2] > 90 for e in edges) and any(e[6] for e in edges)


def test_loop_gate_and_foot():
    (t,), info = world([([3, 13, 23, 24, 14, 13], attrs()), ([4, 14], attrs(cls=7, limits=((s.FOOT_ONLY, 1),))), ([24, 34, 44, 54], attrs())], blocked=[44])
    nodes, edges, _, limits, _ = t
    assert all(a != b for a, b, *_ in edges)
    assert [k for _, k, _ in limits] == [s.FOOT_ONLY]
    assert len({n[:2] for n in nodes}) == len(nodes)
    assert info["edges"] == 6 and (8050400, 1650500) not in {n[:2] for n in nodes}                      # 44-54 behind the gate cannot be reached, 34-44 before it can


def test_turns():
    ways = [([3, 13], attrs()), ([13, 14, 4], attrs(name=("", "B", ""))), ([13, 23, 33], attrs())]
    (t,), info = world(ways, [("no_left_turn", 0, 13, 1), ("no_right_turn", 900, 3, 0), ("only_straight_on", 900, 3, 901)])
    nodes, edges, bans, *_ = t
    assert info["bans"] == 2                                                                            # the last one says the same as the one before it
    for f, n, to in bans:
        for k in (f, to):
            if k % 2 == 0: assert n in edges[k // 2][:2]
    assert any(f == 1 and nodes[n][2:4] == (1, 1) for f, n, _ in bans)


def test_bytes():
    nodes = [(8050000, 1650000, 0, 0, 0), (8050100, 1649000, 1, 77, 0), (8050200, 1650300, 2, 5, 99_999), (8050300, 1650300, 1, 3, 0)]
    edges = [(0, 1, 300, 6, 0, 1, -4, [(8050010, 1650020)]), (3, 0, 12, 7 | 8 | 2 << 4, 255, 0, 0, [])]
    b = s.encode(nodes, edges, [(2, 0, 11)], [(1, 3, 1)], [["", "", ""], ["", "A", "అ"]])
    assert s.decode(b + b"later additions") == (nodes, edges, [(2, 0, 11)], [(1, 3, 1)], [["", "", ""], ["", "A", "అ"]])


def test_file(tmp_path):
    from pmtiles.reader import MmapSource, Reader
    b = s.encode([(8050000, 1650000, 0, 0, 0)], [], [], [], [["", "", ""]]); key = s.tile_of(8050000, 1650000, 12); f = tmp_path / "x.pmtiles"
    s.write(f, {key: b}, {}, {s.tile_of(8050000, 1650000, 10): b'{"s":[],"d":[]}'}, {"core": "1-2-x"}, (76, 12, 85, 20))
    with f.open("rb") as h:
        r = Reader(MmapSource(h)); assert gzip.decompress(r.get(12, *key)) == b and r.metadata()["core"] == "1-2-x" and r.header()["min_zoom"] == 10
        assert json.loads(gzip.decompress(r.get(10, key[0] >> 2, key[1] >> 2))) == {"s": [], "d": []}


def test_names():
    n = s.Names()
    for bad in ("Ravi House Road", "way to my home", "Sri Someone garu street", "S/o Someone lane", "9" * 5 + " " + "1" * 5 + " street"): assert not n.ok(bad), bad
    for good in ("Guest House Road", "Light House Road", "Gandhi Road", "4th Cross"): assert n.ok(good), good


def test_streets_of_one_name():
    places = SimpleNamespace(k=np.array([106_000, 111_195]), of=lambda x, y: "Here")
    row = lambda x, m=300: (("", "Lotus Street", ""), x, 16.5, m)
    assert len(s.named_streets([row(80.500), row(80.505), row(80.600)], places)) == 2


def test_landmarks(tmp_path):
    import osmium
    from osmium.osm.mutable import Node, Way
    f = tmp_path / "m.osm.pbf"
    with osmium.SimpleWriter(str(f)) as w:
        for i, x, y, t in ((1, 80.501, 16.5003, {"amenity": "place_of_worship", "religion": "hindu", "name": "Lotus Temple"}), (2, 80.501, 16.5004, {"amenity": "place_of_worship", "religion": "hindu"}),
                           (3, 80.501, 16.51, {"amenity": "school", "name": "Far School"}), (4, 80.502, 16.5001, {"amenity": "hospital", "name": "Dr Somebody Hospital"}),
                           (5, 80.5025, 16.5, {"traffic_calming": "hump"}), (6, 80.5025, 16.6, {"traffic_calming": "hump"}), (7, 80.503, 16.499, {}), (8, 80.503, 16.501, {})):
            w.add_node(Node(id=i, location=(x, y), tags=t, version=1))
        w.add_way(Way(id=1, nodes=[7, 8], tags={"waterway": "canal", "name": "Main Canal"}, version=1))
    where = {10: (80.500, 16.5), 5: (80.5025, 16.5), 11: (80.5028, 16.5), 12: (80.5032, 16.5)}
    core = SimpleNamespace(pieces=[([10, 5, 11], attrs(cls=4), 1, 1), ([11, 12], attrs(cls=4, flags=g.F_BRIDGE), 1, 1)])
    places = SimpleNamespace(k=np.array([106_600, 111_195]), in_town=lambda x, y: True)
    tiles, count = s.landmarks(f, core, [], where, places, s.Names()); (t,) = map(json.loads, tiles.values())
    assert sorted(r[2:] for r in t["l"]) == [["canal", "Main Canal", ""], ["hospital", "", ""], ["temple", "Lotus Temple", ""]]
    assert t["h"] == [[8050250, 1650000]] and count["speed breakers"] == 1
    assert [r[0] for r in t["l"] if r[2] == "canal"] == [8050300]


def test_names_of_landmarks():
    assert s.mark_name("fuel", {"name": "Somebody Fuels", "brand": "HP"}) == ("fuel", "HP", "") and s.mark_name("fuel", {"name": "Somebody Fuels"}) == ("fuel", "", "")
    assert s.mark_name("worship", {"name": "Ramalayam"})[0] == "temple" and s.mark_name("worship", {"name": "Jamia Masjid"})[0] == "mosque" and s.mark_name("worship", {"name": "Hall"})[0] == "worship"
    assert s.mark_name("market", {"name": "Somebody General Store"})[0] == "" and s.mark_name("market", {"name": "Rythu Bazar"}) == ("market", "Rythu Bazar", "")


def test_only_names_of_streets():
    n = s.Names()
    for bad in ("Somebody Rao", "Dr Somebody", "Lotus Residence Road", "Lotus Villa", "Somebody"): assert n.clean(("", bad, "")) == ("", "", ""), bad
    for good in ("4th line", "Eluru Road", "Gandhinagar", "Pedda veedhi", "NH 16", "2nd Cross"): assert n.clean(("SH 1", good, "")) == ("SH 1", good, ""), good
    assert n.clean(("", "Lotus Street", "లోటస్")) == ("", "Lotus Street", "") and n.clean(("", "", "లోటస్ వీధి"))[2]


def test_names_are_checked_whatever_their_capitals():
    from pipelines.common.no_label import NoLabel
    from pipelines.travel.graph import allowed
    rules = NoLabel()
    for n in ("INS Example", "Ins Example", "ins example", "INS EXAMPLE"): assert not allowed(rules, n)      # an invented name
    for n in ("Station Road", "Insurance Colony Main Road", "Bus Depot"): assert allowed(rules, n)
