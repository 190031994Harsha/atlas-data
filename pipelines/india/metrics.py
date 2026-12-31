"""Newer figures of all states and union territories from opened official tables -> out/stats/extra/india.json

python pipelines/india/metrics.py          then: python tools/extras.py && python tools/validate.py
Input: pipelines/india/data/metrics.csv (state, key, value; an empty value = the paper has no figure, or joins units that are separate today).
Every table is checked against what the same paper prints for all of India (CHECK) before anything is written.
"""
import csv, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DST = ROOT / "out/stats/extra/india.json"


def metric(key, group, unit, as_of, source, better, fmt, en, te, period_en, period_te, note_en=None, note_te=None, **more):
    m = {"levels": ["state"], "source": source, "kind": "official", "scope": "india", "key": key, "group": group, "unit": unit, "as_of": as_of,
         "better": better, "format": fmt, "label": {"en": en, "te": te}, "period": {"en": period_en, "te": period_te}}
    if note_en:
        m["note"] = {"en": note_en, **({"te": note_te} if note_te else {})}
    return m | more


METRICS = [
    metric("s_forest_tree", "land", "%", "2023", "src:in-isfr-2023", "none", "0.0",
           "Land under forest and trees", "అడవులు, చెట్లు ఉన్న భూమి వాటా",
           "India State of Forest Report 2023", "భారత అటవీ స్థితి నివేదిక 2023",
           "Share of the area. Seen from satellites; plantations, orchards and trees outside forests count too. The report gives one share for Jammu and Kashmir and Ladakh together, 12.69 %, so both stay empty.",
           "మొత్తం విస్తీర్ణంలో వాటా. ఉపగ్రహ చిత్రాల ఆధారంగా; తోటలు, అడవుల బయట ఉన్న చెట్లు కూడా కలిపి. జమ్మూ కాశ్మీర్, లడఖ్‌లకు కలిపి ఒకే వాటా (12.69 %) ఇచ్చారు, అందుకే రెండూ ఖాళీ."),
    metric("s_infant_deaths_2024", "health", "per 1,000 live births", "2024", "src:in-srs-bulletin-2024", "low", "0",
           "Babies who die before their first birthday, per 1,000", "ఏడాది లోపు శిశు మరణాలు, ప్రతి 1,000 జననాలకు",
           "2024, sample registration", "2024, నమూనా నమోదు",
           "In small states and union territories few births are counted: their figure is an average of three years, and it can jump.",
           "చిన్న రాష్ట్రాల్లో, కేంద్రపాలిత ప్రాంతాల్లో లెక్కలోకి వచ్చే జననాలు తక్కువ: అక్కడి లెక్క మూడేళ్ల సగటు, అది బాగా మారవచ్చు.",
           unit_label={"en": "per 1,000 live births", "te": "(1,000 జననాలకు)"}, rate=True),
    metric("s_life_expectancy", "health", "years", "2023", "src:in-rbi-states-2025-life", "high", "0.0",
           "Life expectancy at birth", "పుట్టినప్పుడు సగటు ఆయుర్దాయం",
           "2019 to 2023, sample registration", "2019 నుంచి 2023 వరకు, నమూనా నమోదు",
           "Worked out for the larger states only. Jammu and Kashmir and Ladakh have one figure together, 74.4, and stay empty here.",
           "పెద్ద రాష్ట్రాలకు మాత్రమే లెక్కించారు. జమ్మూ కాశ్మీర్, లడఖ్‌లకు కలిపి ఒకే లెక్క (74.4) ఉంది, అందుకే ఇక్కడ అవి ఖాళీ.",
           unit_label={"en": "years", "te": "ఏళ్లు"}, rate=True),
    metric("s_highways_km", "services", "km", "2024-12-31", "src:in-rbi-states-2025-highways", "none", "0",
           "Length of national highways", "జాతీయ రహదారుల పొడవు",
           "31 December 2024", "2024 డిసెంబర్ 31",
           "The paper gives one figure for Jammu and Kashmir and Ladakh together: 2,741 km. That is why both stay empty.",
           "జమ్మూ కాశ్మీర్, లడఖ్‌లకు కలిపి ఒకే లెక్క ఇచ్చారు: 2,741 కి.మీ. అందుకే రెండూ ఖాళీగా ఉన్నాయి.", rate=False),
    metric("s_solar_mw", "services", "MW", "2026-10-31", "src:in-mnre-states-2026-10", "none", "0",
           "Solar power installed", "ఏర్పాటైన సౌర విద్యుత్ సామర్థ్యం",
           "31 October 2026", "2026 అక్టోబర్ 31",
           "Counted where the panels stand: solar parks, roofs, the solar part of hybrid plants, and panels without a grid connection.",
           "ప్యానెళ్లు ఉన్న చోటు ప్రకారం: సోలార్ పార్కులు, పైకప్పులు, హైబ్రిడ్ ప్లాంట్ల సౌర భాగం, గ్రిడ్‌కు కలపని ప్యానెళ్లు కలిపి.",
           unit_label={"en": "MW", "te": "మెగావాట్లు"}, rate=False),
    metric("s_tap_water", "services", "%", "2025-12-02", "src:in-jjm-ls912-2025", "high", "0.0",
           "Village homes with a tap connection", "కుళాయి కనెక్షన్ ఉన్న గ్రామీణ ఇళ్లు",
           "2 December 2025, as reported by the states", "2025 డిసెంబర్ 2, రాష్ట్రాలు తెలిపిన లెక్క",
           "Village homes only. Delhi and Chandigarh have no villages in this count.",
           "గ్రామీణ ఇళ్లు మాత్రమే. ఈ లెక్కలో ఢిల్లీ, చండీగఢ్‌లకు గ్రామాలు లేవు."),
    metric("s_poverty_mpi", "money", "%", "2021", "src:in-rbi-states-2025-mpi", "low", "0.0",
           "People in multidimensional poverty", "బహుముఖ పేదరికంలో ఉన్నవారు",
           "Family health survey 2019-21, NITI Aayog", "కుటుంబ ఆరోగ్య సర్వే 2019-21, నీతి ఆయోగ్",
           "People who lack several things at once in health, schooling and living conditions, such as food, school years, cooking gas, water or a sound house. It is not about income.",
           "ఆరోగ్యం, చదువు, జీవన పరిస్థితుల్లో ఒకేసారి పలు కొరతలు ఉన్నవారు: ఆహారం, బడిలో చదివిన ఏళ్లు, వంట గ్యాస్, నీరు, గట్టి ఇల్లు వంటివి. ఇది ఆదాయం లెక్క కాదు."),
]
# key: (figure for India printed in the same paper, lowest and highest value that is possible, how the rows must fit it, allowed difference)
CHECK = {
    "s_forest_tree": (25.17, 0, 100, "between", 0),
    "s_infant_deaths_2024": (24, 0, 60, "between", 0),
    "s_life_expectancy": (70.3, 60, 80, "between", 0),  # SRS 2019-23
    "s_highways_km": (146195 - 2741 - 60, 0, 30000, "sum", 1),  # one row for Jammu and Kashmir with Ladakh; 60 km of the total stand in no row of the paper
    "s_solar_mw": (174547.05 - 45.01, 0, 60000, "sum", .1),  # 45.01 MW stand in the row "Others"
    "s_tap_water": (81.37, 0, 100, "between", 0),
    "s_poverty_mpi": (14.96, 0, 100, "between", 0),
}

if __name__ == "__main__":
    units = [u["id"] for u in json.loads((ROOT / "out/units/states.json").read_text("utf-8"))["units"]]
    table: dict[str, dict[str, float | None]] = {}
    with open(HERE / "data/metrics.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            assert r["state"] in units and r["state"] not in table.setdefault(r["key"], {}), r
            table[r["key"]][r["state"]] = float(r["value"]) if r["value"] else None
    assert set(table) == {m["key"] for m in METRICS} == set(CHECK), sorted(table)
    for key, (india, low, high, how, slack) in CHECK.items():
        have = [v for v in table[key].values() if v is not None]
        assert len(table[key]) == len(units) and all(low <= v <= high for v in have), key
        found = sum(have)
        assert abs(found - india) <= slack if how == "sum" else min(have) < india < max(have), (key, found, india)
        print(f"{key}: {len(have)} of {len(units)} rows, India {india}, " + (f"sum of rows {found:.2f}" if how == "sum" else f"rows {min(have)} to {max(have)}"))
    values = [[table[m["key"]][u] for m in METRICS] for u in units]
    DST.write_text(json.dumps({"metrics": METRICS, "matrix": {"state": {"units": units, "values": values}}}, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
    print(DST, DST.stat().st_size, "bytes")
