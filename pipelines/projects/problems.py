"""Problems of places (out/problems/index.json), clearance proposals by district (out/problems/clearances.json).

python pipelines/projects/problems.py [FOLDER_OF_PARIVESH_MIRROR]
The level of an entry follows the one rule of its kind (table RULES): rates or official classes, never a bare count that any large area reaches.
"""
import csv, glob, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import rules
from build import CODE, POS

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "out/problems"
SES, ABS, NH, SEA = "src:ap-ses-2024-25", "src:des-abstract-2024", "src:nhai-2026-12", "src:des-crops-2025"


# One rule for each kind. The app shows it under "Why this level".
RULES = {
    "roads": ("By road deaths a year for every 100,000 people: 3 = 20 or more, 2 = 10 to under 20, 1 = fewer. A single accident spot named in a repair contract is 1",
              "ఏడాదికి ప్రతి లక్ష మందికి రోడ్డు ప్రమాద మరణాలను బట్టి: 20 లేదా ఎక్కువ ఉంటే 3, 10 నుంచి 20 లోపు ఉంటే 2, అంతకంటే తక్కువైతే 1. మరమ్మతుల కాంట్రాక్టులో పేర్కొన్న ఒక్కో ప్రమాద స్థలానికి 1"),
    "groundwater": ("By the official class of the whole area, which is the share of the yearly supply that is pumped: 3 = over-exploited (more than 100%), 2 = critical or semi-critical (above 70% to 100%), 1 = safe (70% or less) with over-used places inside it",
                    "మొత్తం ప్రాంతానికి అధికారిక వర్గాన్ని బట్టి (ఏడాదికి లభించే నీటిలో తోడే వాటా): 100% కంటే ఎక్కువైతే 3, 70% దాటి 100% వరకు (సెమీ క్రిటికల్, క్రిటికల్) ఉంటే 2, 70% లేదా తక్కువే అయినా లోపల అధికంగా తోడే చోట్లు ఉంటే 1"),
    "drought": ("By the share of the state's mandals that the state declared drought-hit in one season: 3 = a quarter or more, 2 = 5% to under 25%, 1 = less",
                "ఒక సీజన్‌లో ప్రభుత్వం కరువు మండలాలుగా ప్రకటించిన మండలాల వాటాను బట్టి: రాష్ట్ర మండలాల్లో 25% లేదా ఎక్కువైతే 3, 5% నుంచి 25% లోపు అయితే 2, అంతకంటే తక్కువైతే 1"),
    "erosion": ("By the share of the area's coast that lost land: 3 = half or more, 2 = a quarter to under half, 1 = less. Where the source gives only kilometres for a district: 2 = a fifth or more of all eroded coast of the state, 1 = less",
                "ఆ ప్రాంత తీరంలో కోతకు గురైన వాటాను బట్టి: సగం లేదా ఎక్కువైతే 3, పావు వంతు నుంచి సగం లోపు అయితే 2, తక్కువైతే 1. జిల్లాకు కిలోమీటర్లు మాత్రమే తెలిస్తే: రాష్ట్రంలో కోతకు గురైన మొత్తం తీరంలో ఐదో వంతు లేదా ఎక్కువ అక్కడ ఉంటే 2, తక్కువైతే 1"),
    "flood": ("By the loss that the source counts: 3 = deaths, 2 = damage across the state or in more than one district, no deaths counted, 1 = damage in one district only",
              "ఆధారంలో లెక్కించిన నష్టాన్ని బట్టి: మరణాలు ఉంటే 3, మరణాల లెక్క లేకుండా రాష్ట్రవ్యాప్తంగా లేదా ఒకటి కంటే ఎక్కువ జిల్లాల్లో నష్టం ఉంటే 2, ఒకే జిల్లాలో నష్టం ఉంటే 1"),
    "cyclone": ("By the loss that the source counts: 3 = deaths, 2 = damage across the state or in more than one district, no deaths counted, 1 = damage in one district only",
                "ఆధారంలో లెక్కించిన నష్టాన్ని బట్టి: మరణాలు ఉంటే 3, మరణాల లెక్క లేకుండా రాష్ట్రవ్యాప్తంగా లేదా ఒకటి కంటే ఎక్కువ జిల్లాల్లో నష్టం ఉంటే 2, ఒకే జిల్లాలో నష్టం ఉంటే 1"),
    "health": ("By the share of the people tested who have the condition: 3 = 40% or more, 2 = 20% to under 40%, 1 = less",
               "పరీక్షించిన వారిలో ఆ సమస్య ఉన్నవారి వాటాను బట్టి: 40% లేదా ఎక్కువైతే 3, 20% నుంచి 40% లోపు అయితే 2, తక్కువైతే 1"),
}


def span(en, te=None):
    """The time an entry speaks of, with the honest remark that nothing newer was found."""
    return {"en": f"{en}, no newer figure found by us", "te": f"{te or en}; ఇంతకంటే కొత్త లెక్క మాకు దొరకలేదు"}


def f(key, value, unit, as_of, src=SES, kind="official", note=None, method=None):
    note = {"en": note} if isinstance(note, str) else {"en": note[0], "te": note[1]} if note else None
    return {"key": key, "value": value, "unit": unit, "as_of": as_of, "kind": kind, "source": src, **({"note": note} if note else {}), **({"method": method} if method else {})}


def x(id_, kind, en, te, area, level, since, status, period, facts, text, te_text, **k):
    rule, rule_te = RULES[kind]
    return {"id": f"x:{id_}", "kind": kind, "name": {"en": en, "te": te}, "area": area, "level": level, "rule": rule, "rule_te": rule_te, "since": since, "status": status, "period": period, "facts": facts,
            "text": {"en": text, "te": te_text}, "sources": sorted({q["source"] for q in facts}), **k}


def spot(slug, key, en, te, text, te_text, contract):
    p = POS[key]
    return x(f"accident-spots-{slug}", "roads", en, te, [CODE[p["district"]]], 1, None, "easing", {"en": "List of contracts of December 2026", "te": "2026 డిసెంబర్ కాంట్రాక్టుల జాబితా"},
             [f("repair_contract", contract, "crore rupees", "2026-12-01", NH)], text, te_text, at=p["at"])


JAN_NOV = ("January to November 2024", "2024 జనవరి నుంచి నవంబర్ వరకు")
SHORE = ("Change of the shoreline 1990 to 2021 from satellite pictures", "ఉపగ్రహ చిత్రాల ప్రకారం 1990 నుంచి 2021 వరకు తీరరేఖలో వచ్చిన మార్పు")
P = [
    x("road-deaths", "roads", "Deaths on the roads", "రోడ్డు ప్రమాద మరణాలు", ["s:28"], 2, None, "open", span("2023 and 2024", "2023, 2024"),
      [f("road_death_rate", 15.3, "for every 100,000 people", "2023", ABS, "estimated", method="8,137 deaths of 2023 divided by 53.2 million people, a value between the official projections for 2021 (52.849 million) and 2026 (53.740 million)."),
       f("road_deaths_2023", 8137, "people", "2023", ABS), f("road_accidents_2023", 19949, "accidents", "2023", ABS),
       f("road_deaths", 7477, "people", "2024-11", note=JAN_NOV), f("road_accidents", 16898, "accidents", "2024-11", note=JAN_NOV)],
      "8,137 people died in 19,949 road accidents in 2023, and 7,477 from January to November 2024. The state's aim since 2015 is 15% fewer deaths each year; the survey puts the state in 8th place in India by number of deaths.",
      "2023లో 19,949 రోడ్డు ప్రమాదాల్లో 8,137 మంది మరణించారు. 2024 జనవరి నుంచి నవంబర్ వరకు 7,477 మంది మరణించారు. మరణాలను ఏటా 15% తగ్గించాలన్నది 2015 నుంచి రాష్ట్ర లక్ష్యం. మరణాల సంఖ్యలో రాష్ట్రం దేశంలో 8వ స్థానంలో ఉందని సర్వే చెబుతోంది."),
    x("groundwater", "groundwater", "Over-used groundwater", "అధికంగా తోడుతున్న భూగర్భ జలాలు", ["s:28"], 1, None, "open", span("2023-24"),
      [f("groundwater_use", 29.8, "% of yearly supply", "2024"), f("mandals_over_exploited", 9, "mandals", "2024"), f("mandals_critical", 2, "mandals", "2024"), f("mandals_semi_critical", 38, "mandals", "2024"), f("villages_over_exploited", 830, "villages", "2024")],
      "In 9 of 679 mandals and 830 villages more groundwater is pumped than comes back in a year (estimate 2023-24). For the whole state the use is 29.8% of the yearly supply. The survey does not name the mandals.",
      "679 మండలాల్లో 9 మండలాల్లో, అలాగే 830 గ్రామాల్లో ఏడాదిలో తిరిగి చేరే నీటి కంటే ఎక్కువ భూగర్భ జలాన్ని తోడుతున్నారు (2023-24 అంచనా). రాష్ట్రం మొత్తంగా చూస్తే ఏడాదికి లభించే నీటిలో 29.8% వాడుతున్నారు. ఆ మండలాల పేర్లు సర్వేలో లేవు."),
    x("drought-2023-24", "drought", "Drought mandals 2023-24", "కరువు మండలాలు 2023-24", ["s:28"], 2, "2023", "easing", span("2023-24"),
      [f("drought_mandals_kharif", 103, "mandals", "2023", note=("80 of them severe, in 7 districts", "7 జిల్లాల్లో; వీటిలో 80 తీవ్ర కరువు మండలాలు")), f("drought_mandals_rabi", 87, "mandals", "2024", note=("63 of them severe, in 6 districts", "6 జిల్లాల్లో; వీటిలో 63 తీవ్ర కరువు మండలాలు")), f("monsoon_rain_2024", 18.6, "% above normal", "2024-09", SEA)],
      "The state declared 103 mandals drought-hit in the 2023 monsoon season and 87 in the winter season that followed. The monsoon of 2024 brought 18.6% more rain than normal.",
      "2023 ఖరీఫ్‌లో 103 మండలాలను, ఆ తర్వాతి రబీలో 87 మండలాలను ప్రభుత్వం కరువు మండలాలుగా ప్రకటించింది. 2024 నైరుతి రుతుపవనాల కాలంలో సాధారణం కంటే 18.6% ఎక్కువ వర్షం కురిసింది."),
    x("coast-erosion-krishna", "erosion", "The sea takes land: Krishna coast", "సముద్ర కోత: కృష్ణా తీరం", [CODE["Krishna"]], 2, "1990", "open", span("1990 to 2021", "1990 నుంచి 2021 వరకు"),
      [f("coast_eroded", 59.5, "km", "2021", kind="measured", note=SHORE)],
      "59.5 km of the coast lost land between 1990 and 2021, the longest stretch of all districts. Checks on the ground were still going on when the survey was written.",
      "1990 నుంచి 2021 వరకు 59.5 కి.మీ. తీరం కోతకు గురైంది. అన్ని జిల్లాల్లో ఇదే ఎక్కువ. సర్వే రాసే నాటికి క్షేత్రస్థాయి పరిశీలన ఇంకా జరుగుతోంది."),
    x("coast-erosion-kakinada", "erosion", "The sea takes land: Kakinada coast", "సముద్ర కోత: కాకినాడ తీరం", [CODE["Kakinada"]], 2, "1990", "open", span("1990 to 2021", "1990 నుంచి 2021 వరకు"),
      [f("coast_eroded", 57.4, "km", "2021", kind="measured", note=SHORE)],
      "57.4 km of the coast lost land between 1990 and 2021.", "1990 నుంచి 2021 వరకు 57.4 కి.మీ. తీరం కోతకు గురైంది."),
    x("coast-erosion", "erosion", "Coast erosion", "తీర ప్రాంత కోత", ["s:28"], 2, "1990", "open", span("1990 to 2021", "1990 నుంచి 2021 వరకు"),
      [f("coast_eroded_share", 26, "% of the coast", "2021", kind="measured", note=SHORE), f("coast_eroded", 264.46, "km", "2021", kind="measured"), f("coast_growing", 550.75, "km", "2021", kind="measured"), f("coast_stable", 203.09, "km", "2021", kind="measured")],
      "264 km (26%) of the coast lost land between 1990 and 2021, 551 km (54%) gained land and 203 km (20%) stayed the same, by satellite pictures.",
      "ఉపగ్రహ చిత్రాల ప్రకారం 1990 నుంచి 2021 వరకు 264 కి.మీ. (26%) తీరం కోతకు గురైంది; 551 కి.మీ. (54%) తీరంలో భూమి పెరిగింది; 203 కి.మీ. (20%) మారలేదు."),
    x("floods-2024", "flood", "Roads damaged by rain and floods, 2024", "2024 వర్షాలు, వరదల్లో దెబ్బతిన్న రోడ్లు", ["s:28"], 2, "2024-07", "easing", span("July to September 2024", "2024 జూలై నుంచి సెప్టెంబర్ వరకు"),
      [f("road_repairs_planned", 1256, "works", "2024-12"), f("road_repairs_done", 567, "works", "2024-12")],
      "Heavy rain and floods from July to September 2024 damaged state highways and culverts. Of 1,256 repair works 567 were complete and 689 in progress when the survey was written. This entry speaks of roads only.",
      "2024 జూలై నుంచి సెప్టెంబర్ వరకు భారీ వర్షాలు, వరదల వల్ల రాష్ట్ర రహదారులు, కల్వర్టులు దెబ్బతిన్నాయి. సర్వే రాసే నాటికి 1,256 మరమ్మతు పనుల్లో 567 పూర్తయ్యాయి, 689 జరుగుతున్నాయి. ఈ వివరాలు రోడ్లకు మాత్రమే సంబంధించినవి."),
    x("cyclone-michaung", "cyclone", "Cyclone Michaung, December 2023", "మిచాంగ్ తుపాను, డిసెంబర్ 2023", ["s:28"], 2, "2023-12", "easing", {"en": "December 2023, repairs as of December 2024", "te": "2023 డిసెంబర్; మరమ్మతులు 2024 డిసెంబర్ నాటికి"},
      [f("road_repairs_sanctioned", 273, "works", "2024-12"), f("road_repair_money", 62, "crore rupees", "2024-12")],
      "The state sanctioned ₹62 crore for 273 repair works on state roads and culverts. This entry speaks of roads only; the survey does not list the districts.",
      "దెబ్బతిన్న రాష్ట్ర రహదారులు, కల్వర్టుల 273 మరమ్మతు పనులకు ప్రభుత్వం ₹62 కోట్లు మంజూరు చేసింది. ఈ వివరాలు రోడ్లకు మాత్రమే సంబంధించినవి; జిల్లాల జాబితా సర్వేలో లేదు."),
    x("anaemia", "health", "Anaemia in pregnant women", "గర్భిణుల్లో రక్తహీనత", ["s:28"], 2, None, "open", span("2024-25, up to December 2024", "2024-25, డిసెంబర్ 2024 వరకు"),
      [f("anaemia_state_screening", 34.22, "% of pregnant women tested", "2024-12")], "The state's own screening found anaemia in 34.22% of pregnant women up to December 2024, after 33.38% in 2023-24. The same survey also gives 53.70% as the general share in the state.",
      "రాష్ట్ర ప్రభుత్వ పరీక్షల్లో డిసెంబర్ 2024 వరకు 34.22% మంది గర్భిణుల్లో రక్తహీనత కనిపించింది; 2023-24లో ఇది 33.38%. రాష్ట్రంలో సాధారణ వాటా 53.70% అని కూడా అదే సర్వే చెబుతోంది."),
    spot("nellore", "nhai:14", "Accident spots on NH-16 at Nellore", "నెల్లూరు వద్ద ఎన్‌హెచ్-16 ప్రమాద స్థలాలు", "Three junctions on the official list of accident spots get an underpass, a service road and a flyover: Golagamudi, Sundaraiah Colony and Nellore T junction.",
         "అధికారిక ప్రమాద స్థలాల జాబితాలోని మూడు కూడళ్ల వద్ద అండర్‌పాస్, సర్వీస్ రోడ్డు, ఫ్లైఓవర్ నిర్మిస్తారు: గొలగమూడి, సుందరయ్య కాలనీ, నెల్లూరు టీ జంక్షన్.", 74.88),
    spot("nagulauppalapadu", "nhai:9", "Accident spots on NH-16, Prakasam", "ప్రకాశం ఎన్‌హెచ్-16 ప్రమాద స్థలాలు", "Two junctions on the official list of accident spots get underpasses: Nagulauppalapadu and Rajupalem.",
         "అధికారిక ప్రమాద స్థలాల జాబితాలోని రెండు కూడళ్ల వద్ద అండర్‌పాస్‌లు నిర్మిస్తారు: నాగులుప్పలపాడు, రాజుపాలెం.", 59.59),
    spot("jonnada", "nhai:23", "Accident spots on NH-216A, Jonnada", "జొన్నాడ ఎన్‌హెచ్-216ఏ ప్రమాద స్థలాలు", "Flyovers at the junctions Jonnada, Undrajavaram and Tetali, all on the official list of accident spots.",
         "జొన్నాడ, ఉండ్రాజవరం, తేతలి కూడళ్ల వద్ద ఫ్లైఓవర్లు. ఈ మూడూ అధికారిక ప్రమాద స్థలాల జాబితాలో ఉన్నాయి.", 119.15),
    spot("madiki", "nhai:19", "Accident spots on NH-216A, Madiki to Ravulapalem", "మడికి–రావులపాలెం ప్రమాద స్థలాలు", "Service roads and safer junctions at Madiki, Chemudulanka, Choppella and Ravulapalem.",
         "మడికి, చెముడులంక, చొప్పెల్ల, రావులపాలెం వద్ద సర్వీస్ రోడ్లు, మరింత సురక్షితమైన కూడళ్లు.", 28.55),
    spot("gammon-junction", "gammon-junction-flyover", "Accident spot at Gammon Junction, NH-16", "గామన్ జంక్షన్ ప్రమాద స్థలం, ఎన్‌హెచ్-16", "A flyover is being built at Gammon Junction near Rajamahendravaram, a place on the official list of accident spots.",
         "రాజమహేంద్రవరం దగ్గర గామన్ జంక్షన్ వద్ద ఫ్లైఓవర్ నిర్మాణంలో ఉంది. ఈ చోటు అధికారిక ప్రమాద స్థలాల జాబితాలో ఉంది.", 188.91),
]

OPENED = Path(__file__).parent / "data/opened_2026-12-23.json"


def opened():
    """Entries of type `problem` from the pages opened on 23 December, or an empty list while the file is missing.
    They are not published by themselves: each needs area, level and Telugu text by hand, and the verdict of the second reader (add them to P with x())."""
    if not OPENED.exists():
        return []
    d = json.loads(OPENED.read_text("utf-8"))
    rows = d if isinstance(d, list) else [r for v in d.values() if isinstance(v, list) for r in v]
    return [r for r in rows if isinstance(r, dict) and r.get("type") == "problem"]


if __name__ == "__main__":
    print(len(opened()), "problem entries in the opened file" if OPENED.exists() else "problem entries: the opened file is not here yet")
    OUT.mkdir(exist_ok=True)
    (OUT / "index.json").write_text(json.dumps(P, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(len(P), "problems")
    if len(sys.argv) > 1:
        csv.field_size_limit(10**9)
        names = {re.sub("[^a-z]", "", k.lower()): v for k, v in CODE.items()} | {"anantpur": CODE["Anantapuramu"], "ananthapuramu": CODE["Anantapuramu"], "ysr": CODE["YSR Kadapa"], "nandyala": CODE["Nandyal"], "sripottisriramulunell": CODE["Sri Potti Sri Ramulu Nellore"]}
        by, miss, total = defaultdict(lambda: {"n": 0, "kind": Counter(), "state": Counter()}), Counter(), 0
        for file in glob.glob(sys.argv[1] + "/csv/*.csv"):
            for r in csv.DictReader(open(file, encoding="utf-8", errors="replace")):
                if (r.get("State") or "").strip().upper() != "ANDHRA PRADESH" or not (r.get("District") or "").strip():
                    continue
                key = re.sub("[^a-z]", "", r["District"].lower())
                d = names.get(key) or next((v for k, v in names.items() if len(k) > 4 and (key.startswith(k) or k.startswith(key))), None)
                if not d:
                    miss[r["District"]] += 1; continue
                s, total = r["Last Visible Status"].lower(), total + 1
                by[d]["n"] += 1
                by[d]["kind"][r["Project Category"] or "not stated"] += 1
                by[d]["state"]["granted" if "ec granted" in s else "refused" if "reject" in s else "withdrawn" if "delist" in s or "removed" in s or "withdraw" in s else "in progress"] += 1
        body = {"as_of": "2026-12-21", "source": "src:parivesh", "url": "https://parivesh.nic.in/", "total": total, "note": {"en": "Proposals for environmental, forest and coast clearances. Most are quarries. Applicants are not shown."},
                "districts": {d: {"n": v["n"], "kinds": v["kind"].most_common(6), "states": dict(v["state"])} for d, v in sorted(by.items())}}
        (OUT / "clearances.json").write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":")), "utf-8")
        print(total, "proposals in", len(by), "districts; not placed:", dict(miss))
