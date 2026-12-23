"""Problems of places (out/problems/index.json), clearance proposals by district (out/problems/clearances.json).

python pipelines/projects/problems.py [FOLDER_OF_PARIVESH_MIRROR]
Level rule: 3 = people die or lose their living in large numbers by the source; 2 = more than one district or a measured loss; 1 = local or already easing.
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


def f(key, value, unit, as_of, src=SES, kind="official", note=None):
    return {"key": key, "value": value, "unit": unit, "as_of": as_of, "kind": kind, "source": src, **({"note": {"en": note}} if note else {})}


def x(id_, kind, en, te, area, level, rule, since, status, facts, text, te_text=None, **k):
    return {"id": f"x:{id_}", "kind": kind, "name": {"en": en, "te": te}, "area": area, "level": level, "rule": rule, "since": since, "status": status, "facts": facts,
            "text": {"en": text, **({"te": te_text} if te_text else {})}, "sources": sorted({q["source"] for q in facts}), **k}


def spot(slug, key, en, te, text, contract):
    p = POS[key]
    return x(f"accident-spots-{slug}", "roads", en, te, [CODE[p["district"]]], 1, "Accident spot named in a highway contract, repair under way", None, "easing",
             [f("repair_contract", contract, "crore rupees", "2026-12-01", NH)], text, at=p["at"])


P = [
    x("road-deaths", "roads", "Deaths on the roads", "రోడ్డు ప్రమాద మరణాలు", ["s:28"], 3, "More than 1,000 deaths a year", None, "open",
      [f("road_deaths", 7477, "people", "2024-11", note="January to November 2024"), f("road_accidents", 16898, "accidents", "2024-11", note="January to November 2024"), f("road_deaths_2023", 8137, "people", "2023", ABS), f("road_accidents_2023", 19949, "accidents", "2023", ABS)],
      "8,137 people died in 19,949 road accidents in 2023, and 7,477 from January to November 2024. The state's aim since 2015 is 15% fewer deaths each year; the survey puts the state in 8th place in India by number of deaths.",
      "2023లో 19,949 ప్రమాదాల్లో 8,137 మంది మరణించారు."),
    x("groundwater", "groundwater", "Over-used groundwater", "అధికంగా తోడుతున్న భూగర్భ జలాలు", ["s:28"], 2, "Several mandals above the yearly recharge", None, "open",
      [f("mandals_over_exploited", 9, "mandals", "2024"), f("mandals_critical", 2, "mandals", "2024"), f("mandals_semi_critical", 38, "mandals", "2024"), f("villages_over_exploited", 830, "villages", "2024"), f("groundwater_use", 29.8, "% of yearly supply", "2024")],
      "In 9 of 679 mandals and 830 villages more groundwater is pumped than comes back in a year (estimate 2023-24). For the whole state the use is 29.8% of the yearly supply. The survey does not name the mandals.",
      "679 మండలాల్లో 9 మండలాల్లో తిరిగి చేరే నీటి కంటే ఎక్కువ తోడుతున్నారు."),
    x("drought-2023-24", "drought", "Drought mandals 2023-24", "కరువు మండలాలు 2023-24", ["s:28"], 2, "More than 50 mandals declared", "2023", "easing",
      [f("drought_mandals_kharif", 103, "mandals", "2023", note="80 of them severe, in 7 districts"), f("drought_mandals_rabi", 87, "mandals", "2024", note="63 of them severe, in 6 districts"), f("monsoon_rain_2024", 18.6, "% above normal", "2024-09", SEA)],
      "The state declared 103 mandals drought-hit in the 2023 monsoon season and 87 in the winter season that followed. The monsoon of 2024 brought 18.6% more rain than normal. Later declarations are known from press reports only, which were not opened yet.",
      "2023 ఖరీఫ్‌లో 103, రబీలో 87 మండలాలను కరువు మండలాలుగా ప్రకటించారు."),
    x("coast-erosion-krishna", "erosion", "The sea takes land: Krishna coast", "సముద్ర కోత: కృష్ణా తీరం", [CODE["Krishna"]], 2, "More than 50 km of coast eroded", "1990", "open",
      [f("coast_eroded", 59.5, "km", "2021", kind="measured", note="Change of the shoreline 1990 to 2021 from satellite pictures")],
      "59.5 km of the coast lost land between 1990 and 2021, the longest stretch of all districts. Checks on the ground were still going on when the survey was written.", "1990 నుంచి 2021 వరకు 59.5 కి.మీ. తీరం కోతకు గురైంది."),
    x("coast-erosion-kakinada", "erosion", "The sea takes land: Kakinada coast", "సముద్ర కోత: కాకినాడ తీరం", [CODE["Kakinada"]], 2, "More than 50 km of coast eroded", "1990", "open",
      [f("coast_eroded", 57.4, "km", "2021", kind="measured", note="Change of the shoreline 1990 to 2021 from satellite pictures")],
      "57.4 km of the coast lost land between 1990 and 2021.", "1990 నుంచి 2021 వరకు 57.4 కి.మీ. తీరం కోతకు గురైంది."),
    x("coast-erosion", "erosion", "Coast erosion", "తీర ప్రాంత కోత", ["s:28"], 2, "More than one district", "1990", "open",
      [f("coast_eroded", 264.46, "km", "2021", kind="measured"), f("coast_growing", 550.75, "km", "2021", kind="measured"), f("coast_stable", 203.09, "km", "2021", kind="measured")],
      "264 km (26%) of the coast lost land between 1990 and 2021, 551 km (54%) gained land and 203 km (20%) stayed the same, by satellite pictures.", "1990–2021 మధ్య 264 కి.మీ. తీరం కోతకు గురైంది; 551 కి.మీ. పెరిగింది."),
    x("floods-2024", "flood", "Roads damaged by rain and floods, 2024", "2024 వర్షాలు, వరదల్లో దెబ్బతిన్న రోడ్లు", ["s:28"], 2, "More than one district", "2024-07", "easing",
      [f("road_repairs_planned", 1256, "works", "2024-12"), f("road_repairs_done", 567, "works", "2024-12")],
      "Heavy rain and floods from July to September 2024 damaged state highways and culverts. Of 1,256 repair works 567 were complete and 689 in progress when the survey was written.", "1,256 మరమ్మతు పనుల్లో 567 పూర్తయ్యాయి."),
    x("cyclone-michaung", "cyclone", "Cyclone Michaung, December 2023", "మిచాంగ్ తుపాను, డిసెంబర్ 2023", ["s:28"], 1, "Easing: repairs under way", "2023-12", "easing",
      [f("road_repairs_sanctioned", 273, "works", "2024-12"), f("road_repair_money", 62, "crore rupees", "2024-12")],
      "The state sanctioned ₹62 crore for 273 repair works on roads and culverts. Newer cyclones are known from press reports only, which were not opened yet.", "రోడ్ల మరమ్మతులకు ₹62 కోట్లు మంజూరు."),
    x("anaemia", "health", "Anaemia in pregnant women", "గర్భిణుల్లో రక్తహీనత", ["s:28"], 2, "More than one third of those tested", None, "open",
      [f("anaemia_state_screening", 34.22, "% of pregnant women tested", "2024-12")], "The state's own screening found anaemia in 34.22% of pregnant women up to December 2024, after 33.38% in 2023-24. The same survey also gives 53.70% as the general share in the state.",
      "పరీక్షించిన గర్భిణుల్లో 34.22% మందికి రక్తహీనత."),
    spot("nellore", "nhai:14", "Accident spots on NH-16 at Nellore", "నెల్లూరు వద్ద ఎన్‌హెచ్-16 ప్రమాద స్థలాలు", "Three junctions on the official list of accident spots get an underpass, a service road and a flyover: Golagamudi, Sundaraiah Colony and Nellore T junction.", 74.88),
    spot("nagulauppalapadu", "nhai:9", "Accident spots on NH-16, Prakasam", "ప్రకాశం ఎన్‌హెచ్-16 ప్రమాద స్థలాలు", "Two junctions on the official list of accident spots get underpasses: Nagulauppalapadu and Rajupalem.", 59.59),
    spot("jonnada", "nhai:23", "Accident spots on NH-216A, Jonnada", "జొన్నాడ ఎన్‌హెచ్-216ఏ ప్రమాద స్థలాలు", "Flyovers at the junctions Jonnada, Undrajavaram and Tetali, all on the official list of accident spots.", 119.15),
    spot("madiki", "nhai:19", "Accident spots on NH-216A, Madiki to Ravulapalem", "మడికి–రావులపాలెం ప్రమాద స్థలాలు", "Service roads and safer junctions at Madiki, Chemudulanka, Choppella and Ravulapalem.", 28.55),
    spot("gammon-junction", "gammon-junction-flyover", "Accident spot at Gammon Junction, NH-16", "గామన్ జంక్షన్ ప్రమాద స్థలం", "A flyover is being built at Gammon Junction near Rajamahendravaram, a place on the official list of accident spots.", 188.91),
]

if __name__ == "__main__":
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
