"""More figures of all states from the Statistical Abstract 2024 of Andhra Pradesh, chapter 27, and one figure of the state's survey -> out/stats/extra/states.json

python pipelines/stats/states_more.py work/raw/des_ap/abstract/Statistical_Abstract_2024.pdf        needs pdftotext
Every column is checked with a second column or table of the same book: birth minus death rate = natural growth (27.45); total between boys and girls;
printed ranks = ranks of the values; road length = kilometres (27.13) / area (27.1); electricity / use per person = a plausible population.
Left out on purpose: hospitals and beds (27.48: some states count only their own, others also central and local ones), poverty (27.50: 2011-12, undivided
Andhra Pradesh), life expectancy (27.46: major states only), electrified villages (27.20: 100 per cent everywhere).
"""
import json, re, subprocess, sys
from pathlib import Path

DST = Path(__file__).resolve().parents[2] / "out/stats/extra"
CODE = {"jammukashmir": 1, "himachalpradesh": 2, "punjab": 3, "chandigarh": 4, "uttarakhand": 5, "haryana": 6, "delhi": 7, "nctofdelhi": 7, "rajasthan": 8, "uttarpradesh": 9,
        "bihar": 10, "sikkim": 11, "arunachalpradesh": 12, "nagaland": 13, "manipur": 14, "mizoram": 15, "tripura": 16, "meghalaya": 17, "assam": 18, "westbengal": 19,
        "jharkhand": 20, "jarkhand": 20, "odisha": 21, "chhattisgarh": 22, "chattisgarh": 22, "madhyapradesh": 23, "gujarat": 24, "damandiu": -1, "dadranagarhaveli": -2,
        "maharashtra": 27, "andhrapradesh": 28, "karnataka": 29, "goa": 30, "lakshadweep": 31, "lakshwadweep": 31, "kerala": 32, "tamilnadu": 33, "puducherry": 34, "telangana": 36, "ladakh": 37,
        "dadranagarhavelidamandiu": 38, "dadranagrhavelidamandiu": 38, "allindia": 0}


def code(name):
    s = re.sub(r"\band\b|[^a-z]", "", name.lower())
    return 35 if s.startswith("andaman") else CODE.get(s)


def rows(page, n):
    """{code: last n numbers of the row}. A name printed in two or three lines is put together."""
    out, name = {}, ""
    for line in page.splitlines():
        line = re.sub(r"^\s*\d{1,2}\s*\.?\s+(?=[A-Za-z])|^\s*\d{1,2}\s*\.\s*", " ", line)
        m = re.match(r"^\s*([A-Za-z&,.* ()]*?)\s+((?:-?[\d,]*\d(?:\.\d*)?|-|NA)(?:\s+(?:-?[\d,]*\d(?:\.\d*)?|-|NA))*)\s*$", " " + line)
        if not m:
            name = (name + " " + line.strip()) if re.fullmatch(r"\s*[A-Za-z&* ]+\s*", line) and len(line.strip()) < 40 and "Terr" not in line else ""
            continue
        own, cells = m[1], m[2].split()
        c = code(name + " " + own) if code(name + " " + own) is not None else code(own)
        name = ""
        if c is None or len(cells) < n:
            continue
        assert c not in out, (c, line)
        out[c] = [None if x in ("-", "NA") else float(x.replace(",", "").rstrip(".")) for x in cells[-n:]]
    return out


def ranks_ok(values, printed, states):
    bad = []
    for group in (states, set(values) - states):
        for c in group:
            if values.get(c) is not None and printed.get(c):
                r = 1 + sum(v > values[c] for k, v in values.items() if k in group and v is not None)
                if abs(r - printed[c]) > 1:
                    bad.append((c, values[c], r, printed[c]))
    return bad


pages = subprocess.run(["pdftotext", "-layout", sys.argv[1], "-"], capture_output=True, timeout=200, check=True).stdout.decode("utf-8", "replace").split("\f")
at = lambda no, extra="": next(p for p in pages if re.search(rf"TABLE\s*-?\s*{re.escape(no)}(?!\d)", p) and extra in p and "CONTENTS" not in p)  # noqa: E731
UT = {1, 4, 7, 31, 34, 35, 37, 38, -1, -2}
STATES = {c for c in CODE.values() if c > 0} - UT

born, grow = rows(at("27.44"), 6), rows(at("27.45"), 6)
for c, r in born.items():
    assert abs(r[0] - r[3] - grow[c][0]) < .11, ("natural growth", c, r, grow[c])
    assert min(r[1:3]) <= r[0] <= max(r[1:3]) and min(r[4:]) <= r[3] <= max(r[4:]), ("rural, urban", c, r)
school = rows(at("27.34", "Higher Secondary"), 6)
for c, r in school.items():
    assert min(r[:2]) <= r[2] <= max(r[:2]) and min(r[3:5]) <= r[5] <= max(r[3:5]), ("boys, girls", c, r)
road = rows(at("27.15"), 6)
km, area = rows(at("27.13"), 7), {}
print("road ranks", ranks_ok({c: r[0] for c, r in road.items() if c}, {c: r[1] for c, r in road.items() if c}, STATES | {1}))
units = json.loads((DST.parents[1] / "units/states.json").read_text("utf-8"))["units"]
area = {int(u["id"][2:]): u["area_km2"] for u in units}
for c, r in road.items():
    if c > 0 and c in km and abs(km[c][-1] / area[c] * 100 / r[0] - 1) > .03:
        print("road length / our area differs", c, r[0], round(km[c][-1] / area[c] * 100, 1))
power = rows(at("27.19", "Per Capita"), 3)
use = {c: r[1] for c, r in power.items() if c != 37}  # that row is Jammu and Kashmir with Ladakh
print("power ranks", ranks_ok({c: v for c, v in use.items() if c}, {c: r[2] for c, r in power.items() if c}, STATES))
people = json.loads((DST.parent / "matrix/state.json").read_text("utf-8")); i = people["metrics"].index("s_population")
people = {int(u[2:]): v[i] for u, v in zip(people["units"], people["values"])}
for c, r in power.items():
    if c > 0 and people[c] and not .85 < r[0] * 1e6 / r[1] / people[c] < 1.05:
        print("electricity / use per person against the projection", c, round(r[0] / r[1], 2), "million", people[c])

B = {"levels": ["state"], "source": "src:des-abstract-2024", "kind": "official", "scope": "india"}
METRICS = [
    ({"key": "s_birth_rate", "group": "health", "unit": "per 1,000", "as_of": "2020", "better": "none", "format": "0.0", "label": {"en": "Births per 1,000 people", "te": "1,000 మందికి జననాలు"},
      "period": {"en": "2020, sample registration", "te": "2020, నమూనా నమోదు"}}, {c: r[0] for c, r in born.items()}),
    ({"key": "s_death_rate", "group": "health", "unit": "per 1,000", "as_of": "2020", "better": "none", "format": "0.0", "label": {"en": "Deaths per 1,000 people", "te": "1,000 మందికి మరణాలు"},
      "period": {"en": "2020, sample registration", "te": "2020, నమూనా నమోదు"},
      "note": {"en": "States with many old people have more deaths at the same health.", "te": "వృద్ధులు ఎక్కువగా ఉన్న రాష్ట్రాల్లో, ఆరోగ్య పరిస్థితి అదే అయినా, మరణాలు ఎక్కువగా ఉంటాయి."}}, {c: r[3] for c, r in born.items()}),
    ({"key": "s_school_9_10", "group": "learning", "unit": "%", "as_of": "2024-03-31", "better": "high", "format": "0.0", "label": {"en": "Enrolled in classes 9 and 10", "te": "9, 10 తరగతుల్లో చేరినవారు"},
      "period": {"en": "2023-24, gross enrolment ratio", "te": "2023-24, స్థూల నమోదు నిష్పత్తి"}}, {c: r[2] for c, r in school.items()}),
    ({"key": "s_school_11_12", "group": "learning", "unit": "%", "as_of": "2024-03-31", "better": "high", "format": "0.0", "label": {"en": "Enrolled in classes 11 and 12", "te": "11, 12 తరగతుల్లో చేరినవారు"},
      "period": {"en": "2023-24, gross enrolment ratio", "te": "2023-24, స్థూల నమోదు నిష్పత్తి"}}, {c: r[5] for c, r in school.items()}),
    ({"key": "s_roads", "group": "services", "unit": "km/100 km2", "as_of": "2019-03-31", "better": "none", "format": "0", "label": {"en": "All roads, length per 100 square kilometres", "te": "100 చ.కి.మీ.కు అన్ని రోడ్ల పొడవు"},
      "period": {"en": "31 March 2019, count of the Government of India", "te": "31 మార్చి 2019, కేంద్ర ప్రభుత్వ లెక్క"},
      "note": {"en": "Village, town and project roads count too. A state's own count can be smaller.", "te": "గ్రామ, పట్టణ, ప్రాజెక్టు రోడ్లు కూడా కలిపి. రాష్ట్రం సొంత లెక్క ఇంతకంటే తక్కువగా ఉండవచ్చు."}},
     {c: r[0] for c, r in road.items() if c != 1}),  # printed for Jammu and Kashmir with Ladakh
    ({"key": "s_power", "group": "services", "unit": "kWh", "as_of": "2023-03-31", "better": "none", "format": "0", "label": {"en": "Electricity used per person and year", "te": "తలసరి వార్షిక విద్యుత్ వినియోగం"},
      "period": {"en": "2022-23", "te": "2022-23"},
      "note": {"en": "All use divided by all people: factories and farm pumps count too.", "te": "మొత్తం వినియోగాన్ని జనాభాతో భాగించినది: ఫ్యాక్టరీలు, వ్యవసాయ పంపులు కూడా కలిపి."}}, use),
]
# Only Andhra Pradesh: Socio Economic Survey 2024-25, annexure 3.4, printed page 352 (PDF page 357): 224,343 + 24,072 + 1,003 = 249,418 crore.
METRICS.append(({"key": "state_spending", "group": "money", "unit": "crore INR", "as_of": "2025-03-31", "better": "none", "format": "0", "source": "src:ap-ses-2024-25", "scope": None,
                 "label": {"en": "Spending of the state government in one year", "te": "రాష్ట్ర ప్రభుత్వం ఒక ఏడాదిలో చేసే ఖర్చు"},
                 "period": {"en": "2024-25, revised estimate, without repayment of debt", "te": "2024-25, సవరించిన అంచనా, అప్పుల తిరిగి చెల్లింపు కాకుండా"}}, {28: 224343 + 24072 + 1003}))
GER = {"en": "Pupils of any age compared with all children of that age. Older and younger pupils count too, so it can be above 100 %.", "te": "ఆ తరగతుల్లో ఉన్న అన్ని వయసుల విద్యార్థుల సంఖ్యను, ఆ వయసు పిల్లలందరి సంఖ్యతో పోల్చినది. వయసు ఎక్కువ లేదా తక్కువ ఉన్న విద్యార్థులు కూడా లెక్కలోకి వస్తారు, అందుకే ఇది 100% దాటవచ్చు."}
ids = [u["id"] for u in units]
for m, v in METRICS:
    if m["key"].startswith("s_school"):
        m["note"] = GER
    print(m["key"], sum(int(u[2:]) in v for u in ids), "of", len(ids), "| all India", v.get(0), "| Andhra", v[28], "| missing", [u for u in ids if int(u[2:]) not in v][:5])
out = {"metrics": [{k: x for k, x in (B | m).items() if x is not None} for m, _ in METRICS], "matrix": {"state": {"units": ids, "values": [[v.get(int(u[2:])) for _, v in METRICS] for u in ids]}}}
(DST / "states.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), "utf-8")
f = DST / "index.json"
f.write_text(json.dumps(sorted({*json.loads(f.read_text("utf-8")), "states.json"}), separators=(",", ":")), "utf-8")
