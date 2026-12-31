from pipelines.civic.civic import forbidden, kind_of, props_of
from pipelines.common.no_label import NoLabel

RULES = NoLabel()
NAMES = lambda t: (t.get("name", ""), t.get("name:te", ""))


def test_kinds():
    assert kind_of({"railway": "station", "building": "yes"}) == "station"
    assert kind_of({"amenity": "place_of_worship", "religion": "hindu"}) == "worship"
    assert kind_of({"building": "yes", "name": "Lakshmi Rice Mill"}) == "mill"
    assert kind_of({"building": "yes", "name": "SV Kalyana Mandapam"}) == "hall"
    assert kind_of({"building": "yes"}) is None
    assert kind_of({"amenity": "school", "disused": "yes"}) is None


def test_names():
    assert props_of({"religion": "hindu", "name": "Ramalayam"}, "worship", RULES, NAMES) == {"k": "worship", "en": "Ramalayam", "f": "h"}
    assert "en" not in props_of({"name": "Some Clinic"}, "clinic", RULES, NAMES)
    assert "en" not in props_of({"name": "Dr. Someone"}, "hospital", RULES, NAMES)
    assert props_of({"name": "Example Oil Depot"}, "warehouse", RULES, NAMES) is None


def test_numbers():
    p = props_of({"building:levels": "4", "height": "12.5 m", "roof:shape": "gabled"}, "house", RULES, NAMES)
    assert (p["l"], p["h"], p["r"]) == (4, 125, "gabled")


def test_ship_names_in_every_spelling():
    for n in ("INS Lemon", "Ins Lemon", "ins lemon", "INS LEMON stop"):
        assert forbidden({"name": n})
    assert not forbidden({"name": "Lemon Insurance"})
    assert not forbidden({"name": "Inspection Bungalow"})
