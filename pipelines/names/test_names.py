"""python -m pytest pipelines/names"""
import json, re
from pipelines.base import telugu_names as t
from pipelines.common.no_label import NoLabel
from pipelines.names import join as j
from pipelines.names.apply import names

FILE = json.loads(j.DATA.read_text(encoding="utf-8"))


def test_clean():
    assert j.clean("గోదావరి (నది)") == "గోదావరి"
    assert j.clean("Godavari") is None and j.clean("గోదావరి River") is None and j.clean("ాబక") is None


def test_numbers_are_kept():
    assert j.numbered("Lebur Bit - II", "లేబూరు బిట్ - ii") == "లేబూరు బిట్ - II"
    assert j.numbered("Survepalle-Iii / Iskapalem", "సర్వేపల్లె-III @ ఇసకపాలెం") == "సర్వేపల్లె - III"
    assert j.numbered("75-Tyallur", "75 తాళ్ళూరు") == "75 తాళ్ళూరు"


def test_agree():
    r = {"en": "Kolleru Lake", "en_alias": "", "enwiki": ""}
    assert j.agree("Kolleru", r) and not j.agree("Pulicat Lake", r)


def test_kind():
    assert j.kind({"railway": "station"}) == "station" and j.kind({"natural": "water"}) == "water" and j.kind({"place": "village"}) == "place"


def test_file():
    """Every row: plain Telugu, allowed, with a source and one of the written ways; the villages exist and carry the name."""
    rules, L = NoLabel(), t.load()
    ways = {"census", "census read", "mandal", "list", "tag", "station", "name", "twin", "village", "place"}
    for i, (te, src, way) in FILE["names"].items():
        assert re.match(r"[voc]:", i) and way in ways and re.match(r"wikidata|tewiki:|osm:|src:osm|[vt]:", src), i
        assert re.search(r"[\u0c05-\u0c39]", te) and rules.name_ok(te, place="village"), i
        if i[0] == "v": assert L[i][1]["name"]["te"] == te
    assert FILE["drop"] == j.DROP and not set(FILE["drop"]) & set(FILE["names"])
    for i in FILE["drop"]:
        if i[0] == "v": assert "te" not in L[i][1]["name"]


def test_name_of_another_place_is_taken_off(tmp_path):
    """The hill Kambalakonda bore the Telugu name of Thotlakonda: gone from the search files and from the map extract."""
    gone = {i for i in FILE["drop"] if i[0] == "o"}
    assert "o:n1068785214" in gone
    for f in (t.ROOT / "out/search").rglob("*.json"):
        for r in json.loads(f.read_text(encoding="utf-8")).get("rows", []): assert r[0] not in gone or not r[2], (f.name, r)
    import osmium
    from pipelines.names.apply import extract
    with osmium.SimpleWriter(str(tmp_path / "in.osm.pbf")) as w:
        for i in (1068785214, 5): w.add_node(osmium.osm.mutable.Node(id=i, location=(83.34, 17.78), tags={"natural": "peak", "name": "Hill", "name:te": "కొండ"}))
    extract(str(tmp_path / "in.osm.pbf"), str(tmp_path / "out.osm.pbf"))
    assert {o.id: dict(o.tags).get("name:te") for o in osmium.FileProcessor(str(tmp_path / "out.osm.pbf"))} == {1068785214: None, 5: "కొండ"}


def test_no_two_villages_of_a_mandal_share_a_new_name():
    L, seen = {i: u for i, (_, u) in t.load().items()}, {}
    for i, u in L.items():
        if "te" in u["name"]: seen.setdefault((u["parent"], u["name"]["te"]), []).append(i)
    for ids in seen.values():
        if len({t.plain(L[i]["name"]["en"]) for i in ids}) > 1: assert not [i for i in ids if i in FILE["names"] and i not in j.FIX]


def test_published():
    te, _ = names()
    towns = {p["id"] for f in (t.ROOT / "out/cities").glob("[0-9x]*.json") for p in json.loads(f.read_text(encoding="utf-8"))["places"]}      # there the name written for the town wins
    te = {k: v for k, v in te.items() if k not in towns}
    for f in (t.ROOT / "out/search/id").glob("*.json"):
        for r in json.loads(f.read_text(encoding="utf-8"))["rows"]:
            if r[0] in te: assert r[2] == te[r[0]]
    for r in json.loads((t.ROOT / "out/travel/places.json").read_text(encoding="utf-8"))["items"]:
        if r[5] in te: assert r[3] == te[r[5]]


def test_list_of_the_directory(tmp_path):
    from pipelines.names import lgd
    head = "S No.,State Code,Village Code,Village Name (In English),Village Name (In Local language)"
    (tmp_path / "a.csv").write_text("Villages of a state\n" + head + "\n1,28,581410,Akkivaram,అక్కివరం\n2,28,581411,Ramapuram,Ramapuram\n3,28,581412,Kothapeta,గుంటూరు\n", encoding="utf-8-sig")
    cells = lambda r, t: "<tr>" + "".join(f"<{t}>{c}</{t}>" for c in r.split(",")) + "</tr>"
    (tmp_path / "a.xls").write_text("<table>" + cells(head, "th") + cells("1,28,581410,Akkivaram,అక్కివరం", "td") + "</table>", encoding="utf-8")
    assert lgd.read(tmp_path / "a.xls") == {"v:581410": "అక్కివరం"}
    found = lgd.read(tmp_path / "a.csv")
    units = [{"id": f"v:{c}", "name": {"en": n}} for c, n in ((581410, "Akkivaram"), (581411, "Ramapuram"), (581412, "Kothapeta"))]
    new, count, _ = lgd.join(found, units)
    assert new == {"v:581410": "అక్కివరం"} and sum(count.values()) == 2
    units[0]["name"]["te"] = "అక్కివారం"          # a sourced name is never changed, only shown
    assert lgd.join(found, units)[0] == {} and lgd.join(found, units)[2][0][0] == "v:581410"
