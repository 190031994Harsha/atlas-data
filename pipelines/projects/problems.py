"""Problems of places (out/problems/index.json), clearance proposals by district (out/problems/clearances.json).

python pipelines/projects/problems.py [FOLDER_OF_PARIVESH_MIRROR]
python pipelines/projects/problems.py --sources     adds the pages read on 31 December 2026 to sources.csv (only lines that are missing)
The level of an entry follows the one rule of its kind (table RULES): rates or official classes, never a bare count that any large area reaches.
"""
import csv, glob, hashlib, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).parent))
import rules
from build import CODE, POS

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "out/problems"
SES, ABS, NH, SEA = "src:ap-ses-2024-25", "src:des-abstract-2024", "src:nhai-2026-12", "src:des-crops-2025"


# One rule for each kind. The app shows it under "Why this level".
RULES = {
    "roads": ("By road deaths a year for every 100,000 people: 3 = 20 or more, 2 = 10 to under 20, 1 = fewer. Accident spots, stretches and places without a road, without a count of deaths, are 1",
              "ఏడాదికి ప్రతి లక్ష మందికి రోడ్డు ప్రమాద మరణాలను బట్టి: 20 లేదా ఎక్కువ ఉంటే 3, 10 నుంచి 20 లోపు ఉంటే 2, అంతకంటే తక్కువైతే 1. మరణాల లెక్క లేని ప్రమాద స్థలాలకు, రోడ్డు లేని ఊళ్లకు 1"),
    "groundwater": ("By the official class of the whole area, which is the share of the yearly supply that is pumped: 3 = over-exploited (more than 100%), 2 = critical or semi-critical (above 70% to 100%), 1 = safe (70% or less) with over-used places inside it",
                    "మొత్తం ప్రాంతానికి అధికారిక వర్గాన్ని బట్టి (ఏడాదికి లభించే నీటిలో తోడే వాటా): 100% కంటే ఎక్కువైతే 3, 70% దాటి 100% వరకు (సెమీ క్రిటికల్, క్రిటికల్) ఉంటే 2, 70% లేదా తక్కువే అయినా లోపల అధికంగా తోడే చోట్లు ఉంటే 1"),
    "drought": ("By the share of the state's mandals that the state declared drought-hit in one season: 3 = a quarter or more, 2 = 5% to under 25%, 1 = less. In a single district: the same limits for the share of its own mandals. A shortage of drinking water or fodder, or families leaving: the same limits for the share of the 28 districts that the source names. Low reservoirs: the same limits for the water missing against the ten-year average",
                "ఒక సీజన్‌లో ప్రభుత్వం కరువు మండలాలుగా ప్రకటించిన మండలాల వాటాను బట్టి: రాష్ట్ర మండలాల్లో 25% లేదా ఎక్కువైతే 3, 5% నుంచి 25% లోపు అయితే 2, అంతకంటే తక్కువైతే 1. ఒక్కో జిల్లాకు: ఆ జిల్లా మండలాల వాటాకు ఇవే పరిమితులు. తాగునీరు, పశుగ్రాసం కొరతకు, వలసలకు: 28 జిల్లాల్లో ఆధారం పేర్కొన్న జిల్లాల వాటాకు ఇవే పరిమితులు. జలాశయాలకు: పదేళ్ల సగటు కంటే తగ్గిన నీటి వాటాకు ఇవే పరిమితులు"),
    "heat": ("By the highest temperature measured in the season: 3 = 47 °C or more, 2 = 45 °C to under 47 °C, 1 = lower",
             "ఆ సీజన్‌లో నమోదైన అత్యధిక ఉష్ణోగ్రతను బట్టి: 47 డిగ్రీలు లేదా ఎక్కువైతే 3, 45 నుంచి 47 డిగ్రీల లోపు అయితే 2, అంతకంటే తక్కువైతే 1"),
    "erosion": ("By the share of the area's coast that lost land: 3 = half or more, 2 = a quarter to under half, 1 = less. For a single village or beach the share of its district counts",
                "ఆ ప్రాంత తీరంలో కోతకు గురైన వాటాను బట్టి: సగం లేదా ఎక్కువైతే 3, పావు వంతు నుంచి సగం లోపు అయితే 2, తక్కువైతే 1. ఒక్కో గ్రామానికి లేదా బీచ్‌కు దాని జిల్లా వాటాను తీసుకుంటాం"),
    "flood": ("By the loss that the source counts: 3 = deaths, 2 = damage across the state or in more than one district, no deaths counted, 1 = damage in one district only",
              "ఆధారంలో లెక్కించిన నష్టాన్ని బట్టి: మరణాలు ఉంటే 3, మరణాల లెక్క లేకుండా రాష్ట్రవ్యాప్తంగా లేదా ఒకటి కంటే ఎక్కువ జిల్లాల్లో నష్టం ఉంటే 2, ఒకే జిల్లాలో నష్టం ఉంటే 1"),
    "cyclone": ("By the loss that the source counts: 3 = deaths, 2 = damage across the state or in more than one district, no deaths counted, 1 = damage in one district only",
                "ఆధారంలో లెక్కించిన నష్టాన్ని బట్టి: మరణాలు ఉంటే 3, మరణాల లెక్క లేకుండా రాష్ట్రవ్యాప్తంగా లేదా ఒకటి కంటే ఎక్కువ జిల్లాల్లో నష్టం ఉంటే 2, ఒకే జిల్లాలో నష్టం ఉంటే 1"),
    "air": ("By the yearly mean of dust (PM10) against the national limit of 60 µg/m³: 3 = twice the limit or more, 2 = above the limit, 1 = within the limit",
            "గాలిలో ధూళి (PM10) వార్షిక సగటును జాతీయ పరిమితి 60 µg/m³తో పోల్చి: పరిమితికి రెట్టింపు లేదా ఎక్కువైతే 3, పరిమితి దాటితే 2, లోపలే ఉంటే 1"),
    "prices": ("By the market price against the support, reference or earlier price named in the source: 3 = under half of it, 2 = below it, 1 = at or above it, or no such price in the source",
               "ఆధారంలో ఇచ్చిన మద్దతు ధర, ప్రామాణిక ధర లేదా అంతకుముందు ధరతో మార్కెట్ ధరను పోల్చి: సగం కంటే తక్కువైతే 3, దానికంటే తక్కువైతే 2, సమానం లేదా ఎక్కువైతే 1; ఆధారంలో అలాంటి ధర లేకపోతే కూడా 1"),
    "waste": ("By the share of the approved waste plants that do not stand yet: 3 = three quarters or more, 2 = a quarter to under three quarters, 1 = less",
              "ఆమోదించిన వ్యర్థాల ప్లాంట్లలో ఇంకా ఏర్పాటు కాని వాటి వాటాను బట్టి: ముప్పావు వంతు లేదా ఎక్కువైతే 3, పావు వంతు నుంచి ముప్పావు లోపు అయితే 2, తక్కువైతే 1"),
    "health": ("By the share of the people tested who have the condition: 3 = 40% or more, 2 = 20% to under 40%, 1 = less. An outbreak or injuries without such a share: 2 if deaths are counted, otherwise 1",
               "పరీక్షించిన వారిలో ఆ సమస్య ఉన్నవారి వాటాను బట్టి: 40% లేదా ఎక్కువైతే 3, 20% నుంచి 40% లోపు అయితే 2, తక్కువైతే 1. ఇలాంటి వాటా లేని వ్యాధి వ్యాప్తికి, గాయాలకు: మరణాల లెక్క ఉంటే 2, లేకపోతే 1"),
    "land": ("By what is still open for the people on the land: 3 = families who have to move still wait for a new home or payment, 2 = a court or a committee still has to decide claims or borders, 1 = land or payments are late or missing",
             "ఆ భూమిపై ఉన్నవారికి ఇంకా ఏది తేలలేదో దాన్ని బట్టి: ఊరు వదలాల్సిన కుటుంబాలు కొత్త ఇల్లు లేదా పరిహారం కోసం ఇంకా ఎదురుచూస్తుంటే 3; హక్కులు లేదా హద్దులను కోర్టు లేదా కమిటీ ఇంకా తేల్చాల్సి ఉంటే 2; భూమి లేదా చెల్లింపులు ఆలస్యమైతే లేదా అందకపోతే 1"),
    "power": ("By the share that is missing, of the hours of a day or of the money that the electricity companies need in a year: 3 = a quarter or more, 2 = 10% to under a quarter, 1 = less",
              "రోజులో విద్యుత్ లేని గంటల వాటా, లేదా విద్యుత్ సంస్థలకు ఏడాదికి కావలసిన డబ్బులో తక్కువ పడే వాటాను బట్టి: పావు వంతు లేదా ఎక్కువైతే 3, 10% నుంచి పావు వంతు లోపు అయితే 2, అంతకంటే తక్కువైతే 1"),
    "other": ("By the harm that the source counts: 3 = deaths, 2 = harm or loss counted across the state or in more than one district, no deaths, 1 = one place or district only, or no count of the harm",
              "ఆధారంలో లెక్కించిన నష్టాన్ని బట్టి: మరణాలు ఉంటే 3; మరణాలు లేకుండా రాష్ట్రవ్యాప్తంగా లేదా ఒకటి కంటే ఎక్కువ జిల్లాల్లో నష్టం లెక్కిస్తే 2; ఒకే చోట లేదా ఒకే జిల్లాలో అయితే, లేదా నష్టం లెక్క లేకపోతే 1"),
    # Not a kind: the one rule for the status. Table WHY applies it to every entry.
    "status": ("Open: the newest paper that we opened still shows the harm, and help is at most promised or planned. Easing: only if a paper names repair or relief that has begun and is not finished. Solved: only if a paper says that the harm is gone or everything is done. Not known today: a storm, season, sale or outbreak that lies months back and of which no paper that we opened tells the end; then we only say up to when our papers speak",
               "కొనసాగుతోంది: మేము చూసిన తాజా పత్రంలో నష్టం ఇంకా కనిపిస్తోంది; సాయం హామీ లేదా ప్రణాళిక దశలోనే ఉంది. తగ్గుతోంది: మరమ్మతులు లేదా సాయం మొదలయ్యాయని, ఇంకా పూర్తి కాలేదని పత్రం చెబితేనే. పరిష్కారమైంది: నష్టం తొలగిందని లేదా పనులన్నీ పూర్తయ్యాయని పత్రం చెబితేనే. ఇప్పటి స్థితి తెలియదు: తుఫాను, సీజన్, అమ్మకాలు లేదా వ్యాధి వ్యాప్తి జరిగి నెలలు గడిచాయి, ఎలా ముగిసిందో మేము చూసిన పత్రాల్లో లేదు; మా పత్రాలు ఏ తేదీ వరకు ఉన్నాయో మాత్రమే చెబుతాం"),
}


def span(en, te=None):
    """The time an entry speaks of. That it is the newest figure found by us is said once by the app, above the list."""
    return {"en": en, "te": te or en}


def f(key, value, unit, as_of, src=SES, kind="official", note=None, method=None):
    note = {"en": note} if isinstance(note, str) else {"en": note[0], "te": note[1]} if note else None
    return {"key": key, "value": value, "unit": unit, "as_of": as_of, "kind": kind, "source": src, **({"note": note} if note else {}), **({"method": method} if method else {})}


def en_ends(why):
    """An entry without a known end must say up to when the papers speak."""
    return why.startswith("Our paper")


def x(id_, kind, en, te, area, level, since, period, facts, text, te_text, **k):
    rule, rule_te = RULES[kind]
    status, why, why_te, *more = WHY[id_]
    assert status in ("open", "easing", "solved", "unclear") and (status == "unclear") == en_ends(why), id_
    k["extra"] = [*k.get("extra", []), *(page(*m) for m in more)]
    return {"id": f"x:{id_}", "kind": kind, "name": {"en": en, "te": te}, "area": area, "level": level, "rule": rule, "rule_te": rule_te, "since": since, "status": status, "why": {"en": why, "te": why_te}, "status_rule": dict(zip(("en", "te"), RULES["status"])), "period": period, "facts": facts,
            "text": {"en": text, "te": te_text}, "sources": sorted({q["source"] for q in facts} | set(k.pop("extra", []))), **k}


def press(key, value, unit, as_of, src, note=None):
    """A figure from a page opened on 23 December 2026 and confirmed by the second reader (data/opened_2026-12-23.json)."""
    return f(key, value, unit, as_of, "src:" + src, "reported", note)


# Pages read on 31 December 2026. Value, unit, date and source of a figure come from this file and are never typed again here.
READ = {e.get("id") or "x:" + e["slug"]: e for e in json.loads((Path(__file__).parent / "data/read_2026-12-31_problems.json").read_text("utf-8"))["entries"]}
# Pages opened from India on 31 December 2026: slug -> entry. `second_reader.doubts` and `unsettled` are not shown.
LATER = {e["slug"]: e for e in json.loads((Path(__file__).parent / "data/opened_2026-12-31.json").read_text("utf-8"))["entries"]}
DOUBT = {("road-deaths-andhra-pradesh", 2), ("ap-infant-deaths-2024", 1)}  # places of the facts that the second reader doubts
MANDALS = {u["id"]: u for u in json.loads((ROOT / "out/units/mandals.json").read_text("utf-8"))["units"]}
with (ROOT / "sources.csv").open(encoding="utf-8", newline="") as _f:
    KNOWN = {r["url"].replace("/amp/", "/"): r["id"] for r in csv.DictReader(_f)}
NEW = {}  # lines for sources.csv
USED = set()  # entries of 31 December that a problem uses
MONTH = "January February March April May June July August September October November December".split()


def nice(d):
    p = d.split("-")
    return " ".join(t for t in (str(int(p[2])) if len(p) > 2 else "", MONTH[int(p[1]) - 1] if len(p) > 1 else "", p[0]) if t)


def page(entry, url):
    """Id of a page: the one it has in sources.csv, or a new one of the same form as in opened.py."""
    if url.replace("/amp/", "/") in KNOWN:
        return KNOWN[url.replace("/amp/", "/")]
    s = next(q for q in (READ.get(entry) or LATER[entry])["sources"] if q["url"] == url)
    host = re.sub(r"^(www|m|en)\.", "", urlsplit(url).netloc)
    id_ = f"src:o-{re.sub('[^a-z0-9]+', '-', host.lower()).strip('-')}-{hashlib.md5(url.encode()).hexdigest()[:6]}"
    NEW[id_] = [id_, ", ".join(t for t in (s["publisher"], nice(s["date"]) if s.get("date") else "") if t), s["publisher"], url, "link only", "Page opened on 31 December 2026; own words, single figures with a link", "2026-12-31", "figures"]
    return id_


def got(entry, key, name=None, note=True):
    """One figure of the file. The note is the text of the reader, or an own one."""
    q = next(q for q in READ[entry]["facts"] if q["key"] == key)
    kind = next((z["type"] for z in READ[entry]["sources"] if z["url"] == q["source_url"]), "press")
    text = (q["text"].rstrip("."), q["text_te"].rstrip(".")) if note is True else note or None
    return f(name or key, q["value"], q["unit"], q["as_of"], page(entry, q["source_url"]), "official" if kind == "official" else "reported", text)


def o(slug, place, key, note=None, unit=None, kind=None, value=None):
    """One figure of data/opened_2026-12-31.json by its place in the list; value, date and source are never typed here. A figure from one press page is `reported`."""
    assert (slug, place) not in DOUBT, (slug, place)
    q = LATER[slug]["facts"][place]
    USED.add(slug)
    type_ = next((z["type"] for z in LATER[slug]["sources"] if z["url"] == q["source_url"]), "press")
    as_of = f"20{q['as_of'][5:]}-03" if re.fullmatch(r"20\d\d-\d\d", q["as_of"]) and int(q["as_of"][5:]) > 12 else q["as_of"]  # the year 2025-26 ends in March 2026
    return f(key, q["value"] if value is None else value(q["value"]), unit or {"percent": "%"}.get(q["unit"], q["unit"]), as_of, page(slug, q["source_url"]), kind or ("official" if type_ == "official" else "reported"), note)


def view(entry, key, value, unit, as_of, number, note):
    """A figure that stands only in one of the two views of a disagreement."""
    v = READ[entry]["disagree"][0]["views"][number]
    return f(key, value, unit, as_of, page(entry, v["source_url"]), "reported", note)


NAMES = {"Anantapur": "Anantapuramu", "Ananthapuramu": "Anantapuramu", "SPSR Nellore": "S.P.S.R. Nellore", "Sri Satya Sai": "Sri Sathya Sai"}
def codes(entry):
    return [CODE[NAMES.get(d, d)] for d in READ[entry]["districts"]]


def mandals_of(district, *names):
    """Codes of all mandals of a district, or of the named ones; every name has to fit exactly one."""
    here = {u["name"]["en"]: i for i, u in MANDALS.items() if u["parent"] == CODE[district]}
    return [here[n] for n in names] if names else list(here.values())


# Drought by district: "Kurnool: 21 of 27 mandals declared", "Palnadu: all 28 mandals declared". 21 districts, 412 mandals.
DROUGHT = {}
for _q in LATER["drought-kharif-2026"]["facts"]:
    if _m := re.match(r"([^:]+): (?:\d+ of|all) (\d+) mandals declared", _q["text"]):
        _d = NAMES.get(_m[1], _m[1])
        assert len(mandals_of(_d)) == int(_m[2]), _d
        DROUGHT[_d] = _q["value"]
assert len(DROUGHT) == 21 and sum(DROUGHT.values()) == 412
# Rain from 1 June to 31 October 2026 by district: (against normal in %, fallen in mm, normal in mm)
RAIN = {}
for _q in LATER["ap-rain-june-october-2026-by-district"]["facts"]:
    _m = re.match(r"([^:]+): ([\d.,]+) mm of rain fell, ([\d.,]+) mm is normal", _q["text"])
    RAIN[NAMES.get(_m[1], _m[1])] = (_q["value"], *(float(v.replace(",", "")) for v in _m.group(2, 3)))
assert len({CODE[d] for d in RAIN}) == 28 and all(abs((a / b - 1) * 100 - v) < 0.11 for v, a, b in RAIN.values())


HANS = "https://www.thehansindia.com/"
PROMISE = ("x:drought-2026", HANS + "top-stories/andhra-input-subsidy-crop-insurance-for-farmers-affected-by-natural-disasters-1156897")
LIST = ("easing", "On the list of works under way of 1 December 2026", "2026 డిసెంబర్ 1 నాటి ‘జరుగుతున్న పనుల’ జాబితాలో ఉంది")
# Status of every entry by RULES["status"], and why (for `unclear`: up to when our papers speak, and what the last one says), in a few words from the papers of the entry. After the texts: pages that only this reason needs.
WHY = {
    "road-deaths": ("open", "7,119 deaths counted from 1 January to 12 December 2026", "2026 జనవరి 1 నుంచి డిసెంబర్ 12 వరకు 7,119 మరణాలు"),
    "accident-stretches": ("open", "On the list of August 2026", "2026 ఆగస్టు జాబితాలో ఉన్నాయి"),
    "groundwater": ("open", "More than half of the borewells drilled in October and November 2026 gave no water", "2026 అక్టోబర్, నవంబర్‌లో వేసిన బోర్లలో సగానికి పైగా నీరు పడలేదు"),
    "drought-2026": ("open", "Payments to farmers were still a promise on 28 December 2026", "రైతులకు సాయం 2026 డిసెంబర్ 28 నాటికి హామీ దశలోనే ఉంది"),
    "coast-erosion": ("open", "Land was still being lost in the last survey, up to 2022", "2022 వరకు జరిగిన చివరి సర్వేలోనూ కోత కనిపించింది"),
    "uppada-erosion": ("open", "Clearances for the sea wall were pending in December 2026", "రక్షణ గోడ అనుమతులు 2026 డిసెంబర్ నాటికి రాలేదు"),
    "cyclone-arnab": ("easing", "The storm is past; repairs and relief were under way on 31 October; on 28 December 2026 payments were promised for the crop losses of the whole season", "తుఫాను దాటిపోయింది; అక్టోబర్ 31న మరమ్మతులు, సహాయం కొనసాగుతున్నాయి; సీజన్ మొత్తం పంట నష్టాలకు సాయం అందిస్తామని 2026 డిసెంబర్ 28న హామీ", PROMISE),
    "cyclone-murasu": ("easing", "The storm is past; repairs were under way on 6 November; on 28 December 2026 payments were promised for the crop losses of the whole season", "తుఫాను దాటిపోయింది; నవంబర్ 6న మరమ్మతులు జరుగుతున్నాయి; సీజన్ మొత్తం పంట నష్టాలకు సాయం అందిస్తామని 2026 డిసెంబర్ 28న హామీ", PROMISE),
    "cyclone-montha": ("unclear", "Our papers end on 13 March 2026: aid of the Centre approved", "మా పత్రాలు 2026 మార్చి 13 వరకే: కేంద్ర సాయానికి ఆమోదం"),
    "vijayawada-floods-2024": ("easing", "The flood is past and the breaches are closed; in mid-2025 lasting protection was said to need three to four more years", "వరద తగ్గింది, గండ్లు పూడ్చారు; శాశ్వత రక్షణకు ఇంకా మూడు నాలుగేళ్లు పడుతుందని 2025 మధ్యలో చెప్పారు"),
    "air-visakhapatnam": ("open", "All 10 stations above the limit up to September 2026", "2026 సెప్టెంబర్ వరకు మొత్తం 10 కేంద్రాల్లోనూ పరిమితి దాటింది"),
    "uddanam-kidney-disease": ("open", "The study was still running in September 2026; for 399 people the cause is unknown", "2026 సెప్టెంబర్‌లో అధ్యయనం ఇంకా జరుగుతోంది; 399 మందికి కారణం తెలియదు"),
    "mango-prices-2026": ("unclear", "Our papers end on 4 July 2026: payment for part of the price gap approved", "మా పత్రాలు 2026 జూలై 4 వరకే: ధర తేడాలో కొంత చెల్లింపునకు ఆమోదం"),
    "chilli-prices-2026": ("open", "On 23 December 2026 the price lay below that of early November", "2026 డిసెంబర్ 23న ధర నవంబర్ ఆరంభం కంటే తక్కువగా ఉంది"),
    "groundwater-over-used": ("open", "In the highest class on the list of 2025", "2025 జాబితాలో అత్యధిక వినియోగ వర్గంలో ఉన్నాయి"),
    "low-reservoirs-2026": ("open", "On 24 December 2026 less than a quarter of the usable storage was filled", "2026 డిసెంబర్ 24న వాడుకోగల నిల్వ సామర్థ్యంలో పావు వంతు కూడా నిండలేదు"),
    "migration-kurnool-2026": ("open", "On 18 December 2026 more families were getting ready to go", "2026 డిసెంబర్ 18న మరిన్ని కుటుంబాలు వెళ్లేందుకు సిద్ధమవుతున్నాయి"),
    "polavaram-resettlement": ("easing", "Colonies are being built; in December 2026 14 of the first group were unfinished", "కాలనీల నిర్మాణం జరుగుతోంది; 2026 డిసెంబర్‌లో మొదటి విడతలో 14 పూర్తి కాలేదు"),
    "bhogapuram-land": ("open", "The next hearing of the High Court is on 28 January 2027", "హైకోర్టులో తదుపరి విచారణ 2027 జనవరి 28న"),
    "amaravati-village-land": ("open", "713 claims are to be checked again, by orders reported on 28 December 2026", "713 దరఖాస్తులను మళ్లీ పరిశీలించాలని ఉత్తర్వులు; 2026 డిసెంబర్ 28 నాటి కథనం"),
    "kolleru-boundary": ("open", "In October 2026 the committee still had to examine the proposal", "2026 అక్టోబర్ నాటికి కమిటీ ప్రతిపాదనను ఇంకా పరిశీలించాల్సి ఉంది"),
    "industrial-land": ("open", "In December 2026 about 28% of the land was secured", "2026 డిసెంబర్ నాటికి సుమారు 28% భూమే చేతికి వచ్చింది"),
    "krishna-water-share": ("open", "The tribunal was still hearing both states on 18 December 2026", "2026 డిసెంబర్ 18న ట్రిబ్యునల్‌లో వాదనలు ఇంకా కొనసాగుతున్నాయి"),
    "lift-irrigation-idle": ("open", "Repair was approved on 24 December 2026, without a date for the work", "2026 డిసెంబర్ 24న మరమ్మతులకు ఆమోదం; పనుల తేదీ చెప్పలేదు"),
    "visakhapatnam-water": ("open", "In December 2026 the supply was still below the need", "2026 డిసెంబర్‌లో సరఫరా అవసరం కంటే తక్కువగానే ఉంది"),
    "online-fraud": ("open", "₹687 crore lost in 2026, by the police report of December", "పోలీసుల డిసెంబర్ నివేదిక ప్రకారం 2026లో ₹687 కోట్ల నష్టం"),
    "single-teacher-schools": ("open", "16,357 such schools in 2025-26", "2025-26లో ఇలాంటి బడులు 16,357"),
    "kuppam-elephants-2026": ("open", "In December 2026 the fence and more trackers were still a plan", "2026 డిసెంబర్‌లో కంచె, అదనపు ట్రాకర్లు ఇంకా ప్రణాళిక దశలోనే ఉన్నాయి"),
    "steel-plant-accident-2026": ("easing", "Aid was paid by mid-December 2026; 8 of 10 families had a job", "2026 డిసెంబర్ మధ్య నాటికి సాయం అందింది; 10 కుటుంబాల్లో 8కి ఉద్యోగం"),
    "sri-city-boiler-2026": ("unclear", "Our papers end on 4 October 2026: the cause was still being examined", "మా పత్రాలు 2026 అక్టోబర్ 4 వరకే: అప్పటికి కారణంపై పరిశీలన జరుగుతోంది"),
    "muddanur-factory-fire-2026": ("open", "On 30 December 2026 smoke lay over nearby villages; nothing newer was opened", "2026 డిసెంబర్ 30న చుట్టుపక్కల గ్రామాల్లో పొగ; అంతకంటే కొత్త వార్త చూడలేదు"),
    "power-company-losses": ("open", "For 2027-28 the companies expect a gap of ₹16,977.75 crore", "2027-28లో ₹16,977.75 కోట్లు తక్కువ పడతాయని సంస్థల అంచనా"),
    "power-cuts-2026": ("unclear", "Our paper ends on 10 September 2026", "మా పత్రం 2026 సెప్టెంబర్ 10 వరకే"),
    "tribal-roads": ("easing", "The second phase of the works began in October 2026", "రెండో దశ పనులు 2026 అక్టోబర్‌లో మొదలయ్యాయి"),
    "visakhapatnam-coast": ("open", "In May 2026 the protection was approved; no date of the work order was found", "2026 మే నాటికి రక్షణ పనులకు ఆమోదం వచ్చింది; పని ఉత్తర్వు తేదీ దొరకలేదు"),
    "dog-bites": ("unclear", "Our paper ends on 14 April 2026", "మా పత్రం 2026 ఏప్రిల్ 14 వరకే"),
    "maize-prices-2026": ("unclear", "Our paper ends on 27 April 2026", "మా పత్రం 2026 ఏప్రిల్ 27 వరకే"),
    "cotton-prices-2026": ("unclear", "Our paper ends on 23 October 2026: buying at the support price was being prepared", "మా పత్రం 2026 అక్టోబర్ 23 వరకే: అప్పటికి మద్దతు ధరకు కొనుగోళ్ల ఏర్పాట్లు జరుగుతున్నాయి"),
    "tobacco-prices-2026": ("open", "On 28 December 2026 some growers still had unsold leaf", "2026 డిసెంబర్ 28 నాటికి కొందరు రైతుల వద్ద అమ్ముడుపోని పొగాకు ఉంది"),
    "onion-prices-2026": ("open", "Highest price 1,200 rupees per quintal on 16 December 2026", "2026 డిసెంబర్ 16న క్వింటాలుకు గరిష్ఠ ధర 1,200 రూపాయలు"),
    "tomato-prices-2026": ("open", "On 28 December 2026 the price had just fallen", "2026 డిసెంబర్ 28 నాటికి ధర అప్పుడే పడిపోయింది"),
    "heat-2026": ("unclear", "Our papers end on 23 May 2026", "మా పత్రాలు 2026 మే 23 వరకే"),
    "drinking-water-shortage-2026": ("open", "On 23 December 2026 help was still a plan", "2026 డిసెంబర్ 23 నాటికి సాయం ప్రణాళిక దశలోనే ఉంది"),
    "fodder-shortage-2026": ("open", "On 24 December 2026 the collector of Anantapur ordered fodder to be secured for the next six months", "రాబోయే ఆరు నెలలకు పశుగ్రాసం సిద్ధం చేయాలని 2026 డిసెంబర్ 24న అనంతపురం కలెక్టర్ ఆదేశించారు",
                             ("x:fodder-shortage-2026", HANS + "news/cities/anantapur/ensure-fodder-water-for-summer-1155580")),
    "srikakulam-diarrhoea-2026": ("unclear", "Our papers end on 28 February 2026: 111 people were still being treated", "మా పత్రాలు 2026 ఫిబ్రవరి 28 వరకే: అప్పటికి ఇంకా 111 మందికి చికిత్స",
                                  ("x:srikakulam-diarrhoea-2026", "https://www.deccanchronicle.com/southern-states/andhra-pradesh/ram-mohan-promises-aid-to-families-hit-by-diarrhoea-1940145")),
    "malaria-dengue-2026": ("unclear", "Our papers end on 13 September 2026: more malaria cases than a year before", "మా పత్రాలు 2026 సెప్టెంబర్ 13 వరకే: మలేరియా కేసులు గత ఏడాది కంటే ఎక్కువ"),
    "rayalaseema-fruit-prices-2026": ("unclear", "Our papers end on 12 April 2026 for bananas and sweet lime", "అరటి, బత్తాయి ధరలపై మా పత్రాలు 2026 ఏప్రిల్ 12 వరకే"),
    "town-waste": ("easing", "About 60 of 106 plants stood in November 2026", "2026 నవంబర్ నాటికి 106లో సుమారు 60 ప్లాంట్లు ఏర్పాటయ్యాయి"),
    "floods-2024": ("easing", "567 of 1,256 temporary road repairs were done by December 2024", "2024 డిసెంబర్ నాటికి 1,256 తాత్కాలిక రోడ్డు మరమ్మతుల్లో 567 పూర్తి"),
    "cyclone-michaung": ("unclear", "Our paper speaks up to December 2024: 71 of 273 temporary repairs done", "మా పత్రం 2024 డిసెంబర్ వరకే: 273 తాత్కాలిక మరమ్మతుల్లో 71 పూర్తి"),
    "anaemia": ("open", "34.22% in 2024-25, after 33.38% a year before", "2024-25లో 34.22%; అంతకు ముందు ఏడాది 33.38%"),
    **{f"accident-spots-{n}": LIST for n in ("nellore", "nagulauppalapadu", "jonnada", "madiki", "gammon-junction")},
}


SPELLED = {"Kollur": "Kallur", "Nuzvid": "Nuzividu", "Bollapalle": "Bollapalli", "Veldurthi": "Veldurthy", "Pedaaraveedu": "Peddaaraveedu"}  # spelling of the paper -> of our map


def named_mandals(entry):
    """Codes of the mandals that the file names. What does not fit exactly one mandal of its district is printed and left out."""
    units, out, plain = MANDALS.values(), [], lambda t: re.sub("[^a-z0-9]", "", t.lower())
    for g in READ[entry]["mandals"]:
        for n in g["names"]:
            hit = [u["id"] for u in units if u["parent"] == CODE[NAMES.get(g["district"], g["district"])] and plain(u["name"]["en"]) == plain(SPELLED.get(n, n))]
            if len(hit) == 1:
                out.append(hit[0])
            else:
                print("no such mandal in", g["district"] + ":", n)
    return out


def spot(slug, key, en, te, text, te_text, contract, districts=()):
    p = POS[key]
    return x(f"accident-spots-{slug}", "roads", en, te, list(dict.fromkeys([CODE[p["district"]], *(CODE[d] for d in districts)])), 1, None, {"en": "List of contracts of December 2026", "te": "కాంట్రాక్టుల జాబితా, డిసెంబర్ 2026"},
             [f("repair_contract", contract, "crore rupees", "2026-12-01", NH)], text, te_text, at=p["at"])


# Accident-prone stretches by district (districts of 2025), src:dc-stretches-2026-08-14.
STRETCHES = {"East Godavari": 46, "Anakapalli": 33, "S.P.S.R. Nellore": 31, "Srikakulam": 30, "Kakinada": 28, "Krishna": 25, "NTR": 24, "Visakhapatnam": 23, "Eluru": 19, "Guntur": 17, "Vizianagaram": 13, "Prakasam": 12, "Tirupati": 12,
             "Chittoor": 11, "Annamayya": 9, "Kurnool": 8, "West Godavari": 7, "Palnadu": 7, "Konaseema": 6, "Sri Sathya Sai": 6, "Nandyal": 4, "Bapatla": 3, "Anantapuramu": 2, "YSR Kadapa": 2}
assert sum(STRETCHES.values()) + 6 == 384
# Share of the coast that lost land 1990 to 2022, in %: src:dc-coast-2026-07-24, and src:dc-coast-2026-03-09 for Nellore, Konaseema, Prakasam, Tirupati, Bapatla. None published for Anakapalli.
COAST_SHARE = {"Kakinada": 52.99, "West Godavari": 52.54, "Krishna": 42.71, "S.P.S.R. Nellore": 33.3, "Srikakulam": 32.14, "Konaseema": 31.1, "Visakhapatnam": 26.85, "Prakasam": 25.3, "Tirupati": 22, "Bapatla": 20, "Vizianagaram": 3.26}
# The 12 districts with a coast, measured in units/districts.geojson.
COAST = [CODE[d] for d in [*COAST_SHARE, "Anakapalli"]]
# All mandals of the districts where every one is declared, and the 24 names of the second order.
DROUGHT_MANDALS = list(dict.fromkeys([*(m for d, n in DROUGHT.items() if n == len(mandals_of(d)) for m in mandals_of(d)), *named_mandals("x:drought-2026")]))
FRUIT_TIME = span("Spring 2026", "2026 వేసవి ఆరంభం")
P = [
    x("road-deaths", "roads", "Deaths on the roads", "రోడ్డు ప్రమాద మరణాలు", ["s:28"], 2, None, span("2023 to December 2026", "2023 నుంచి డిసెంబర్ 2026 వరకు"),
      [o("road-deaths-andhra-pradesh", 0, "road_deaths_2026", ("1 January to 12 December 2026", "2026 జనవరి 1 నుంచి డిసెంబర్ 12 వరకు"), "people"), o("road-deaths-andhra-pradesh", 1, "road_accidents_2026", ("1 January to 12 December 2026", "2026 జనవరి 1 నుంచి డిసెంబర్ 12 వరకు")),
       press("road_deaths_2026_other", 7529, "people", "2026-12", "southfirst-roads-2026-12-16", ("Another police count, reported in mid-December; the exact period is not given", "డిసెంబర్ మధ్యలో వెల్లడించిన మరో పోలీసు లెక్క; కచ్చితమైన కాలం చెప్పలేదు")),
       press("road_accidents_2026_other", 16724, "accidents", "2026-12", "southfirst-roads-2026-12-16"), o("road-deaths-andhra-pradesh", 4, "highway_share", ("About, up to 12 December 2026", "సుమారు; 2026 డిసెంబర్ 12 వరకు")),
       press("road_deaths_2025", 8123, "people", "2025-12", "dc-police-2025-12-29", ("Police review of the year", "పోలీసుల వార్షిక సమీక్ష")),
       press("road_deaths_2025_other", 6433, "people", "2025-12", "ians-roads-2026-03-26", ("Another official count for the same year", "అదే ఏడాదికి మరో అధికారిక లెక్క")),
       f("road_death_rate", 15.3, "for every 100,000 people", "2023", ABS, "estimated", method="8,137 deaths of 2023 divided by 53.2 million people, a value between the official projections for 2021 (52.849 million) and 2026 (53.740 million)."),
       got("x:road-deaths", "accidents_vijayawada"), f("road_deaths_2023", 8137, "people", "2023", ABS), f("road_accidents_2023", 19949, "accidents", "2023", ABS)],
      "From 1 January to 12 December 2026 the police counted 7,119 deaths in 14,931 road accidents, about 21 a day. Another police count, reported in mid-December without its exact period, has 7,529 deaths in 16,724 accidents. For 2025 there are two official counts, 8,123 and 6,433. In 2023 there were 8,137 deaths. The level uses the rate of 2023.",
      "2026 జనవరి 1 నుంచి డిసెంబర్ 12 వరకు 14,931 రోడ్డు ప్రమాదాల్లో 7,119 మంది మరణించారని పోలీసుల లెక్క; రోజుకు సుమారు 21 మంది. డిసెంబర్ మధ్యలో కచ్చితమైన కాలం చెప్పకుండా వెల్లడించిన మరో లెక్కలో 16,724 ప్రమాదాలు, 7,529 మరణాలు. 2025కు రెండు అధికారిక లెక్కలు ఉన్నాయి: 8,123, 6,433. 2023లో 8,137 మంది మరణించారు. స్థాయిని 2023 రేటు ప్రకారం నిర్ణయించాం.", main="road_deaths_2026", until="2026-12-12"),
    x("accident-stretches", "roads", "Accident-prone stretches of national highways", "జాతీయ రహదారులపై ప్రమాదాలు ఎక్కువగా జరిగే భాగాలు", ["s:28", *(CODE[d] for d in STRETCHES)], 1, "2023", span("August 2026, accidents of 2023 to 2025", "ఆగస్టు 2026; 2023 నుంచి 2025 వరకు జరిగిన ప్రమాదాలు"),
      [press("accident_stretches", 384, "stretches", "2026-08", "dc-stretches-2026-08-14", ("Whole state", "రాష్ట్రం మొత్తం"))],
      "The road ministry lists 384 accident-prone stretches of national highways in the state, by accidents of 2023 to 2025. East Godavari has the most (46). Six of them cross a district border and are counted in no district. The list gives no number of deaths for the state.",
      "2023 నుంచి 2025 వరకు జరిగిన ప్రమాదాల ఆధారంగా, రాష్ట్రంలోని జాతీయ రహదారులపై ప్రమాదాలు ఎక్కువగా జరిగే 384 భాగాలు కేంద్ర రహదారుల మంత్రిత్వ శాఖ జాబితాలో ఉన్నాయి. తూర్పు గోదావరిలో అత్యధికంగా 46 ఉన్నాయి. జిల్లా సరిహద్దు దాటే ఆరు భాగాలను ఏ జిల్లాలోనూ లెక్కించలేదు. రాష్ట్రంలో ఎంత మంది మరణించారో ఆ జాబితాలో లేదు.",
      by={CODE[d]: n for d, n in STRETCHES.items()}),
    # Water level, use of the whole state and borewells; the classes of the mandals stand only in x:groundwater-over-used.
    x("groundwater", "groundwater", "Falling groundwater, dry borewells", "తగ్గుతున్న భూగర్భ జలాలు, నీరు పడని బోర్లు", ["s:28"], 1, None, span("October and November 2026, use of 2024", "2026 అక్టోబర్, నవంబర్; వినియోగం 2024"),
      [got("x:groundwater", "depth_rayalaseema"), got("x:groundwater", "depth_eluru"), got("x:groundwater", "depth_sri_sathya_sai"),
       o("groundwater-fall-2026", 0, "borewells_drilled", ("More than this, October and November 2026, in Kurnool, Nandyal, YSR Kadapa and Annamayya; estimate of the groundwater department", "ఇంతకంటే ఎక్కువ; 2026 అక్టోబర్, నవంబర్‌లో కర్నూలు, నంద్యాల, వైఎస్సార్ కడప, అన్నమయ్య జిల్లాల్లో; భూగర్భ జల శాఖ అంచనా")),
       o("groundwater-fall-2026", 1, "borewells_dry", ("More than this", "ఇంతకంటే ఎక్కువ"), "borewells"),
       f("groundwater_use", 29.8, "% of yearly supply", "2024"), f("villages_over_exploited", 830, "villages", "2024")],
      "At the end of the 2026 monsoon the water stood 14.14 metres deep in Rayalaseema and 8.55 metres in the coastal districts. More than 10,000 borewells were drilled in four districts in October and November 2026; more than half gave no water. In 2024 the whole state used 29.8% of the yearly supply.",
      "2026 వర్షాకాలం చివర భూగర్భ జలాల లోతు రాయలసీమలో 14.14 మీటర్లు, కోస్తా జిల్లాల్లో 8.55 మీటర్లు. 2026 అక్టోబర్, నవంబర్‌లో నాలుగు జిల్లాల్లో 10,000కు పైగా బోర్లు వేశారు; సగానికి పైగా బోర్లలో నీరు పడలేదు. 2024లో రాష్ట్రం మొత్తంగా ఏడాదికి లభించే నీటిలో 29.8% వాడారు.", main="depth_rayalaseema"),
    x("drought-2026", "drought", "Drought mandals, monsoon season 2026", "కరువు మండలాలు, ఖరీఫ్ 2026", ["s:28", *(CODE[d] for d in DROUGHT), *DROUGHT_MANDALS], 3, "2026", span("October to December 2026", "2026 అక్టోబర్ నుంచి డిసెంబర్ వరకు"),
      [press("drought_mandals", 412, "mandals", "2026-11-04", "dc-drought-2026-11-04", ("Of 688 mandals, in 21 districts", "688 మండలాల్లో; 21 జిల్లాల్లో")),
       o("drought-kharif-2026", 0, "drought_mandals_severe", ("Of the 412", "ఆ 412 మండలాల్లో")),
       o("drought-kharif-2026", 35, "rain_shortfall", ("June to November 2026: 615.8 mm fell, 844.3 mm is normal", "2026 జూన్ నుంచి నవంబర్ వరకు 615.8 మి.మీ. కురిసింది; సాధారణం 844.3 మి.మీ."), "% below normal", value=abs), o("drought-kharif-2026", 38, "dry_spell_mandals", ("At least one long dry spell, 7 June to 30 September 2026", "2026 జూన్ 7 నుంచి సెప్టెంబర్ 30 వరకు కనీసం ఒక దీర్ఘ వర్షాభావ కాలం")),
       o("drought-kharif-2026", 32, "crops_damaged", ("Drought only, 20 districts, report of the state for November 2026", "కరువు వల్ల మాత్రమే, 20 జిల్లాల్లో; రాష్ట్ర ప్రభుత్వ 2026 నవంబర్ నివేదిక")), o("drought-kharif-2026", 2, "crops_damaged_other", ("Drought only, reply in the Lok Sabha", "కరువు వల్ల మాత్రమే; లోక్‌సభలో సమాధానం")),
       o("drought-kharif-2026", 5, "crops_damaged_all", ("Drought and two cyclones together, count of the state", "కరువు, రెండు తుఫానులు కలిపి; రాష్ట్ర ప్రభుత్వ లెక్క")),
       o("drought-kharif-2026", 33, "farmers_hit", ("Drought only", "కరువు వల్ల మాత్రమే"), "farmers"), o("drought-kharif-2026", 4, "farmers_hit_all", ("Drought and two cyclones together, 25 districts", "కరువు, రెండు తుఫానులు కలిపి; 25 జిల్లాల్లో"), "farmers"),
       o("drought-kharif-2026", 6, "grain_output", ("A year before 80.67; the report of the state for November gives 73.3, provisional", "అంతకు ముందు ఏడాది 80.67; రాష్ట్ర ప్రభుత్వ నవంబర్ నివేదికలో 73.3 (తాత్కాలికం)")), o("paddy-harvest-2026", 1, "paddy_expected", ("About, estimate of September 2026; before it was 160", "సుమారు; 2026 సెప్టెంబర్ అంచనా; అంతకు ముందు అంచనా 160")),
       o("drought-kharif-2026", 3, "aid_asked", ("Asked of the Centre, not approved", "కేంద్రాన్ని కోరినది; ఆమోదం కాదు")),
       f("drought_mandals_kharif", 103, "mandals", "2023", note=("For comparison: monsoon season of 2023", "పోలిక కోసం: 2023 ఖరీఫ్"))],
      "The state declared 412 of its 688 mandals drought-hit for the monsoon season of 2026, 295 of them severely. From June to November the rain was 27.1% below normal. The harvest of food grains is about 34% smaller than a year before; the sources differ on the tonnes. Two counts of the crop land hit by the drought alone: 8.85 lakh hectares (state) and 12.42 lakh hectares (Lok Sabha). In five districts every mandal is declared; in the others we know only the names of the second order.",
      "2026 ఖరీఫ్‌కు ప్రభుత్వం 688 మండలాల్లో 412 మండలాలను కరువు మండలాలుగా ప్రకటించింది; వీటిలో 295 తీవ్ర కరువు మండలాలు. జూన్ నుంచి నవంబర్ వరకు సాధారణం కంటే 27.1% తక్కువ వర్షం కురిసింది. ఆహార ధాన్యాల దిగుబడి గత ఏడాది కంటే సుమారు 34% తగ్గింది; టన్నుల లెక్కలో ఆధారాల మధ్య తేడా ఉంది. కరువు వల్ల మాత్రమే దెబ్బతిన్న పంట భూమికి రెండు లెక్కలు: 8.85 లక్షల హెక్టార్లు (రాష్ట్రం), 12.42 లక్షల హెక్టార్లు (లోక్‌సభ). ఐదు జిల్లాల్లో అన్ని మండలాలనూ ప్రకటించారు; మిగతా జిల్లాల్లో రెండో ఉత్తర్వులోని పేర్లు మాత్రమే మాకు తెలుసు.",
      main="drought_mandals", unnamed=True, extra=[page("drought-kharif-2026", u) for u in dict.fromkeys(LATER["drought-kharif-2026"]["facts"][i]["source_url"] for i in range(11, 32))], only=[CODE[d] for d in DROUGHT], by={CODE[d]: n for d, n in DROUGHT.items()}, level_by={CODE[d]: 3 if 4 * n >= len(mandals_of(d)) else 2 if 20 * n >= len(mandals_of(d)) else 1 for d, n in DROUGHT.items()}),
    x("coast-erosion", "erosion", "The sea takes land", "సముద్ర కోత", ["s:28", *(CODE[d] for d in COAST_SHARE)], 2, "1990", span("1990 to 2022", "1990 నుంచి 2022 వరకు"),
      [press("coast_eroded_share", 31, "% of the coast", "2022", "dc-coast-2026-03-09", ("Whole state", "రాష్ట్రం మొత్తం")), press("coast_growing_share", 44, "% of the coast", "2022", "dc-coast-2026-03-09"), press("coast_stable_share", 24.9, "% of the coast", "2022", "dc-coast-2026-03-09"),
       press("coast_eroded_kakinada", 52.99, "% of the coast", "2022", "dc-coast-2026-07-24")],
      "From 1990 to 2022 about 31% of the coast lost land, 44% gained land and 24.9% stayed the same. Kakinada (53%) and West Godavari (52.5%) have the highest shares. Two reports of 2026 differ by about one percentage point for some districts. The state's own satellite mapping (1990 to 2021) gives 26%; its check in the field was not finished when the survey of 2024-25 was written.",
      "1990 నుంచి 2022 వరకు దాదాపు 31% తీరం కోతకు గురైంది; 44% తీరంలో భూమి పెరిగింది; 24.9% మారలేదు. కాకినాడ (53%), పశ్చిమ గోదావరి (52.5%) జిల్లాల్లో ఈ వాటా ఎక్కువ. కొన్ని జిల్లాలకు 2026 నాటి రెండు కథనాల్లో దాదాపు ఒక శాతం తేడా ఉంది. రాష్ట్ర ప్రభుత్వ ఉపగ్రహ మ్యాపింగ్ (1990–2021) ప్రకారం ఇది 26%; 2024-25 సర్వే రాసే నాటికి దాని క్షేత్రస్థాయి పరిశీలన పూర్తి కాలేదు.",
      by={CODE[d]: n for d, n in COAST_SHARE.items()}, level_by={CODE[d]: 3 if n >= 50 else 2 if n >= 25 else 1 for d, n in COAST_SHARE.items()}, only=COAST, extra=[SES]),
    x("uppada-erosion", "erosion", "The sea takes land at Uppada", "ఉప్పాడ వద్ద సముద్ర కోత", ["m:4912", CODE["Kakinada"]], 3, None, span("December 2024 to December 2026", "డిసెంబర్ 2024 నుంచి డిసెంబర్ 2026 వరకు"),
      [press("land_lost", 1320, "acres", "2024-12-21", "etv-uppada-2024-12-21", ("Eight villages; the report does not name who made the survey", "ఎనిమిది గ్రామాల్లో; సర్వే ఎవరు చేశారో కథనంలో లేదు")), press("coast_eroded_share", 52.99, "% of the coast", "2022", "dc-coast-2026-07-24", ("Kakinada district", "కాకినాడ జిల్లా")),
       press("sea_wall_length", 9, "km", "2026-12-18", "dc-uppada-2026-12-19", ("Planned", "ప్రణాళికలో ఉంది")), press("sea_wall_cost", 323, "crore rupees", "2026-12-18", "hans-uppada-2026-12-19", ("Estimate", "అంచనా")), got("x:uppada-erosion", "sea_wall_months")],
      "A survey quoted in 2024 puts the land lost to the sea at 1,320 acres in eight villages. A sea wall of 9 km for ₹323 crore is planned. On 18 December 2026 its detailed plan was finished, but clearances of the Centre were pending and building had not begun; work is to start by the end of January 2027 and take 18 months.",
      "2024లో పేర్కొన్న ఒక సర్వే ప్రకారం ఎనిమిది గ్రామాల్లో 1,320 ఎకరాల భూమి సముద్రంలో కలిసిపోయింది. ₹323 కోట్లతో 9 కి.మీ. రక్షణ గోడ కట్టాలని ప్రణాళిక. 2026 డిసెంబర్ 18 నాటికి సమగ్ర నివేదిక సిద్ధమైంది, కేంద్రం అనుమతులు ఇంకా రాలేదు, నిర్మాణం మొదలు కాలేదు; 2027 జనవరి చివరికి పనులు మొదలుపెట్టి 18 నెలల్లో పూర్తి చేయాలి.", main="land_lost", at=[82.3333, 17.0833], extra=[page("uppada-sea-erosion", o("uppada-sea-erosion", 0, "sea_wall_months") and LATER["uppada-sea-erosion"]["facts"][0]["source_url"])]),
    x("cyclone-arnab", "cyclone", "Cyclone Arnab, October 2026", "అర్నాబ్ తుఫాను, అక్టోబర్ 2026", [CODE["Konaseema"], CODE["West Godavari"], "s:28"], 3, "2026-10-28", span("October 2026", "అక్టోబర్ 2026"),
      [press("cyclone_loss", 4764, "crore rupees", "2026-10-31", "air-arnab-2026-10-31", ("Preliminary, 12 districts", "ప్రాథమిక అంచనా; 12 జిల్లాలు")), press("deaths", 9, "people", "2026-10-28", "dc-arnab-2026-10-28", ("Another report says seven", "మరో కథనంలో ఏడుగురు")),
       press("crops_damaged", 224489, "hectares", "2026-10-28", "dc-arnab-2026-10-28", ("First count, 14 districts", "మొదటి లెక్క; 14 జిల్లాలు")), press("crops_damaged_west_godavari", 76176, "hectares", "2026-10-28", "dc-arnab-2026-10-28"),
       o("cyclone-arnab-2026", 1, "villages_hit"), o("cyclone-arnab-2026", 2, "poles_destroyed", unit="poles"), o("cyclone-arnab-2026", 0, "aid_asked", ("Asked of the Centre, not approved", "కేంద్రాన్ని కోరినది; ఆమోదం కాదు"))],
      "The cyclone crossed the coast near Narsapur on 28 October 2026. The preliminary loss is ₹4,764 crore. Reports of the deaths differ between seven and nine. Crops were damaged in 14 districts, most of all in West Godavari.",
      "2026 అక్టోబర్ 28న నరసాపురం దగ్గర తుఫాను తీరం దాటింది. ప్రాథమిక అంచనా ప్రకారం నష్టం ₹4,764 కోట్లు. మరణాల సంఖ్య ఒక కథనంలో ఏడు, మరో దానిలో తొమ్మిది. 14 జిల్లాల్లో పంటలు దెబ్బతిన్నాయి; పశ్చిమ గోదావరిలో అత్యధికం.",
      main="cyclone_loss", district_count=12, at=[81.9, 16.45], extra=["src:pioneer-arnab-2026-10-29"]),
    x("cyclone-murasu", "cyclone", "Cyclone Murasu, November 2026", "మురసు తుఫాను, నవంబర్ 2026", [CODE[d] for d in ("Prakasam", "Bapatla", "Guntur", "Palnadu", "S.P.S.R. Nellore", "NTR", "West Godavari")], 3, "2026-11-03", span("November 2026", "నవంబర్ 2026"),
      [press("cyclone_loss", 1918.55, "crore rupees", "2026-11-06", "tt-murasu-2026-11-06", ("Preliminary", "ప్రాథమిక అంచనా")), press("deaths", 8, "people", "2026-11-06", "tt-murasu-2026-11-06", ("Bapatla 5, Guntur 2, Palnadu 1", "బాపట్ల 5, గుంటూరు 2, పల్నాడు 1")),
       press("crops_damaged", 143122, "hectares", "2026-11-06", "tt-murasu-2026-11-06"), press("houses_damaged", 983, "houses", "2026-11-06", "tt-murasu-2026-11-06"), press("roads_damaged", 760.1, "km", "2026-11-06", "tt-murasu-2026-11-06"),
       got("x:cyclone-murasu", "farmers_hit"), o("cyclone-murasu-2026", 0, "villages_hit", ("Badly hit, first count", "తీవ్రంగా దెబ్బతిన్నవి; మొదటి లెక్క")), got("x:cyclone-murasu", "relief_released")],
      "The cyclone came ashore close to Ongole on 3 November 2026, six days after Cyclone Arnab. Officials counted eight deaths and put the preliminary loss at ₹1,918.55 crore.",
      "అర్నాబ్ తుఫాను వచ్చిన ఆరు రోజులకు, 2026 నవంబర్ 3న ఒంగోలు దగ్గర ఈ తుఫాను తీరం దాటింది. అధికారుల లెక్క ప్రకారం ఎనిమిది మంది మరణించారు; ప్రాథమిక అంచనా ప్రకారం నష్టం ₹1,918.55 కోట్లు.", main="cyclone_loss", at=[80.049, 15.506],
      extra=[page("x:cyclone-murasu", "https://www.deccanchronicle.com/southern-states/andhra-pradesh/union-minister-assures-maximum-aid-for-aps-farmers-hit-by-cyclones-2001848")]),
    x("cyclone-montha", "cyclone", "Cyclone Montha, October 2025", "మొంథా తుఫాను, అక్టోబర్ 2025", ["s:28"], 3, "2025-10", span("October 2025", "అక్టోబర్ 2025"),
      [press("cyclone_loss", 6384, "crore rupees", "2025-11-10", "outlook-montha-2025-11-10", ("Revised estimate of the state", "ప్రభుత్వం సవరించిన అంచనా")), press("deaths", 3, "people", "2025-11-10", "outlook-montha-2025-11-10"),
       press("mandals_hit", 443, "mandals", "2025-11-10", "outlook-montha-2025-11-10", ("In 24 districts", "24 జిల్లాల్లో")), press("central_aid", 341.48, "crore rupees", "2026-03-13", "dc-montha-2026-03-13", ("Together with the floods of 2025", "2025 వరదలతో కలిపి"))],
      "The state put the loss at ₹6,384 crore and the area at 443 mandals in 24 districts. In March 2026 the Centre approved ₹341.48 crore for the floods of 2025 and the cyclone together.",
      "24 జిల్లాల్లోని 443 మండలాల్లో నష్టం జరిగిందని, మొత్తం నష్టం ₹6,384 కోట్లని ప్రభుత్వం అంచనా వేసింది. 2025 వరదలు, తుఫాను రెండింటికీ కలిపి 2026 మార్చిలో కేంద్రం ₹341.48 కోట్లు ఆమోదించింది.", main="cyclone_loss"),
    x("vijayawada-floods-2024", "flood", "Vijayawada floods, September 2024", "విజయవాడ వరదలు, సెప్టెంబర్ 2024", ["t:251746", CODE["NTR"]], 3, "2024-09", span("September 2024, repairs of June 2025", "సెప్టెంబర్ 2024; మరమ్మతులు జూన్ 2025"),
      [press("deaths", 35, "people", "2024-09-09", "siasat-floods-2024-09-09", ("NTR district", "ఎన్టీఆర్ జిల్లా")), got("x:vijayawada-floods-2024", "deaths_state"), press("wall_built", 0.365, "km", "2025-06-30", "hans-budameru-2025-07-01"), press("gates_replaced", 12, "gates", "2025-06-30", "hans-budameru-2025-07-01")],
      "Heavy rain and breaches in the banks of the Budameru stream flooded large parts of the city. 35 people died in NTR district and 45 in the whole state. By mid-2025 a wall of 365 metres closed three breaches and 12 gates were replaced.",
      "భారీ వర్షాలు, బుడమేరు గట్లకు పడిన గండ్ల వల్ల నగరంలో చాలా భాగం నీట మునిగింది. ఎన్టీఆర్ జిల్లాలో 35 మంది, రాష్ట్రం మొత్తం 45 మంది మరణించారు. 2025 మధ్య నాటికి 365 మీటర్ల గోడతో మూడు గండ్లను పూడ్చారు; 12 గేట్లను మార్చారు.", at=[80.6192, 16.5144]),
    x("air-visakhapatnam", "air", "Dust in the air of Visakhapatnam", "విశాఖపట్నం గాలిలో ధూళి", ["t:251719", CODE["Visakhapatnam"]], 2, None, span("2024 to December 2026", "2024 నుంచి 2026 డిసెంబర్ వరకు"),
      [press("pm10_mean", 108.7, "µg/m³", "2024-12", "dc-air-2026-05-29", ("Yearly mean at the station of the municipal corporation; limit 60", "నగరపాలక సంస్థ వద్ద గాలిని కొలిచే కేంద్రంలో వార్షిక సగటు; పరిమితి 60")),
       got("x:air-visakhapatnam", "pm25_mean"),
       press("stations_above_limit", 10, "stations", "2026-09", "hellovizag-air-2026-10-11", ("All 10 stations, October 2025 to September 2026", "మొత్తం 10 కేంద్రాల్లోనూ; అక్టోబర్ 2025 నుంచి సెప్టెంబర్ 2026 వరకు")), press("poor_air_days", 41, "days", "2026-01", "hellovizag-air-2026-10-11", ("Of 60 daily readings in December 2025 and January 2026", "డిసెంబర్ 2025, జనవరి 2026లోని 60 రోజువారీ లెక్కల్లో")),
       o("air-visakhapatnam", 0, "aqi_evening", ("One evening, whole city: moderate on the Indian scale", "ఒక్క సాయంత్రం, నగరం మొత్తం: భారతీయ సూచీలో మధ్యస్థం"), "index points")],
      "All 10 stations had a yearly mean of dust (PM10) above the limit of 60 µg/m³ up to September 2026. In December 2025 and January 2026, 41 of 60 daily readings were poor or very poor.",
      "2026 సెప్టెంబర్ వరకు గాలిని కొలిచే మొత్తం 10 కేంద్రాల్లోనూ ధూళి (PM10) వార్షిక సగటు 60 µg/m³ పరిమితిని దాటింది. 2025 డిసెంబర్, 2026 జనవరిలో 60 రోజువారీ లెక్కల్లో 41 లెక్కలు ‘బాగాలేదు’ లేదా ‘చాలా బాగాలేదు’ స్థాయిలో ఉన్నాయి.", main="pm10_mean", at=[83.29222, 17.69389]),
    x("uddanam-kidney-disease", "health", "Kidney disease in the Uddanam area", "ఉద్దానం ప్రాంతంలో కిడ్నీ వ్యాధి", ["m:4779", CODE["Srikakulam"]], 2, None, span("September 2026, study still running", "సెప్టెంబర్ 2026; అధ్యయనం కొనసాగుతోంది"),
      [press("kidney_share", 24.35, "% of people tested", "2026-09-12", "tnm-uddanam-2026-09-13", ("949 of 3,897 people in four mandals", "నాలుగు మండలాల్లో పరీక్షించిన 3,897 మందిలో 949 మంది")), press("kidney_unknown_cause", 399, "people", "2026-09-12", "tnm-uddanam-2026-09-13", ("Of the 949", "ఆ 949 మందిలో")), got("x:uddanam-kidney-disease", "study_size")],
      "A running study tested 3,897 people in four mandals; 949 of them (24.35%) have kidney disease. For 399 the cause is unknown. Kaviti mandal has the highest share.",
      "ఇంకా జరుగుతున్న అధ్యయనంలో నాలుగు మండలాల్లో 3,897 మందిని పరీక్షించారు; 949 మందికి (24.35%) కిడ్నీ వ్యాధి ఉంది. వారిలో 399 మందికి ఈ వ్యాధి ఎందుకు వచ్చిందో తేలలేదు. కవిటి మండలంలో ఈ వాటా అత్యధికం.", at=[84.6833, 19.0167]),
    x("mango-prices-2026", "prices", "Low prices for Totapuri mangoes", "తోతాపురి మామిడికి తక్కువ ధరలు", [CODE["Chittoor"]], 3, "2026", span("June and July 2026", "జూన్, జూలై 2026"),
      [press("mango_price", 5, "rupees per kg", "2026-06-19", "dc-mango-2026-06-19", ("Lower end of the factories' offer; upper end 6", "ఫ్యాక్టరీలు ఇస్తామన్న ధరల్లో తక్కువది; ఎక్కువది 6")), press("mango_state_payment", 4, "rupees per kg", "2026-06-19", "dc-mango-2026-06-19"), press("mango_reference", 1747, "rupees per quintal", "2026-07-04", "ruralvoice-mango-2026-07-04", ("17.47 rupees per kg", "కిలోకు 17.47 రూపాయలు"))],
      "In June 2026 pulp factories offered 5 to 6 rupees per kg; the reference price of the Centre is 17.47 rupees. The state adds 4 rupees per kg, and the Centre approved a payment for part of the price gap.",
      "2026 జూన్‌లో పల్ప్ ఫ్యాక్టరీలు కిలోకు 5 నుంచి 6 రూపాయలు ఇస్తామన్నాయి; కేంద్రం ప్రామాణిక ధర 17.47 రూపాయలు. రాష్ట్రం కిలోకు 4 రూపాయలు అదనంగా ఇస్తోంది; ధర తేడాలో కొంత భాగం చెల్లించడానికి కేంద్రం ఆమోదించింది."),
    x("chilli-prices-2026", "prices", "Red chilli prices", "ఎండు మిర్చి ధరలు", [CODE["Guntur"]], 2, None, span("November and December 2026", "2026 నవంబర్, డిసెంబర్"),
      [o("chilli-prices-2026", 0, "chilli_price", ("Teja type at the Guntur yard, highest; lowest 17,000", "గుంటూరు యార్డులో తేజ రకం, గరిష్ఠం; కనిష్ఠం 17,000")), o("chilli-prices-2026", 2, "chilli_price_before", ("Teja type, early November 2026", "తేజ రకం, 2026 నవంబర్ ఆరంభం")),
       o("chilli-prices-2026", 5, "chilli_old_stock", ("About, in and around Guntur", "సుమారు; గుంటూరు, పరిసరాల్లో")), press("chilli_area", 1.06, "lakh hectares", "2026-01", "hans-chilli-2026-01-08", ("1.96 a year earlier", "అంతకు ముందు ఏడాది 1.96"))],
      "Around 23 December 2026 the Teja type brought 17,000 to 19,500 rupees per quintal at the Guntur yard, after 22,500 rupees in early November. The reports name missing exports to China and about 20 lakh bags of old stock. The level compares with the price of early November.",
      "2026 డిసెంబర్ 23 ప్రాంతంలో గుంటూరు యార్డులో తేజ రకం క్వింటాలు 17,000 నుంచి 19,500 రూపాయలు పలికింది; నవంబర్ ఆరంభంలో 22,500 రూపాయలు. చైనాకు ఎగుమతులు లేకపోవడం, సుమారు 20 లక్షల బస్తాల పాత నిల్వలు కారణాలని కథనాలు. స్థాయిని నవంబర్ ఆరంభం ధరతో పోల్చి నిర్ణయించాం.", main="chilli_price"),
    x("heat-2026", "heat", "Heat of summer 2026", "2026 వేసవి ఎండలు", ["s:28", CODE["Palnadu"]], 3, "2026-03", span("March to May 2026", "2026 మార్చి నుంచి మే వరకు"),
      [got("x:heat-2026", "highest_temperature"),
       got("x:heat-2026", "suspected_heatstroke_cases", note=("1 March to 19 May 2026", "2026 మార్చి 1 నుంచి మే 19 వరకు")),
       view("x:heat-2026", "heat_deaths_official", 0, "people", "2026-05-19", 0, ("Health department, from 1 March", "ఆరోగ్య శాఖ, మార్చి 1 నుంచి")),
       view("x:heat-2026", "heat_deaths_reported", 21, "people", "2026-05-22", 1, ("One news site, for this one day", "ఒక వార్తా సంస్థ, ఈ ఒక్క రోజుకు"))],
      "In May 2026 the heat reached 48.1 °C at Piduguralla. On deaths there are two views: the health department counted none up to 19 May, a news site reports 21 on 22 May alone. We found no official count for the whole summer.",
      "2026 మేలో పిడుగురాళ్లలో 48.1 డిగ్రీల ఉష్ణోగ్రత నమోదైంది. మరణాలపై రెండు లెక్కలు ఉన్నాయి: మే 19 వరకు మరణాలు లేవని ఆరోగ్య శాఖ తెలిపింది; మే 22న ఒక్క రోజే 21 మంది మరణించారని ఒక వార్తా సంస్థ రాసింది. వేసవి మొత్తానికి అధికారిక లెక్క దొరకలేదు.", main="highest_temperature"),
    x("drinking-water-shortage-2026", "drought", "Drinking water shortage, 2026-27", "తాగునీటి కొరత, 2026-27", ["s:28", CODE["Annamayya"], CODE["Sri Sathya Sai"]], 2, "2026", span("December 2026", "2026 డిసెంబర్"),
      [got("x:drinking-water-shortage-2026", k) for k in ("places_at_risk", "places_annamayya", "places_sri_sathya_sai", "plan_cost")]
      + [o("drinking-water-rayalaseema-2026", 0, "tankers_kurnool", ("About, every day", "సుమారు, రోజూ")), o("drinking-water-rayalaseema-2026", 1, "tankers_kadapa", ("Nearly", "దాదాపు"))],
      "In December 2026 the state counted 5,402 habitations at high risk of running short of drinking water; 2,387 of them are in Annamayya and Sri Sathya Sai districts. It plans to flush and deepen borewells and to bring water from other sources. Kurnool, Kadapa, Rayachoti, Adoni, Nandyal, Guntakal and other towns depended on water tankers in mid-December.",
      "తాగునీటి కొరత ముప్పు ఎక్కువగా ఉన్న 5,402 ఊళ్లు, పల్లెలను 2026 డిసెంబర్‌లో ప్రభుత్వం గుర్తించింది; వీటిలో 2,387 అన్నమయ్య, శ్రీ సత్యసాయి జిల్లాల్లో ఉన్నాయి. బోర్లను శుభ్రం చేసి లోతు పెంచాలని, వేరే వనరుల నుంచి నీరు అందించాలని ప్రణాళిక. డిసెంబర్ మధ్యలో కర్నూలు, కడప, రాయచోటి, ఆదోని, నంద్యాల, గుంతకల్లు తదితర పట్టణాలు నీటి ట్యాంకర్లపై ఆధారపడ్డాయి.", main="places_at_risk",
      by={CODE["Annamayya"]: got("x:drinking-water-shortage-2026", "places_annamayya")["value"], CODE["Sri Sathya Sai"]: got("x:drinking-water-shortage-2026", "places_sri_sathya_sai")["value"]}),
    x("fodder-shortage-2026", "drought", "Fodder shortage in Anantapur, Sri Sathya Sai and Kurnool", "అనంతపురం, శ్రీ సత్యసాయి, కర్నూలు జిల్లాల్లో పశుగ్రాసం కొరత", [*codes("x:fodder-shortage-2026"), CODE["Kurnool"]], 2, "2026", span("November and December 2026", "2026 నవంబర్, డిసెంబర్"),
      [got("x:fodder-shortage-2026", "fodder_shortfall"), o("fodder-shortage-2026", 2, "fodder_shortfall_kurnool", ("Nearly, official estimate", "దాదాపు; అధికారిక అంచనా"), "tonnes"), o("fodder-shortage-2026", 4, "fodder_ordered", ("For Anantapur and Sri Sathya Sai, worth about ₹1 crore", "అనంతపురం, శ్రీ సత్యసాయి జిల్లాలకు; విలువ సుమారు ₹1 కోటి"))],
      "An official review of November 2026 found 11.04 lakh tonnes of fodder missing for 90 days in Anantapur and Sri Sathya Sai; the state ordered 250 tonnes. For Kurnool the official estimate is nearly 35,000 tonnes; farmers bring cattle to the Yemmiganur market to sell them. On 28 December the Chief Minister asked for a fodder plan for the next six months.",
      "అనంతపురం, శ్రీ సత్యసాయి జిల్లాల్లో 90 రోజులకు 11.04 లక్షల టన్నుల పశుగ్రాసం తక్కువగా ఉందని 2026 నవంబర్ అధికారిక సమీక్ష తేల్చింది; ప్రభుత్వం 250 టన్నులకు ఆర్డర్ ఇచ్చింది. కర్నూలు జిల్లాలో దాదాపు 35,000 టన్నుల కొరత అని అధికారిక అంచనా; రైతులు పశువులను అమ్మేందుకు ఎమ్మిగనూరు సంతకు తెస్తున్నారు. రాబోయే ఆరు నెలలకు పశుగ్రాసం ప్రణాళిక సిద్ధం చేయాలని ముఖ్యమంత్రి డిసెంబర్ 28న కోరారు.", main="fodder_shortfall"),
    x("srikakulam-diarrhoea-2026", "health", "Diarrhoea in Srikakulam town, February 2026", "శ్రీకాకుళం పట్టణంలో అతిసారం, 2026 ఫిబ్రవరి", ["t:251700", CODE["Srikakulam"]], 2, "2026-02", span("February 2026", "2026 ఫిబ్రవరి"),
      [got("x:srikakulam-diarrhoea-2026", "cases"), got("x:srikakulam-diarrhoea-2026", "deaths", "deaths", ("Health department", "వైద్య శాఖ")),
       view("x:srikakulam-diarrhoea-2026", "deaths_other", 1, "people", "2026-02-25", 1, ("District Collector: a patient who also had other illnesses", "జిల్లా కలెక్టర్: ఇతర జబ్బులు కూడా ఉన్న రోగి"))],
      READ["x:srikakulam-diarrhoea-2026"]["today_en"], READ["x:srikakulam-diarrhoea-2026"]["today_te"], main="cases"),
    x("malaria-dengue-2026", "health", READ["x:malaria-dengue-2026"]["name_en"], READ["x:malaria-dengue-2026"]["name_te"], ["s:28", *(CODE[d] for d in ("Alluri Sitharama Raju", "Polavaram", "Vizianagaram"))], 1, "2026", span("2026, up to September", "2026 సెప్టెంబర్ వరకు"),
      [got("x:malaria-dengue-2026", "malaria_cases"), got("x:malaria-dengue-2026", "dengue_cases"), got("x:malaria-dengue-2026", "scrub_typhus_cases"), o("malaria-dengue-2026", 4, "food_borne_srikakulam", ("Up to 30 August 2026; 34 a year before", "2026 ఆగస్టు 30 వరకు; గత ఏడాది 34"))],
      READ["x:malaria-dengue-2026"]["today_en"], READ["x:malaria-dengue-2026"]["today_te"], main="malaria_cases", until="2026-08-30"),
    x("rayalaseema-fruit-prices-2026", "prices", "Low prices for bananas and sweet lime in Rayalaseema", "రాయలసీమలో అరటి, బత్తాయికి తక్కువ ధరలు", [CODE[d] for d in ("Kurnool", "Nandyal", "Anantapuramu", "Sri Sathya Sai", "YSR Kadapa", "Annamayya", "Chittoor")], 3, "2026", FRUIT_TIME,
      [got("x:rayalaseema-fruit-prices-2026", k) for k in ("banana_price", "sweet_lime_price")],
      "In spring 2026 bananas fell to ₹3,000 per tonne and sweet lime to ₹15,000 in Rayalaseema. No newer price for them was opened.",
      "2026 వేసవి ఆరంభంలో రాయలసీమలో అరటి ధర టన్నుకు ₹3,000కు, బత్తాయి ధర ₹15,000కు పడిపోయింది. అంతకంటే కొత్త ధర మాకు దొరకలేదు.", main="banana_price"),
    x("town-waste", "waste", "Waste plants of the towns", "పట్టణాల వ్యర్థాల ప్లాంట్లు", ["s:28"], 2, None, span("November 2026", "నవంబర్ 2026"),
      [press("waste_plants_approved", 106, "plants", "2026-11-11", "dc-waste-2026-11-11", ("About 60 of them are set up", "వీటిలో సుమారు 60 ఏర్పాటయ్యాయి")), got("x:town-waste", "waste_processed"), got("x:town-waste", "old_waste_cleared")],
      "106 plants for solid waste are approved; about 60 of them are set up. The figures for old waste differ: 83.91 of 85.90 lakh tonnes cleared (state, September 2025), 114 of 153 lakh tonnes processed (April 2026). In November 2026 the minister said that almost all of about 153 lakh tonnes was cleared.",
      "ఘన వ్యర్థాల కోసం 106 ప్లాంట్లు మంజూరయ్యాయి; వాటిలో సుమారు 60 ఏర్పాటయ్యాయి. పాత వ్యర్థాల లెక్కల్లో తేడా ఉంది: 85.90 లక్షల టన్నుల్లో 83.91 లక్షలు తొలగించారు (రాష్ట్రం, 2025 సెప్టెంబర్); 153 లక్షల టన్నుల్లో 114 లక్షలు శుద్ధి చేశారు (2026 ఏప్రిల్). సుమారు 153 లక్షల టన్నుల్లో దాదాపు మొత్తం తొలగించామని 2026 నవంబర్‌లో మంత్రి చెప్పారు.", main="waste_plants_approved"),
    x("floods-2024", "flood", "Roads damaged by rain and floods, 2024", "2024 వర్షాలు, వరదల్లో దెబ్బతిన్న రోడ్లు", ["s:28"], 2, "2024-07", span("July to September 2024", "జూలై నుంచి సెప్టెంబర్ 2024 వరకు"),
      [f("road_repairs_planned", 1256, "works", "2024-12"), f("road_repairs_done", 567, "works", "2024-12")],
      "Heavy rain and floods from July to September 2024 damaged state highways and culverts. Of 1,256 temporary repair works identified, 567 were complete and 689 in progress when the survey was written. This entry speaks of roads only.",
      "2024 జూలై నుంచి సెప్టెంబర్ వరకు భారీ వర్షాలు, వరదల వల్ల రాష్ట్ర రహదారులు, కల్వర్టులు దెబ్బతిన్నాయి. సర్వే రాసే నాటికి గుర్తించిన 1,256 తాత్కాలిక మరమ్మతు పనుల్లో 567 పూర్తయ్యాయి, 689 జరుగుతున్నాయి. ఈ వివరాలు రోడ్లకు మాత్రమే సంబంధించినవి."),
    x("cyclone-michaung", "cyclone", "Cyclone Michaung, December 2023", "మిచౌంగ్ తుఫాను, డిసెంబర్ 2023", ["s:28"], 2, "2023-12", {"en": "December 2023, repairs as of December 2024", "te": "డిసెంబర్ 2023; మరమ్మతులు డిసెంబర్ 2024 నాటికి"},
      [f("road_repairs_sanctioned", 273, "works", "2024-12"), f("road_repairs_done", 71, "works", "2024-12"), f("road_repair_money", 62, "crore rupees", "2024-12")],
      "For temporary repairs of state roads and culverts damaged by the cyclone the state sanctioned ₹62 crore for 273 works; when the survey was written 71 were complete, 152 in progress and 35 at tender stage. This entry speaks of roads only; the survey does not list the districts.",
      "తుఫానులో దెబ్బతిన్న రాష్ట్ర రహదారులు, కల్వర్టుల తాత్కాలిక మరమ్మతులకు ప్రభుత్వం 273 పనులకు ₹62 కోట్లు మంజూరు చేసింది; సర్వే రాసే నాటికి 71 పూర్తయ్యాయి, 152 జరుగుతున్నాయి, 35 టెండర్ దశలో ఉన్నాయి. ఈ వివరాలు రోడ్లకు మాత్రమే సంబంధించినవి; జిల్లాల జాబితా సర్వేలో లేదు."),
    x("anaemia", "health", "Anaemia in pregnant women", "గర్భిణుల్లో రక్తహీనత", ["s:28"], 2, None, span("2024-25, up to December 2024", "2024-25, డిసెంబర్ 2024 వరకు"),
      [f("anaemia_state_screening", 34.22, "% of pregnant women tested", "2024-12", note=("Screening by the state", "రాష్ట్ర ప్రభుత్వ పరీక్షలు"))], "The state's own screening found anaemia in 34.22% of pregnant women up to December 2024, after 33.38% in 2023-24. The national health survey NFHS-5 found 53.70% among pregnant women in the state; the two count differently.",
      "రాష్ట్ర ప్రభుత్వ పరీక్షల్లో డిసెంబర్ 2024 వరకు 34.22% మంది గర్భిణుల్లో రక్తహీనత కనిపించింది; 2023-24లో ఇది 33.38%. జాతీయ కుటుంబ ఆరోగ్య సర్వే (NFHS-5) ప్రకారం రాష్ట్రంలో గర్భిణుల్లో ఇది 53.70%; రెండు లెక్కల పద్ధతులు వేరు.", main="anaemia_state_screening"),
    spot("nellore", "nhai:14", "Accident spots on NH-16 at Nellore", "నెల్లూరు వద్ద NH-16 ప్రమాద స్థలాలు", "Three junctions on the official list of accident spots get an underpass, a service road and a flyover: Golagamudi, Sundaraiah Colony and Nellore T junction.",
         "అధికారిక ప్రమాద స్థలాల జాబితాలోని మూడు కూడళ్ల వద్ద అండర్‌పాస్, సర్వీస్ రోడ్డు, ఫ్లైఓవర్ నిర్మిస్తారు: గొలగమూడి, సుందరయ్య కాలనీ, నెల్లూరు టీ జంక్షన్.", 74.88),
    spot("nagulauppalapadu", "nhai:9", "Accident spots on NH-16, Prakasam", "ప్రకాశం జిల్లాలో NH-16 ప్రమాద స్థలాలు", "Two junctions on the official list of accident spots get underpasses: Nagulauppalapadu and Rajupalem.",
         "అధికారిక ప్రమాద స్థలాల జాబితాలోని రెండు కూడళ్ల వద్ద అండర్‌పాస్‌లు నిర్మిస్తారు: నాగులుప్పలపాడు, రాజుపాలెం.", 59.59),
    spot("jonnada", "nhai:23", "Accident spots on NH-216A, Jonnada", "జొన్నాడ వద్ద NH-216A ప్రమాద స్థలాలు", "Flyovers at the junctions Jonnada, Undrajavaram and Tetali and an underpass at Kaikaram, all on the official list of accident spots; the same contract also holds a flyover at Morampudi in Rajamahendravaram.",
         "జొన్నాడ, ఉండ్రాజవరం, తేతలి కూడళ్ల వద్ద ఫ్లైఓవర్లు, కైకరం వద్ద అండర్‌పాస్; ఈ నాలుగూ అధికారిక ప్రమాద స్థలాల జాబితాలో ఉన్నాయి. ఇదే కాంట్రాక్టులో రాజమహేంద్రవరంలోని మోరంపూడి ఫ్లైఓవర్ కూడా ఉంది.", 119.15,
         ("Konaseema", "East Godavari", "West Godavari", "Eluru")),
    spot("madiki", "nhai:19", "Accident spots on NH-216A, Madiki to Ravulapalem", "NH-216A ప్రమాద స్థలాలు, మడికి నుంచి రావులపాలెం వరకు", "Service roads and safer junctions at six places on the official list of accident spots: Madiki, Chemudulanka, Choppella, Ravulapalem, Old Toll Plaza and Kamma Kalyanamandapam. The list does not say in which district the last two lie; they are on the section from Siddantham to Gundugolanu.",
         "అధికారిక ప్రమాద స్థలాల జాబితాలోని ఆరు చోట్ల సర్వీస్ రోడ్లు, మరింత సురక్షితమైన కూడళ్లు: మడికి, చెముడులంక, చొప్పెల్ల, రావులపాలెం, ఓల్డ్ టోల్ ప్లాజా, కమ్మ కళ్యాణమండపం. చివరి రెండూ ఏ జిల్లాలో ఉన్నాయో జాబితాలో లేదు; అవి సిద్ధాంతం–గుండుగొలను భాగంలో ఉన్నాయి.", 28.55),
    spot("gammon-junction", "gammon-junction-flyover", "Accident spot at Gammon Junction, NH-16", "గామన్ జంక్షన్ ప్రమాద స్థలం, NH-16", "A flyover is being built at Gammon Junction near Rajamahendravaram, a place on the official list of accident spots.",
         "రాజమహేంద్రవరం దగ్గర గామన్ జంక్షన్ వద్ద ఫ్లైఓవర్ నిర్మాణంలో ఉంది. ఈ చోటు అధికారిక ప్రమాద స్థలాల జాబితాలో ఉంది.", 188.91),
    # From here on: pages opened from India on 31 December 2026 (data/opened_2026-12-31.json).
    x("groundwater-over-used", "groundwater", "Groundwater used faster than it returns", "తిరిగి చేరే దానికంటే వేగంగా తోడుతున్న భూగర్భ జలాలు", named_mandals("x:groundwater-over-used"), 3, None, span("2024 and 2025", "2024, 2025"),
      [got("x:groundwater-over-used", "mandals_over_exploited", note=("List of 2025", "2025 జాబితా")), got("x:groundwater-over-used", "mandals_over_exploited_2024", note=("Report of 2024", "2024 నివేదిక")),
       got("x:groundwater-over-used", "mandals_critical"), got("x:groundwater-over-used", "mandals_semi_critical"), got("x:groundwater-over-used", "groundwater_intensity_highest")],
      "The Central Ground Water Board assesses 679 units in the state (mandals as the board counts them). Its list of 2025 has 12 of them in the highest class, over-exploited, 3 as critical and 24 as semi-critical; in 2024 there were 9 in the highest class. New are Bollapalli, Durgi and Laveru. Yearly use in 2024 against the yearly supply: Pullalacheruvu 192%, Peddaaraveedu 188%, Gandlapenta 167%, Ranastalam 151%, Hindupur 141%, Veldurthy (Palnadu) 134%, Tanakal 134%, Rolla 120%, Racherla 102%.",
      "కేంద్ర భూగర్భ జల మండలి రాష్ట్రంలో 679 యూనిట్లను (మండలి లెక్కలోని మండలాలు) అంచనా వేస్తుంది. 2025 జాబితాలో వీటిలో 12 అత్యధిక వినియోగ వర్గంలో (పరిమితికి మించి తోడినవి), 3 క్రిటికల్, 24 సెమీ క్రిటికల్ స్థాయిలో ఉన్నాయి; 2024లో అత్యధిక వినియోగ వర్గంలో 9 ఉండేవి. కొత్తగా చేరినవి బొల్లాపల్లి, దుర్గి, లావేరు. ఏడాదికి లభించే నీటితో పోలిస్తే 2024లో వినియోగం: పుల్లలచెరువు 192%, పెద్దారవీడు 188%, గాండ్లపెంట 167%, రణస్థలం 151%, హిందూపురం 141%, వెల్దుర్తి (పల్నాడు) 134%, తనకల్లు 134%, రొల్ల 120%, రాచర్ల 102%.",
      main="mandals_over_exploited", by=dict(Counter(MANDALS[m]["parent"] for m in named_mandals("x:groundwater-over-used")))),
    x("low-reservoirs-2026", "drought", "Low reservoirs at the end of 2026", "2026 చివర తగ్గిన జలాశయాల నిల్వలు", ["s:28"], 3, "2026", span("December 2026", "2026 డిసెంబర్"),
      [o("ap-low-reservoirs-2026", 0, "storage_share", ("Large reservoirs of the state, share of what they can hold for use; reply in the Lok Sabha", "రాష్ట్రంలోని పెద్ద జలాశయాల వాడుకోగల నిల్వ సామర్థ్యంలో వాటా; లోక్‌సభలో సమాధానం")),
       o("ap-low-reservoirs-2026", 1, "storage_share_before", ("The same share a year earlier", "ఏడాది క్రితం ఇదే వాటా")),
       o("drought-kharif-2026", 36, "storage_share_state", ("Count of the state for its reservoirs: 451.1 of 1,161.4 TMC; a year before 62.6%", "రాష్ట్ర జలాశయాలపై ప్రభుత్వ లెక్క: 1,161.4 టీఎంసీల్లో 451.1; ఏడాది క్రితం 62.6%")),
       o("ap-low-reservoirs-2026", 2, "storage_below_average", unit="% below normal"),
       o("ap-low-reservoirs-2026", 3, "storage_below_somasila", unit="% below normal"), o("ap-low-reservoirs-2026", 4, "storage_below_srisailam", unit="% below normal"),
       o("ap-low-reservoirs-2026", 9, "sagar_drinking_water", ("For each of the two states, from 11 December 2026 to February 2027, for drinking only", "రెండు రాష్ట్రాల్లో ఒక్కోదానికి, 2026 డిసెంబర్ 11 నుంచి 2027 ఫిబ్రవరి వరకు, తాగునీటికి మాత్రమే"))],
      "On 24 December 2026 the large reservoirs held 23.19% of their usable storage, after 88.47% a year earlier. That is 63.38% below the ten-year average. A count of the state from 7 December gives 38.8% for its reservoirs. From Nagarjuna Sagar both states may draw water only for drinking until February 2027.",
      "2026 డిసెంబర్ 24న పెద్ద జలాశయాల్లో వాడుకోగల నిల్వ సామర్థ్యంలో 23.19% నీరే ఉంది; ఏడాది క్రితం ఇది 88.47%. పదేళ్ల సగటు కంటే ఇది 63.38% తక్కువ. డిసెంబర్ 7 నాటి రాష్ట్ర ప్రభుత్వ లెక్క ప్రకారం జలాశయాల్లో 38.8% నీరు ఉంది. నాగార్జున సాగర్ నుంచి 2027 ఫిబ్రవరి వరకు రెండు రాష్ట్రాలూ తాగునీటికి మాత్రమే నీరు తీసుకోవచ్చు.", main="storage_share"),
    x("migration-kurnool-2026", "drought", "Families leaving drought-hit villages of Kurnool", "కర్నూలు కరువు పల్లెల నుంచి వలస వెళ్తున్న కుటుంబాలు", [CODE["Kurnool"]], 1, "2026", span("October to December 2026", "2026 అక్టోబర్ నుంచి డిసెంబర్ వరకు"),
      [o("drought-migration-kurnool-2026", 0, "families_left", ("About; the report does not say who counted", "సుమారు; ఎవరు లెక్కించారో కథనంలో లేదు"), "families"), o("drought-migration-kurnool-2026", 1, "mandals_migration", unit="mandals"),
       o("drought-migration-kurnool-2026", 3, "job_cards", ("Of 4.64 lakh cards in the district", "జిల్లాలోని 4.64 లక్షల కార్డుల్లో"), "cards"), o("drought-migration-kurnool-2026", 4, "rural_wage", unit="rupees per day")],
      "A report of October 2026 says that about 10,000 farming families had left their villages to find work; it does not say who counted them. In December more families were getting ready to go. The district agency said that it can give public work to everyone entitled to it; villagers say that the wage does not cover their costs.",
      "పని కోసం సుమారు 10,000 రైతు కుటుంబాలు ఊళ్లు వదిలి వెళ్లాయని 2026 అక్టోబర్ కథనం చెబుతోంది; ఎవరు లెక్కించారో అందులో లేదు. డిసెంబర్‌లో మరిన్ని కుటుంబాలు వెళ్లేందుకు సిద్ధమయ్యాయి. అర్హులందరికీ ఉపాధి పనులు ఇవ్వగలమని జిల్లా అధికారులు చెప్పారు; ఆ కూలి ఖర్చులకు సరిపోవడం లేదని గ్రామస్థులు అంటున్నారు.", main="families_left"),
    x("polavaram-resettlement", "land", "New homes for families displaced by Polavaram", "పోలవరం నిర్వాసితులకు పునరావాసం", [CODE["Eluru"]], 3, None, span("October to December 2026", "2026 అక్టోబర్ నుంచి డిసెంబర్ వరకు"),
      [o("polavaram-resettlement", 0, "resettlement_state", ("First phase, by state officials", "మొదటి దశ; రాష్ట్ర అధికారుల లెక్క")), o("polavaram-resettlement", 1, "resettlement_union", ("Paper for a review of the Centre; work or money is not said", "కేంద్ర సమీక్ష పత్రం; పనులా నిధులా అన్నది చెప్పలేదు")),
       o("polavaram-resettlement", 2, "colonies_unfinished", ("First group; due by the end of December 2026", "మొదటి విడత; 2026 డిసెంబర్ చివరికి పూర్తి చేయాలి"), "colonies")],
      "Two views on how far the resettlement is: 93.1% of the first phase (state officials, December 2026) and 51.9% (paper for a review of the Centre, October 2026). In December 14 colonies of the first group were unfinished; the second group is due by March 2027. On 29 December the chair of the state's Scheduled Tribes Commission asked for an inquiry into how the compensation was shared out.",
      "పునరావాసం ఎంతవరకు వచ్చిందనే దానిపై రెండు లెక్కలు ఉన్నాయి: మొదటి దశలో 93.1% (రాష్ట్ర అధికారులు, 2026 డిసెంబర్), 51.9% (కేంద్ర సమీక్ష పత్రం, 2026 అక్టోబర్). డిసెంబర్‌లో మొదటి విడతలోని 14 కాలనీలు ఇంకా పూర్తి కాలేదు; రెండో విడతకు గడువు 2027 మార్చి. పరిహారం పంపిణీపై విచారణ జరపాలని రాష్ట్ర ఎస్టీ కమిషన్ చైర్మన్ డిసెంబర్ 29న కోరారు.",
      main="resettlement_state"),
    x("bhogapuram-land", "land", "Bhogapuram: farmland for a data centre", "భోగాపురం: డేటా సెంటర్ కోసం సాగు భూములు", mandals_of("Vizianagaram", "Bhogapuram"), 2, "2026", span("December 2026", "2026 డిసెంబర్"),
      [o("bhogapuram-data-centre-land", 1, "land_notified"), o("bhogapuram-data-centre-land", 0, "petitioners", ("Farmers and owners behind three petitions", "మూడు పిటిషన్లు వేసిన రైతులు, భూ యజమానులు"), "people")],
      "Notices to acquire 829.9 acres are out. In mid-December 2026 the High Court told the state not to remove the owners who went to court from their land until further orders; the acquisition itself goes on. The next hearing is reported for 28 January 2027.",
      "829.9 ఎకరాల సేకరణకు నోటీసులు ఇచ్చారు. కోర్టుకు వెళ్లిన యజమానులను తదుపరి ఆదేశాల వరకు భూముల నుంచి ఖాళీ చేయించవద్దని 2026 డిసెంబర్ మధ్యలో హైకోర్టు ప్రభుత్వానికి చెప్పింది; భూసేకరణ మాత్రం కొనసాగుతోంది. తదుపరి విచారణ 2027 జనవరి 28న అని కథనం.", main="land_notified"),
    x("amaravati-village-land", "land", "Claims over village land in Amaravati", "అమరావతిలో గ్రామ కంఠం భూములపై దరఖాస్తులు", [CODE["Guntur"]], 2, None, span("December 2026", "2026 డిసెంబర్"),
      [o("amaravati-village-land-claims", 0, "claims_open", ("668 rejected and 45 held back earlier", "ఇంతకు ముందు 668 తిరస్కరించారు, 45 పెండింగ్‌లో ఉంచారు"), "claims"), o("amaravati-village-land-claims", 3, "claims_accepted", ("By the first committee, of 730", "మొదటి కమిటీ; మొత్తం 730లో"), "claims")],
      "Owners asked that the land of village houses be left out of the land pooling. A first committee accepted 17 of 730 applications. By orders reported on 28 December 2026 a new committee checks the other 713 again and is to report within 15 days.",
      "గ్రామాల్లోని ఇళ్ల స్థలాలను భూ సమీకరణ నుంచి మినహాయించాలని యజమానులు కోరారు. మొదటి కమిటీ 730 దరఖాస్తుల్లో 17 ఆమోదించింది. మిగతా 713 దరఖాస్తులను కొత్త కమిటీ మళ్లీ పరిశీలించి 15 రోజుల్లో నివేదిక ఇవ్వాలి; ఈ ఉత్తర్వుల వార్త 2026 డిసెంబర్ 28న వచ్చింది.", main="claims_open"),
    x("kolleru-boundary", "land", "Kolleru lake: fish ponds, farmland and the sanctuary", "కొల్లేరు: చేపల చెరువులు, సాగు భూములు, అభయారణ్యం హద్దులు", [CODE["Eluru"]], 2, "1999", span("1999 to October 2026", "1999 నుంచి 2026 అక్టోబర్ వరకు"),
      [o("kolleru-lake-boundary", 1, "sanctuary_taken_out", ("Nearly; proposal of the state, not decided", "దాదాపు; రాష్ట్ర ప్రతిపాదన, ఇంకా నిర్ణయం కాలేదు"), kind="planned"), o("kolleru-lake-boundary", 0, "sanctuary_area", ("As notified in 1999", "1999 నోటిఫికేషన్ ప్రకారం"))],
      "The bird sanctuary covers 77,138 acres on paper; part of it is private or assigned farmland. In April 2026 the Supreme Court told its expert committee to examine the boundary and private rights. In October the state proposed to take nearly 20,000 acres out. Environmental groups say that many fish tanks removed in 2006 were restored and that too little is done to protect the lake.",
      "పక్షుల అభయారణ్యం విస్తీర్ణం కాగితాలపై 77,138 ఎకరాలు; అందులో కొంత ప్రైవేటు లేదా అసైన్డ్ సాగు భూమి. హద్దులను, ప్రైవేటు హక్కులను పరిశీలించాలని 2026 ఏప్రిల్‌లో సుప్రీంకోర్టు తన నిపుణుల కమిటీకి చెప్పింది. దాదాపు 20,000 ఎకరాలను అభయారణ్యం నుంచి తొలగించాలని అక్టోబర్‌లో రాష్ట్రం ప్రతిపాదించింది. 2006లో తొలగించిన చాలా చేపల చెరువులు మళ్లీ వచ్చాయని, సరస్సు రక్షణకు చేస్తున్నది చాలదని పర్యావరణ సంఘాలు అంటున్నాయి.", main="sanctuary_taken_out"),
    x("industrial-land", "land", "Land for industry: most of it is still missing", "పరిశ్రమల భూమి: ఎక్కువ భాగం ఇంకా సేకరించలేదు", ["s:28"], 1, "2024-06", span("June 2024 to December 2026", "2024 జూన్ నుంచి 2026 డిసెంబర్ వరకు"),
      [o("ap-industrial-land-shortfall", 0, "industrial_land_marked"), o("ap-industrial-land-shortfall", 1, "industrial_land_held", ("In the hands of the state's land company", "రాష్ట్ర పారిశ్రామిక మౌలిక సంస్థ చేతిలో ఉన్నది")),
       o("apiic-unpaid-land-dues", 0, "companies_unpaid", ("Companies with a land order that have not paid in full, for 756.24 acres", "భూమి కేటాయించినా పూర్తిగా చెల్లించని కంపెనీలు; 756.24 ఎకరాలకు"), "companies")],
      "Since June 2024 the state has marked 88,955 acres for industry; 24,673 acres are in the hands of its land company. The rest is to be secured by November 2027. Disputes over ownership are named as one reason. Eight companies with land orders had not paid in full in December 2026.",
      "2024 జూన్ నుంచి పరిశ్రమల కోసం 88,955 ఎకరాలు గుర్తించారు; వాటిలో 24,673 ఎకరాలు రాష్ట్ర పారిశ్రామిక మౌలిక సంస్థ చేతిలో ఉన్నాయి. మిగతాది 2027 నవంబర్‌కల్లా సేకరించాలని లక్ష్యం. యాజమాన్య వివాదాలు ఒక కారణమని కథనం. భూమి కేటాయించిన ఎనిమిది కంపెనీలు 2026 డిసెంబర్ నాటికి పూర్తిగా చెల్లించలేదు.", main="industrial_land_marked"),
    x("krishna-water-share", "other", "Krishna water: shares of the two states still open", "కృష్ణా జలాలు: రెండు రాష్ట్రాల వాటా ఇంకా తేలలేదు", ["s:28"], 1, None, span("June to December 2026", "2026 జూన్ నుంచి డిసెంబర్ వరకు"),
      [o("krishna-water-tribunal", 1, "krishna_share_ap", ("Until the tribunal decides", "ట్రిబ్యునల్ తేల్చే వరకు"), "TMC"), o("krishna-water-tribunal", 2, "krishna_share_telangana", ("Until the tribunal decides", "ట్రిబ్యునల్ తేల్చే వరకు"), "TMC"), o("krishna-water-tribunal", 0, "krishna_total", ("A year, for the undivided state", "ఏడాదికి, ఉమ్మడి రాష్ట్రానికి"), "TMC")],
      "A tribunal has to divide 811 TMC of Krishna water a year between Andhra Pradesh and Telangana. Until then Andhra Pradesh has 512 TMC and Telangana 299. Telangana says that need inside the river basin comes first; Andhra Pradesh, as reported, says that the law bars changes to existing use. The report is due by 31 July 2027, after three extensions.",
      "ఏడాదికి 811 టీఎంసీల కృష్ణా నీటిని ఆంధ్రప్రదేశ్, తెలంగాణ మధ్య ట్రిబ్యునల్ పంచాలి. అప్పటి వరకు ఆంధ్రప్రదేశ్‌కు 512, తెలంగాణకు 299 టీఎంసీలు. నదీ పరీవాహక ప్రాంత అవసరాలే ముందు అని తెలంగాణ అంటోంది; ఇప్పటికే ఉన్న వినియోగాన్ని మార్చడానికి చట్టం అనుమతించదని ఆంధ్రప్రదేశ్ వాదిస్తోందని కథనం. మూడు పొడిగింపుల తర్వాత నివేదికకు గడువు 2027 జూలై 31.", main="krishna_share_ap"),
    x("lift-irrigation-idle", "other", "Lift irrigation schemes out of use", "పనిచేయని ఎత్తిపోతల పథకాలు", ["s:28"], 1, None, span("December 2026", "2026 డిసెంబర్"),
      [o("idle-lift-irrigation-schemes", 0, "lift_repair_cost", ("Approved for repair, solar power and ten years of upkeep", "మరమ్మతులు, సౌర విద్యుత్, పదేళ్ల నిర్వహణకు ఆమోదించినది"), kind="planned"), o("idle-lift-irrigation-schemes", 1, "lift_water_charge", unit="rupees per acre", kind="planned")],
      "On 24 December 2026 the state cabinet approved ₹5,052 crore to repair the state's lift schemes, run them on solar power and maintain them for ten years. The reports do not say how many schemes stand still, and name no date.",
      "రాష్ట్ర ఎత్తిపోతల పథకాల మరమ్మతులు, సౌర విద్యుత్, పదేళ్ల నిర్వహణ కోసం 2026 డిసెంబర్ 24న మంత్రివర్గం ₹5,052 కోట్లు ఆమోదించింది. ఎన్ని పథకాలు పనిచేయడం లేదో కథనాల్లో లేదు; తేదీ కూడా చెప్పలేదు."),
    x("visakhapatnam-water", "other", "Visakhapatnam gets less water than it needs", "విశాఖపట్నానికి అవసరం కంటే తక్కువ నీరు", ["t:251719", CODE["Visakhapatnam"]], 1, None, span("December 2026", "2026 డిసెంబర్"),
      [o("data-centre-water-visakhapatnam", 0, "city_water_supplied", unit="million litres a day"), o("data-centre-water-visakhapatnam", 1, "city_water_needed", ("Estimate", "అంచనా"), "million litres a day")],
      "The city gets about 410 million litres of water a day and needs about 480 million. Residents and farmers fear that the planned data centres will use more; Google says that its centre will be cooled with air instead of water. The High Court is to hear a case on this on 21 January 2027.",
      "నగరానికి రోజుకు సుమారు 41 కోట్ల లీటర్ల నీరు వస్తోంది; అవసరం సుమారు 48 కోట్ల లీటర్లు. రానున్న డేటా సెంటర్లతో నీటి వినియోగం పెరుగుతుందని నగరవాసులు, రైతులు ఆందోళన చెందుతున్నారు; తమ కేంద్రాన్ని నీటితో కాకుండా గాలితో చల్లబరుస్తామని గూగుల్ చెబుతోంది. దీనిపై కేసును హైకోర్టు 2027 జనవరి 21న విచారించనుంది.", main="city_water_supplied"),
    x("online-fraud", "other", "Money lost to online fraud", "ఆన్‌లైన్ మోసాల్లో పోయిన డబ్బు", ["s:28"], 2, None, span("2025 and 2026", "2025, 2026"),
      [o("cyber-fraud-andhra-pradesh", 0, "fraud_loss_2026"), o("cyber-fraud-andhra-pradesh", 1, "fraud_loss_2025"), o("cyber-fraud-andhra-pradesh", 3, "fraud_returned", ("Returned to victims in 2026", "2026లో బాధితులకు తిరిగి ఇచ్చినది"))],
      "People in the state lost ₹687 crore to online fraud in 2026, after ₹846.28 crore in 2025, by the year-end report of the police. The number of complaints rose by 20%. The police returned ₹39 crore to victims.",
      "పోలీసుల వార్షిక నివేదిక ప్రకారం 2026లో ఆన్‌లైన్ మోసాల్లో రాష్ట్ర ప్రజలు ₹687 కోట్లు కోల్పోయారు; 2025లో ఇది ₹846.28 కోట్లు. ఫిర్యాదులు 20% పెరిగాయి. పోలీసులు బాధితులకు ₹39 కోట్లు తిరిగి ఇచ్చారు.", main="fraud_loss_2026"),
    x("single-teacher-schools", "other", "Schools with only one teacher", "ఒక్క ఉపాధ్యాయుడే ఉన్న బడులు", ["s:28"], 2, None, span("School year 2025-26", "2025-26 విద్యా సంవత్సరం"),
      [o("single-teacher-schools", 0, "single_teacher_schools", unit="schools"), o("single-teacher-schools", 1, "single_teacher_pupils", unit="pupils")],
      "In 2025-26 the state had 16,357 schools with a single teacher, more than any other state; about 2.31 lakh children learn in them. All of India has 1,00,843 such schools.",
      "2025-26లో రాష్ట్రంలో 16,357 బడుల్లో ఒక్క ఉపాధ్యాయుడే ఉన్నారు; ఇతర ఏ రాష్ట్రంలోనూ ఇన్ని లేవు. వీటిలో సుమారు 2.31 లక్షల పిల్లలు చదువుతున్నారు. దేశం మొత్తంలో ఇలాంటి బడులు 1,00,843.", main="single_teacher_schools"),
    x("kuppam-elephants-2026", "other", "Elephants and people around Kuppam", "కుప్పం పరిసరాల్లో ఏనుగులు, మనుషులు", mandals_of("Chittoor", "Kuppam", "Ramakuppam"), 3, None, span("December 2026", "2026 డిసెంబర్"),
      [o("kuppam-elephants-2026", 0, "deaths", ("Within ten days", "పది రోజుల్లో"), "people"), o("kuppam-elephants-2026", 1, "elephants_living", ("About; some 80 more pass through", "సుమారు; మరో 80 దాకా ఈ దారిలో వచ్చిపోతాయి"), "elephants"),
       o("kuppam-elephants-2026", 3, "solar_fence", ("Planned, about; cost ₹2 crore", "ప్రణాళిక, సుమారు; అంచనా వ్యయం ₹2 కోట్లు"), kind="planned")],
      "Two people were killed by elephants within ten days in December 2026, one in Kuppam mandal and one in Ramakuppam mandal. About 40 elephants live in the area. The forest department plans about 20 km of solar fence and at least 100 trackers instead of just over 50.",
      "2026 డిసెంబర్‌లో పది రోజుల్లో ఏనుగుల దాడుల్లో ఇద్దరు మరణించారు: ఒకరు కుప్పం మండలంలో, ఒకరు రామకుప్పం మండలంలో. ఈ ప్రాంతంలో సుమారు 40 ఏనుగులు ఉంటున్నాయి. సుమారు 20 కి.మీ. సోలార్ కంచె వేయాలని, 50కి పైగా ఉన్న ట్రాకర్లను కనీసం 100కు పెంచాలని అటవీ శాఖ ప్రణాళిక."),
    x("steel-plant-accident-2026", "other", "Accident at the Visakhapatnam Steel Plant, June 2026", "విశాఖ ఉక్కు కర్మాగారంలో ప్రమాదం, 2026 జూన్", [CODE["Visakhapatnam"]], 3, "2026-06-08", span("June 2026, aid of December 2026", "2026 జూన్; సాయం 2026 డిసెంబర్ నాటికి"),
      [o("visakhapatnam-steel-plant-accident-june-2026", 0, "deaths", ("Up to 10 June 2026", "2026 జూన్ 10 వరకు"), "people"), o("visakhapatnam-steel-plant-accident-june-2026", 1, "family_aid", ("Paid to ten families", "పది కుటుంబాలకు అందించినది")),
       o("visakhapatnam-steel-plant-accident-june-2026", 2, "family_jobs", ("Of ten families", "పది కుటుంబాల్లో"), "families")],
      "On 8 June 2026 a ladle of molten steel burst in a melting shop. Nine workers had died by 10 June; a later report on aid speaks of ten families. Experts first named gas trapped in the steel as the cause. By mid-December ₹8.76 crore of aid was paid and one member each of eight families had a permanent job.",
      "2026 జూన్ 8న స్టీల్ మెల్టింగ్ షాపులో కరిగిన ఉక్కు ఉన్న పాత్ర పగిలింది. జూన్ 10 వరకు తొమ్మిది మంది కార్మికులు మరణించారు; సాయంపై వచ్చిన తర్వాతి కథనం పది కుటుంబాల గురించి చెబుతోంది. ఉక్కులో చిక్కుకున్న వాయువే కారణమని నిపుణుల ప్రాథమిక అంచనా. డిసెంబర్ మధ్య నాటికి ₹8.76 కోట్ల సాయం అందింది; ఎనిమిది కుటుంబాల్లో ఒక్కొక్కరికి శాశ్వత ఉద్యోగం వచ్చింది."),
    x("sri-city-boiler-2026", "other", "Boiler explosion in Sri City, October 2026", "శ్రీసిటీలో బాయిలర్ పేలుడు, 2026 అక్టోబర్", [CODE["Tirupati"]], 3, "2026-10-03", span("October 2026", "అక్టోబర్ 2026"),
      [o("sri-city-boiler-blast-october-2026", 0, "deaths", ("Workers", "కార్మికులు"), "people"), o("sri-city-boiler-blast-october-2026", 1, "injured", ("Workers", "కార్మికులు"), "people")],
      "A boiler exploded at a medicine factory on 3 October 2026. Five workers died, ten were injured and part of the building collapsed. The Chief Minister ordered an inquiry; the pages we opened do not give its result.",
      "2026 అక్టోబర్ 3న ఒక మందుల కర్మాగారంలో బాయిలర్ పేలింది. ఐదుగురు కార్మికులు మరణించారు, పది మంది గాయపడ్డారు; భవనంలో కొంత భాగం కూలింది. ముఖ్యమంత్రి విచారణకు ఆదేశించారు; దాని ఫలితం మేము చూసిన పేజీల్లో లేదు."),
    x("muddanur-factory-fire-2026", "other", "Fire at a chemical factory near Muddanur", "ముద్దనూరు దగ్గర రసాయన కర్మాగారంలో అగ్నిప్రమాదం", mandals_of("YSR Kadapa", "Muddanur"), 1, "2026-12-30", span("30 December 2026", "2026 డిసెంబర్ 30"), [],
      "A fire broke out on 30 December 2026 in the dump yard of a chemical factory near Pedda Dudyala. Barrels burst and thick smoke spread over nearby villages. The two reports name no deaths, no injuries and no cause.",
      "2026 డిసెంబర్ 30న పెద్ద దుద్యాల దగ్గర ఉన్న రసాయన కర్మాగారం డంప్ యార్డులో మంటలు చెలరేగాయి. పీపాలు పేలాయి; దట్టమైన పొగ చుట్టుపక్కల గ్రామాలను కమ్మింది. మరణాలు, గాయాలు, కారణం గురించి రెండు కథనాల్లోనూ లేదు.",
      extra=[page("muddanuru-chemical-factory-fire-december-2026", s["url"]) for s in LATER["muddanuru-chemical-factory-fire-december-2026"]["sources"]]),
    x("power-company-losses", "power", "Losses of the state's electricity companies", "రాష్ట్ర విద్యుత్ పంపిణీ సంస్థల నష్టాలు", ["s:28"], 3, None, span("December 2026, plan for 2027-28", "2026 డిసెంబర్; 2027-28 అంచనా"),
      [o("electricity-prices-2027-28-andhra-pradesh", 2, "power_gap", ("Expected for 2027-28; the state wants to cover it", "2027-28 అంచనా; రాష్ట్రం భరించాలనుకుంటోంది"), kind="planned"), o("electricity-prices-2027-28-andhra-pradesh", 0, "power_money_needed", ("Three companies together, 2027-28", "మూడు సంస్థలకు కలిపి, 2027-28"), kind="planned"),
       o("electricity-prices-2027-28-andhra-pradesh", 3, "power_gap_before", ("Expected for 2026-27", "2026-27 అంచనా"), kind="planned"), o("power-company-losses-andhra-pradesh", 0, "power_loss_taken", ("Set aside for 2026-27, for two companies", "2026-27కు రెండు సంస్థల కోసం కేటాయింపు")),
       o("power-company-losses-andhra-pradesh", 3, "power_guarantee", ("Loans to the three companies that the state guarantees", "మూడు సంస్థల రుణాలకు రాష్ట్ర హామీ"))],
      "The three companies that deliver electricity need more money than their customers pay. For 2027-28 they ask for ₹64,630.86 crore and expect ₹16,977.75 crore less than that at today's prices. On 24 December 2026 the state set aside ₹5,095.01 crore to take over losses of two of them and agreed to guarantee loans of ₹19,100 crore.",
      "విద్యుత్ సరఫరా చేసే మూడు సంస్థల ఖర్చు వినియోగదారులు చెల్లించే దానికంటే ఎక్కువ. 2027-28కి ₹64,630.86 కోట్లు కావాలని, ఇప్పటి ధరలతో ₹16,977.75 కోట్లు తక్కువ పడతాయని అవి అంచనా వేశాయి. రెండు సంస్థల నష్టాలను భరించేందుకు 2026 డిసెంబర్ 24న రాష్ట్రం ₹5,095.01 కోట్లు కేటాయించింది; ₹19,100 కోట్ల రుణాలకు హామీ ఇచ్చేందుకు అంగీకరించింది.", main="power_gap"),
    x("power-cuts-2026", "power", "Power cuts in the dry year 2026", "2026 కరువు ఏడాదిలో విద్యుత్ కోతలు", [CODE[d] for d in ("Kurnool", "Nandyal", "YSR Kadapa", "Guntur", "S.P.S.R. Nellore", "Prakasam")], 2, "2026", span("September 2026", "2026 సెప్టెంబర్"),
      [o("power-cuts-2026", 0, "power_cut_hours", ("Longest single cut, at Mydukur; the shortest two hours", "మైదుకూరులో ఒక్కో కోత గరిష్ఠం; కనిష్ఠం రెండు గంటలు"), "hours"), o("power-cuts-2026", 1, "farm_power_hours", ("A day, at least; promise of the company", "రోజుకు కనీసం; సంస్థ హామీ"), "hours", "planned")],
      "In September 2026 people in several districts reported evening cuts of two to three hours. The power company named high demand at night, no generation at Srisailam and grid repairs as reasons.",
      "సాయంత్రం వేళ రెండు నుంచి మూడు గంటల కోతలు ఉన్నాయని 2026 సెప్టెంబర్‌లో పలు జిల్లాల ప్రజలు చెప్పారు. రాత్రి డిమాండ్ ఎక్కువగా ఉండటం, శ్రీశైలంలో ఉత్పత్తి లేకపోవడం, గ్రిడ్ మరమ్మతులు కారణాలని విద్యుత్ సంస్థ తెలిపింది."),
    x("tribal-roads", "roads", "Tribal hamlets without a road", "రోడ్డు లేని గిరిజన గూడేలు", ["s:28"], 1, None, span("October 2026", "అక్టోబర్ 2026"),
      [o("tribal-hamlets-roads", 0, "hamlets_second_phase", ("To be reached in the second phase; the first covers 858", "రెండో దశలో రోడ్డు వేయాల్సినవి; మొదటి దశలో 858"), "hamlets"), o("tribal-hamlets-roads", 1, "hamlet_roads", ("Second phase, with 45 bridges", "రెండో దశ; 45 వంతెనలతో"), kind="planned"), o("tribal-hamlets-roads", 2, "hamlet_roads_cost", ("Second phase", "రెండో దశ"), kind="planned")],
      "A state programme builds roads to remote tribal hamlets. Its second phase began in October 2026: 1,976 km of road and 45 bridges for 1,341 hamlets, at ₹2,052 crore. The first phase covers 858 hamlets; the report does not say how much of it is finished.",
      "మారుమూల గిరిజన గూడేలకు రాష్ట్ర పథకం కింద రోడ్లు వేస్తున్నారు. రెండో దశ 2026 అక్టోబర్‌లో మొదలైంది: 1,341 గూడేలకు ₹2,052 కోట్లతో 1,976 కి.మీ. రోడ్లు, 45 వంతెనలు. మొదటి దశలో 858 గూడేలు ఉన్నాయి; అందులో ఎంత పూర్తయిందో కథనంలో లేదు."),
    x("visakhapatnam-coast", "erosion", "Visakhapatnam coast, RK Beach to Bheemunipatnam", "విశాఖ తీరంలో కోత, ఆర్కే బీచ్ నుంచి భీమునిపట్నం వరకు", ["t:251719", CODE["Visakhapatnam"]], 2, None, span("1990 to 2022, plan of May 2026", "1990 నుంచి 2022 వరకు; 2026 మే ప్రణాళిక"),
      [press("coast_eroded_share", COAST_SHARE["Visakhapatnam"], "% of the coast", "2022", "dc-coast-2026-07-24", ("Visakhapatnam district", "విశాఖపట్నం జిల్లా")), o("visakhapatnam-beach-erosion", 0, "coast_plan_cost", kind="planned"), o("visakhapatnam-beach-erosion", 2, "beach_wall", ("At RK Beach, planned", "ఆర్కే బీచ్ వద్ద; ప్రణాళిక"), kind="planned")],
      "A project of ₹176 crore to protect the city's coast was approved in early 2026: a retaining wall of 1.5 km at RK Beach, works at Mangamaripeta and Bheemunipatnam and plant belts at 26 places. It is to be finished 20 months after the work order; we found no date of that order.",
      "నగర తీర రక్షణకు ₹176 కోట్ల ప్రాజెక్టును 2026 ఆరంభంలో ఆమోదించారు: ఆర్కే బీచ్ వద్ద 1.5 కి.మీ. రక్షణ గోడ, మంగమారిపేట, భీమునిపట్నం వద్ద పనులు, 26 చోట్ల మొక్కల వరుసలు. పని ఉత్తర్వు ఇచ్చిన 20 నెలల్లో పూర్తి చేయాలి; ఆ ఉత్తర్వు తేదీ మాకు దొరకలేదు.", main="coast_eroded_share"),
    x("dog-bites", "health", "Dog bites", "కుక్క కాట్లు", ["s:28"], 1, None, span("One year up to April 2026", "2026 ఏప్రిల్ వరకు ఏడాది కాలం"),
      [o("dog-bites-andhra-pradesh", 0, "dog_bites", ("More than this; the exact period is not given", "ఇంతకంటే ఎక్కువ; కచ్చితమైన కాలం చెప్పలేదు"), "people"), o("dog-bites-andhra-pradesh", 1, "dog_bites_eluru", ("About; the most of all districts", "సుమారు; అన్ని జిల్లాల్లో అత్యధికం"), "people"), o("dog-bites-andhra-pradesh", 2, "dog_bites_asr", ("About; the fewest", "సుమారు; అత్యల్పం"), "people")],
      "More than 2.16 lakh people were bitten by dogs within a year, by official data quoted in April 2026. Eluru district had the most cases. Hospitals give the rabies vaccine free of charge. Officials say that too few street dogs were sterilised.",
      "ఏడాదిలో 2.16 లక్షల మందికి పైగా కుక్క కాటుకు గురయ్యారని 2026 ఏప్రిల్‌లో వెల్లడైన అధికారిక లెక్కలు చెబుతున్నాయి. ఏలూరు జిల్లాలో కేసులు అత్యధికం. ఆసుపత్రుల్లో రేబిస్ టీకా ఉచితం. వీధి కుక్కలకు కుటుంబ నియంత్రణ శస్త్రచికిత్సలు తగినంతగా జరగలేదని అధికారులు చెబుతున్నారు.", main="dog_bites"),
    x("maize-prices-2026", "prices", "Maize below the support price", "మద్దతు ధర కంటే తక్కువకు మొక్కజొన్న", ["s:28"], 2, "2026", span("April 2026", "2026 ఏప్రిల్"),
      [o("maize-prices-2026", 0, "maize_price", ("Lower end; upper end 1,700", "కనిష్ఠం; గరిష్ఠం 1,700")), o("maize-prices-2026", 1, "support_price")],
      "In April 2026 maize brought 1,600 to 1,700 rupees per quintal; the support price was 2,400 rupees. The state asked the Centre to pay the whole difference. We did not find the answer of the Centre.",
      "2026 ఏప్రిల్‌లో మొక్కజొన్న క్వింటాలు 1,600 నుంచి 1,700 రూపాయలు పలికింది; మద్దతు ధర 2,400 రూపాయలు. తేడా మొత్తాన్ని చెల్లించాలని రాష్ట్రం కేంద్రాన్ని కోరింది. కేంద్రం సమాధానం మాకు దొరకలేదు."),
    x("cotton-prices-2026", "prices", "Cotton sold below the support price", "మద్దతు ధర కంటే తక్కువకు పత్తి అమ్మకాలు", ["s:28"], 2, None, span("Season 2025-26, prices of October 2026", "2025-26 సీజన్; 2026 అక్టోబర్ ధరలు"),
      [o("cotton-prices-2026", 3, "cotton_price", ("Season 2025-26, lower end; upper end 5,000", "2025-26 సీజన్, కనిష్ఠం; గరిష్ఠం 5,000")), o("cotton-prices-2026", 0, "support_price", ("Medium staple, season 2026-27; long staple 8,667", "మధ్యస్థ పింజ రకం, 2026-27 సీజన్; పొడవు పింజ రకానికి 8,667"))],
      "In the season 2025-26 some growers sold cotton for 4,000 to 5,000 rupees per quintal, below the support price; they blamed faults in the online registration for sales to the Cotton Corporation. In October 2026 growers expected 9,000 to 10,000 rupees because less cotton is likely to reach the market.",
      "2025-26 సీజన్‌లో కొందరు రైతులు పత్తిని మద్దతు ధర కంటే తక్కువకు, క్వింటాలు 4,000 నుంచి 5,000 రూపాయలకు అమ్మారు; కాటన్ కార్పొరేషన్‌కు అమ్మేందుకు ఆన్‌లైన్ నమోదులో లోపాలే కారణమని చెప్పారు. మార్కెట్‌కు పత్తి తక్కువగా రావచ్చని 2026 అక్టోబర్‌లో రైతులు 9,000 నుంచి 10,000 రూపాయల ధర ఆశించారు."),
    x("tobacco-prices-2026", "prices", "Lower prices for Virginia tobacco", "వర్జీనియా పొగాకుకు తగ్గిన ధరలు", ["s:28"], 2, None, span("Crop of 2025-26", "2025-26 పంట"),
      [o("tobacco-prices-2026", 0, "tobacco_price", ("Average at the auctions, crop of 2025-26; 248.86 a year before", "వేలంలో సగటు, 2025-26 పంట; అంతకు ముందు ఏడాది 248.86")), o("tobacco-prices-2026", 1, "tobacco_price_2024", ("Crop of 2023-24", "2023-24 పంట"))],
      "The average auction price in the state for the crop of 2025-26 was 213.91 rupees per kg, after 248.86 rupees a year before. In December 2026 some growers still had unsold leaf.",
      "2025-26 పంటకు రాష్ట్ర వేలం కేంద్రాల్లో సగటు ధర కిలోకు 213.91 రూపాయలు; అంతకు ముందు ఏడాది 248.86 రూపాయలు. 2026 డిసెంబర్‌లో కొందరు రైతుల వద్ద అమ్ముడుపోని పొగాకు ఇంకా ఉంది."),
    x("onion-prices-2026", "prices", "Low onion prices in Kurnool", "కర్నూలు ఉల్లికి తక్కువ ధరలు", [CODE["Kurnool"]], 1, "2026", span("December 2026", "2026 డిసెంబర్"),
      [o("onion-kurnool-2026", 0, "onion_price", ("Highest at the Malakpet market in Hyderabad; lowest 1,000", "హైదరాబాద్ మలక్‌పేట మార్కెట్‌లో గరిష్ఠం; కనిష్ఠం 1,000"))],
      "With the fresh harvest Kurnool onions brought 1,000 to 1,200 rupees per quintal at the Malakpet market in Hyderabad in mid-December 2026. The report also names the lack of storage as a reason. It gives no support or earlier price, so the level is 1.",
      "కొత్త పంట రావడంతో 2026 డిసెంబర్ మధ్యలో హైదరాబాద్ మలక్‌పేట మార్కెట్‌లో కర్నూలు ఉల్లి క్వింటాలు 1,000 నుంచి 1,200 రూపాయలు పలికింది. నిల్వ సౌకర్యాలు లేకపోవడం కూడా ఒక కారణమని కథనం. మద్దతు ధర గానీ పాత ధర గానీ అందులో లేవు; అందుకే స్థాయి 1."),
    x("tomato-prices-2026", "prices", "Tomato prices fall at Madanapalle", "మదనపల్లెలో పడిపోయిన టమాటా ధరలు", ["t:248119", CODE["Annamayya"]], 1, "2026-12", span("December 2026", "2026 డిసెంబర్"),
      [o("tomato-prices-madanapalle-2026", 0, "tomato_price_first", ("Box of 15 kg, best grade", "15 కిలోల బాక్సు, మొదటి రకం"), "rupees"), o("tomato-prices-madanapalle-2026", 1, "tomato_price_third", ("Box of 15 kg, third grade", "15 కిలోల బాక్సు, మూడో రకం"), "rupees")],
      "In late December 2026 a box of 15 kg of the best tomatoes brought 170 rupees at the Madanapalle market, the third grade 50 rupees. The report names large arrivals, good crops in other states and fewer traders as causes. It gives no earlier price, so the level is 1.",
      "2026 డిసెంబర్ చివర్లో మదనపల్లె మార్కెట్‌లో 15 కిలోల బాక్సు మొదటి రకం టమాటా 170 రూపాయలు, మూడో రకం 50 రూపాయలు పలికింది. సరుకు ఎక్కువగా రావడం, ఇతర రాష్ట్రాల్లో పంట బాగుండటం, వ్యాపారులు తగ్గడం కారణాలని కథనం. పాత ధర అందులో లేదు; అందుకే స్థాయి 1.", at=LATER["tomato-prices-madanapalle-2026"]["at"]),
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


def register(path):
    """Adds the missing lines to sources.csv."""
    text = path.read_text("utf-8")
    known = {r[0] for r in csv.reader(text.splitlines()) if r}
    rows = [r for i, r in sorted(NEW.items()) if i not in known]
    with path.open("a", encoding="utf-8", newline="") as out:
        out.write("" if text.endswith("\n") or not rows else "\n")
        csv.writer(out, lineterminator="\n").writerows(rows)
    print(len(rows), "new sources")


if __name__ == "__main__":
    shown = {p["id"] for p in P}
    print("opened on 31 December, no entry uses it:", sorted(s for s, e in LATER.items() if e["type"] == "problem" and s not in USED) or "none")
    print("read, but not shown:", sorted(set(READ) - shown) or "none")
    if "--sources" in sys.argv:
        register(ROOT / "sources.csv"); sys.argv.remove("--sources")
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
