"""python -m pytest pipelines/base/test_telugu_names.py"""
import json
import pytest
from pipelines.base import telugu_names as t
from pipelines.common.no_label import NoLabel

MANDAL = {"m:1": "Alpha", "m:2": "Beta"}


def unit(i, en, m="m:1", te=None): return {"id": f"v:{i}", "name": {"en": en, **({"te": te} if te else {})}, "parent": m}


@pytest.mark.parametrize("label,want", [("వడ్లమూరు (పెదపూడి మండలం)", "వడ్లమూరు"), ("తంబళ్లపల్లి, పామిడి మండలం", "తంబళ్లపల్లి"), ("బలియాగుడ @ చీడివలస", "బలియాగుడ / చీడివలస"),
                                        ("బొంగిజ-1", None), ("కాకుపల్లె-I", None), ("Rebba", None), ("పెదపూడి మండలం", None), ("ాబక", None)])
def test_tidy(label, want): assert t.tidy_te(label) == want


@pytest.mark.parametrize("en,te,ok", [("Gollapalle", "గొల్లపల్లె", True), ("Mutcherla", "ముచ్చెర్ల", True), ("K.G.Madugula", "కే.జీ.మడుగుల", True), ("Southpalagiri", "దక్షిణ పాలగిరి", True),
                                      ("Sivada (Near) Gujjuvai", "సివాడ", True), ("Kodur (East)", "కోడూరు", False), ("T Sakibanda", "సాకిబండ", False), ("Pedakota", "లక్ష్మీనర్సుపేట", False),
                                      ("Pitchikalapadu", "పిచ్చికలపేట", False), ("Rongalinaidupalle", "రొంగలినాయుడుపాలెం", False), ("Kakupalle-I", "కాకుపల్లె", False), ("Rayalam", "రాయలం గ్రామీణ", False),
                                      ("Galagonda", "గొలగొండ", False), ("Kothuru", "కొటూరు", False), ("Krishnapuram", "కృష్ణాపురం", True), ("Tirumalampalem", "తిరుమలం పాలెం", True)])
def test_sounds(en, te, ok): assert (t.sounds_like(en, te) >= t.LIMIT) is ok


def test_code_and_name():
    units = [unit(1, "Rebba"), unit(2, "Mara"), unit(3, "Mara", "m:2"), unit(4, "Lingapuram"), unit(5, "Lingapuram"), unit(6, "Rebba", "m:2", "రెబ్బ")]
    rows = [["P5578", "1", "Q1", "రెబ్బ", "Rebba", "Alpha"], ["P5578", "77", "Q2", "మార", "MARA", "Alpha"], ["P5578", "78", "Q3", "లింగాపురం", "Lingapuram", "Alpha"], ["P5578", "6", "Q4", "మార", "x", "Beta"]]
    good, bad = t.choose(units, MANDAL, rows)
    assert good == {"v:1": ["రెబ్బ", "wikidata:Q1 P5578"], "v:2": ["మార", "wikidata:Q2 name"]}      # not the Mara of the other mandal, not one of two Lingapuram
    assert bad["not in the source"] == ["v:3"] and bad["not unique"] == ["v:4", "v:5"]


def test_data_file():
    rules, L = NoLabel(), t.load()
    for i, (te, src) in json.loads(t.DATA.read_text(encoding="utf-8"))["names"].items():
        assert t.tidy_te(te) == te and rules.name_ok(te, place="village") and src.startswith("wikidata:Q") and i in L
        assert L[i][1]["name"]["te"] == te


def test_search_files():
    """Every village stands with its Telugu name in the files of its sound keys and of its id, and in no other."""
    L, search = {i: u["name"].get("te", "") for i, (_, u) in t.load().items()}, t.ROOT / "out/search"
    seen, by_id = {}, set()
    for f in search.glob("??.json"):
        for r in json.loads(f.read_text(encoding="utf-8"))["rows"]:
            if r[0] in L: assert r[2] == L[r[0]]; seen.setdefault(r[0], (r, set()))[1].add(f.stem)
    for r, files in seen.values(): assert files == t.shard_keys(r)
    for f in (search / "id").glob("*.json"):
        for r in json.loads(f.read_text(encoding="utf-8"))["rows"]:
            if r[0] in L: assert r[2] == L[r[0]] and r[0][-2:] == f.stem; by_id.add(r[0])
    assert by_id == set(L)
