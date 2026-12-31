"""Drought and rain of the monsoon season 2026 by district, for the map, the ranking and the cards -> out/stats/extra/season.json

python pipelines/stats/season.py
Numbers come by program from pipelines/projects/data/opened_2026-12-31.json (tables DROUGHT and RAIN in pipelines/projects/problems.py), never typed here.
The seven districts that no order names have 0 drought mandals: the 21 others add up to the 412 of the whole state.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipelines/projects"))
import problems as p

E = p.LATER
rain, dry = E["ap-rain-june-october-2026-by-district"], E["drought-kharif-2026"]
RAIN_SRC = p.page("ap-rain-june-october-2026-by-district", rain["facts"][0]["source_url"])
DRY_SRC = p.page("drought-kharif-2026", dry["facts"][11]["source_url"])  # table of the first order; the 24 mandals of the second come from the other page of x:drought-2026
state = [float(v) for v in re.search(r"got ([\d.]+) mm of rain; ([\d.]+) mm is normal, so ([\d.]+) percent", rain["today_en"]).groups()]
assert abs((state[0] / state[1] - 1) * 100 + state[2]) < 0.1


def m(key, en, te, unit, better, fmt, as_of, source, kind, period, note, **k):
    return {"key": key, "label": {"en": en, "te": te}, "unit": unit, "group": "land", "levels": ["state", "district"], "better": better, "format": fmt, "as_of": as_of, "source": source, "kind": kind,
            "period": dict(zip(("en", "te"), period)), "note": dict(zip(("en", "te"), note)), **k}


SEASON = ("1 June to 31 October 2026", "2026 జూన్ 1 నుంచి అక్టోబర్ 31 వరకు")
KHARIF = ("Monsoon season 2026, both orders", "2026 ఖరీఫ్, రెండు ఉత్తర్వులు కలిపి")
METRICS = [
    m("rain_2026_change", "Rain of June to October 2026 above (+) or below (−) normal", "2026 జూన్-అక్టోబర్ వర్షం: సాధారణం కంటే ఎక్కువ (+), తక్కువ (−)", "%", "none", "0.0", "2026-10-31", RAIN_SRC, "official", SEASON,
      ("Printed in the monthly season and crop report of the state for October 2026.", "రాష్ట్ర ప్రభుత్వ 2026 అక్టోబర్ నెల సీజన్, పంటల నివేదికలో ఇచ్చినది.")),
    m("rain_2026", "Rain from June to October 2026", "2026 జూన్ నుంచి అక్టోబర్ వరకు వర్షం", "mm", "none", "0", "2026-10-31", RAIN_SRC, "official", SEASON,
      ("Printed in the monthly season and crop report of the state for October 2026.", "రాష్ట్ర ప్రభుత్వ 2026 అక్టోబర్ నెల సీజన్, పంటల నివేదికలో ఇచ్చినది.")),
    m("drought_2026_share", "Mandals declared drought-hit, share of all", "మొత్తం మండలాల్లో కరువు మండలాలుగా ప్రకటించిన వాటి వాటా", "%", "low", "0", "2026-10-31", DRY_SRC, "estimated", KHARIF,
      ("Numbers by district from press reports: a table of the first order (388 mandals) and the 24 mandals of the second. A district that no order names has 0.", "జిల్లాల లెక్క పత్రికా కథనాల నుంచి: మొదటి ఉత్తర్వు పట్టిక (388 మండలాలు), రెండో ఉత్తర్వులోని 24 మండలాలు. ఉత్తర్వుల్లో పేరు లేని జిల్లాకు 0."),
      method="Mandals declared in the orders of 1 and 31 October 2026 divided by all mandals of the district; 21 districts add up to the 412 of the state."),
    m("drought_2026", "Mandals declared drought-hit", "కరువు మండలాలుగా ప్రకటించినవి", "mandals", "low", "0", "2026-10-31", DRY_SRC, "reported", KHARIF,
      ("Numbers by district from press reports: a table of the first order (388 mandals) and the 24 mandals of the second. A district that no order names has 0.", "జిల్లాల లెక్క పత్రికా కథనాల నుంచి: మొదటి ఉత్తర్వు పట్టిక (388 మండలాలు), రెండో ఉత్తర్వులోని 24 మండలాలు. ఉత్తర్వుల్లో పేరు లేని జిల్లాకు 0.")),
]
by_code = {p.CODE[d]: v for d, v in p.RAIN.items()}
hit = {p.CODE[d]: n for d, n in p.DROUGHT.items()}
size = {c: sum(u["parent"] == c for u in p.MANDALS.values()) for c in by_code}
rows = {c: [by_code[c][0], by_code[c][1], round(100 * hit.get(c, 0) / size[c], 1), hit.get(c, 0)] for c in sorted(by_code)}
top = [-state[2], state[0], round(100 * sum(hit.values()) / sum(size.values()), 1), sum(hit.values())]
assert len(rows) == 28 and sum(size.values()) == 688

if __name__ == "__main__":
    out = {"metrics": METRICS, "matrix": {"district": {"units": list(rows), "values": list(rows.values())}, "state": {"units": ["s:28"], "values": [top]}}}
    (ROOT / "out/stats/extra/season.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), "utf-8")
    p.register(ROOT / "sources.csv")
    print(rows, top)
