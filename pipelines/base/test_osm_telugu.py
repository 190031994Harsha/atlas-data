import re
import osmium, pytest
from pipelines.base import osm_telugu as o
from pipelines.common.no_label import NoLabel

BZA, TENALI, GUNTUR, CHENNAI = (80.648, 16.506), (80.640, 16.238), (80.45, 16.30), (80.27, 13.08)


@pytest.fixture(scope="module")
def t(): return o.Telugu(table=o.HERE / "no such file.json")


@pytest.mark.parametrize("name,kind,at,want", [
    ("Main Road", "road", BZA, "మెయిన్ రోడ్డు"), ("Rly. Station Rd", "road", BZA, "రైల్వే స్టేషన్ రోడ్డు"), ("Bus Stand", "bus", BZA, "బస్టాండ్"),
    ("Z.P.H.S", "school", BZA, "జడ్పీ ఉన్నత పాఠశాల"), ("GOVT. HOSPITAL", "health", BZA, "ప్రభుత్వ ఆసుపత్రి"), ("Medical Store", "shop", BZA, "మందుల షాపు"),
    ("Tenali Bus Station", "bus", TENALI, "తెనాలి బస్ స్టేషన్"), ("Post Office, Tenali", "post", TENALI, "తెనాలి పోస్టాఫీసు"),
    ("Guntur - Chirala Road", "road", GUNTUR, "గుంటూరు–చీరాల రోడ్డు"), ("Narasaraopet Guntur Road", "road", GUNTUR, "నరసరావుపేట–గుంటూరు రోడ్డు"),
    ("Madanapalle Road", "rail", (78.45, 13.6), "మదనపల్లె రోడ్"), ("5 th Lane", "road", GUNTUR, "5వ లైన్"), ("NH-16", "road", BZA, "జాతీయ రహదారి 16"),
    ("Vijayawada - Mangalagiri Road - Old NH16 Road", "road", BZA, "విజయవాడ–మంగళగిరి రోడ్డు (పాత ఎన్‌హెచ్ 16)"),
    ("Main Road", "road", CHENNAI, "మెయిన్ రోడ్డు"), ("Bus Stand", "bus", None, "బస్టాండ్")])
def test_names(t, name, kind, at, want): assert t.te_for(name, kind, *(at or (None, None))) == (want, "rule")


@pytest.mark.parametrize("name,kind,at", [
    ("Srinivasa Nursing Home", "health", BZA), ("Gandhi Road", "road", BZA), ("Krishna Road", "road", BZA), ("Apollo Pharmacy", "shop", BZA), ("Sri Lakshmi Medicals", "shop", BZA),
    ("Ambedkar Statue", "sight", BZA), ("State Bank of India", "bank", BZA), ("Guntur - Unknownville Road", "road", GUNTUR),
    ("Tenali Bus Station", "bus", (77.6, 14.7)),                # the name fits, the place does not
    ("Chennai - Tirupati Highway", "road", CHENNAI),           # outside the state nothing is composed
    ("House", "other", BZA), ("", "shop", BZA)])
def test_nothing_for(t, name, kind, at): assert t.te_for(name, kind, *at) is None


def test_settlement_needs_name_and_place(t):
    assert t.te_for("Tenali", "rail", *TENALI) == ("తెనాలి", "units")
    assert t.te_for("Tenali", "place", *BZA) is None
    assert t.te_for("Tenali", "shop", *TENALI) is None          # a shop called like a town may be named after a person


def test_lists_that_name_another_village_do_not_spread(t):
    assert o.trusted("Turimerla", "తురిమెర్ల") and not o.trusted("Turimerla", "ఒరుపల్లె") and not o.trusted("Naupada", "పాత నౌపాడ") and not o.trusted("Mamidipalli", "మఖాసమామిడిపల్లి")
    assert o.trusted("Vommali", "ఒమ్మలి") and o.trusted("Atchampeta", "అచ్చంపేట")
    assert all(k.te != "ఒరుపల్లె" for k in t.known[o.key("Turimerla")])


def test_glossary_is_clean(t):
    rules = NoLabel()
    for phrase, rows in t.words.rows.items():
        for te, use, kinds in rows:
            assert rules.name_ok(phrase) and rules.name_ok(te)
            assert not re.search(r"\s{2}|^\s|\s$", te) and kinds <= {"road", "stop", "rail", "place", "poi", "health", "water"}


def test_table(t, tmp_path):
    f = tmp_path / "names_te.json"
    f.write_text('{"State Bank of India|poi": "భారతీయ స్టేట్ బ్యాంక్", "n7": ["తెనాలి", "wikidata:Q1"]}', encoding="utf-8")
    x = o.Telugu(table=f)
    assert x.te_for("State Bank of India", "bank", *BZA) == ("భారతీయ స్టేట్ బ్యాంక్", "rule")
    assert x.te_for("Whatever", "place", *BZA, osm_id="n7") == ("తెనాలి", "table:wikidata:Q1")


def test_file(tmp_path):
    a, b = str(tmp_path / "a.osm.pbf"), str(tmp_path / "b.osm.pbf")
    with osmium.SimpleWriter(a) as w:
        N, W = osmium.osm.mutable.Node, osmium.osm.mutable.Way
        w.add_node(N(id=1, location=BZA)); w.add_node(N(id=2, location=(80.65, 16.51), tags={"shop": "convenience", "name": "Ration Shop"}))
        w.add_node(N(id=3, location=BZA, tags={"amenity": "bank", "name": "Some Bank"})); w.add_node(N(id=4, location=TENALI, tags={"railway": "station", "name": "Tenali", "ele": "11"}))
        w.add_node(N(id=5, location=TENALI, tags={"amenity": "bus_station", "name": "Bus Stand", "name:te": "తెనాలి బస్టాండ్"}))
        w.add_way(W(id=1, nodes=[1, 2], tags={"highway": "primary", "name": "Eluru Road", "oneway": "yes"}))
    o.run(a, b)
    got = {(x.type_str(), x.id): ({t.k: t.v for t in x.tags}, [n.ref for n in x.nodes] if x.is_way() else (round(x.lon, 5), round(x.lat, 5))) for x in osmium.FileProcessor(b)}
    assert len(got) == 6 and got["n", 1] == ({}, BZA)
    assert got["n", 2][0] == {"shop": "convenience", "name": "Ration Shop", "name:te": "రేషన్ షాపు", "name:te:by": "rule"}
    assert "name:te" not in got["n", 3][0] and got["n", 4][0] == {"railway": "station", "name": "Tenali", "ele": "11", "name:te": "తెనాలి"}
    assert got["n", 5][0]["name:te"] == "తెనాలి బస్టాండ్" and "name:te:by" not in got["n", 5][0]
    assert got["w", 1] == ({"highway": "primary", "name": "Eluru Road", "oneway": "yes", "name:te": "ఏలూరు రోడ్డు", "name:te:by": "rule"}, [1, 2])
    c = str(tmp_path / "c.osm.pbf"); again = o.run(b, c)
    assert {k[1] for k in again if k[0] == "how"} <= {"rule"}     # a second run makes only its own names again
