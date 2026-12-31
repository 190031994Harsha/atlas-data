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
    "roads": ("By road deaths a year for every 100,000 people: 3 = 20 or more, 2 = 10 to under 20, 1 = fewer. Accident spots and stretches without a count of deaths are 1",
              "ఏడాదికి ప్రతి లక్ష మందికి రోడ్డు ప్రమాద మరణాలను బట్టి: 20 లేదా ఎక్కువ ఉంటే 3, 10 నుంచి 20 లోపు ఉంటే 2, అంతకంటే తక్కువైతే 1. మరణాల లెక్క లేని ప్రమాద స్థలాలకు 1"),
    "groundwater": ("By the official class of the whole area, which is the share of the yearly supply that is pumped: 3 = over-exploited (more than 100%), 2 = critical or semi-critical (above 70% to 100%), 1 = safe (70% or less) with over-used places inside it",
                    "మొత్తం ప్రాంతానికి అధికారిక వర్గాన్ని బట్టి (ఏడాదికి లభించే నీటిలో తోడే వాటా): 100% కంటే ఎక్కువైతే 3, 70% దాటి 100% వరకు (సెమీ క్రిటికల్, క్రిటికల్) ఉంటే 2, 70% లేదా తక్కువే అయినా లోపల అధికంగా తోడే చోట్లు ఉంటే 1"),
    "drought": ("By the share of the state's mandals that the state declared drought-hit in one season: 3 = a quarter or more, 2 = 5% to under 25%, 1 = less. A shortage of drinking water or fodder: the same limits for the share of the 28 districts that the source names",
                "ఒక సీజన్‌లో ప్రభుత్వం కరువు మండలాలుగా ప్రకటించిన మండలాల వాటాను బట్టి: రాష్ట్ర మండలాల్లో 25% లేదా ఎక్కువైతే 3, 5% నుంచి 25% లోపు అయితే 2, అంతకంటే తక్కువైతే 1. తాగునీరు లేదా పశుగ్రాసం కొరతకు: 28 జిల్లాల్లో ఆధారం పేర్కొన్న జిల్లాల వాటాకు ఇవే పరిమితులు"),
    "heat": ("By the highest temperature measured in the season: 3 = 47 °C or more, 2 = 45 °C to under 47 °C, 1 = lower",
             "ఆ సీజన్‌లో నమోదైన అత్యధిక ఉష్ణోగ్రతను బట్టి: 47 డిగ్రీలు లేదా ఎక్కువైతే 3, 45 నుంచి 47 డిగ్రీల లోపు అయితే 2, అంతకంటే తక్కువైతే 1"),
    "erosion": ("By the share of the area's coast that lost land: 3 = half or more, 2 = a quarter to under half, 1 = less. For a single village the share of its district counts",
                "ఆ ప్రాంత తీరంలో కోతకు గురైన వాటాను బట్టి: సగం లేదా ఎక్కువైతే 3, పావు వంతు నుంచి సగం లోపు అయితే 2, తక్కువైతే 1. ఒక్కో గ్రామానికి దాని జిల్లా వాటాను తీసుకుంటాం"),
    "flood": ("By the loss that the source counts: 3 = deaths, 2 = damage across the state or in more than one district, no deaths counted, 1 = damage in one district only",
              "ఆధారంలో లెక్కించిన నష్టాన్ని బట్టి: మరణాలు ఉంటే 3, మరణాల లెక్క లేకుండా రాష్ట్రవ్యాప్తంగా లేదా ఒకటి కంటే ఎక్కువ జిల్లాల్లో నష్టం ఉంటే 2, ఒకే జిల్లాలో నష్టం ఉంటే 1"),
    "cyclone": ("By the loss that the source counts: 3 = deaths, 2 = damage across the state or in more than one district, no deaths counted, 1 = damage in one district only",
                "ఆధారంలో లెక్కించిన నష్టాన్ని బట్టి: మరణాలు ఉంటే 3, మరణాల లెక్క లేకుండా రాష్ట్రవ్యాప్తంగా లేదా ఒకటి కంటే ఎక్కువ జిల్లాల్లో నష్టం ఉంటే 2, ఒకే జిల్లాలో నష్టం ఉంటే 1"),
    "air": ("By the yearly mean of dust (PM10) against the national limit of 60 µg/m³: 3 = twice the limit or more, 2 = above the limit, 1 = within the limit",
            "గాలిలో ధూళి (PM10) వార్షిక సగటును జాతీయ పరిమితి 60 µg/m³తో పోల్చి: పరిమితికి రెట్టింపు లేదా ఎక్కువైతే 3, పరిమితి దాటితే 2, లోపలే ఉంటే 1"),
    "prices": ("By the market price against the support, reference or earlier price named in the source: 3 = under half of it, 2 = below it, 1 = at or above it",
               "ఆధారంలో ఇచ్చిన మద్దతు ధర, ప్రామాణిక ధర లేదా అంతకుముందు ధరతో మార్కెట్ ధరను పోల్చి: సగం కంటే తక్కువైతే 3, దానికంటే తక్కువైతే 2, సమానం లేదా ఎక్కువైతే 1"),
    "waste": ("By the share of the approved waste plants that do not stand yet: 3 = three quarters or more, 2 = a quarter to under three quarters, 1 = less",
              "మంజూరైన వ్యర్థాల ప్లాంట్లలో ఇంకా ఏర్పాటు కాని వాటి వాటాను బట్టి: ముప్పావు వంతు లేదా ఎక్కువైతే 3, పావు వంతు నుంచి ముప్పావు లోపు అయితే 2, తక్కువైతే 1"),
    "health": ("By the share of the people tested who have the condition: 3 = 40% or more, 2 = 20% to under 40%, 1 = less. An outbreak without such a share: 2 if deaths are counted, otherwise 1",
               "పరీక్షించిన వారిలో ఆ సమస్య ఉన్నవారి వాటాను బట్టి: 40% లేదా ఎక్కువైతే 3, 20% నుంచి 40% లోపు అయితే 2, తక్కువైతే 1. ఇలాంటి వాటా లేని వ్యాధి వ్యాప్తికి: మరణాల లెక్క ఉంటే 2, లేకపోతే 1"),
    # Not a kind: the one rule for the status. Table WHY applies it to every entry.
    "status": ("Open: the newest paper that we opened still shows the harm, and help is at most promised or planned. Easing: only if a paper names repair or relief that has begun and is not finished. Solved: only if a paper says that the harm is gone or everything is done. Not known today: a storm, season, sale or outbreak that lies months back and of which no paper that we opened tells the end; then we only say up to when our papers speak",
               "కొనసాగుతోంది: మేము చూసిన తాజా పత్రంలో నష్టం ఇంకా కనిపిస్తోంది; సాయం హామీ లేదా ప్రణాళిక దశలోనే ఉంది. తగ్గుతోంది: మరమ్మతులు లేదా సాయం మొదలయ్యాయని, ఇంకా పూర్తి కాలేదని పత్రం చెబితేనే. పరిష్కారమైంది: నష్టం తొలగిందని లేదా పనులన్నీ పూర్తయ్యాయని పత్రం చెబితేనే. ఇప్పటి స్థితి తెలియదు: తుపాను, సీజన్, అమ్మకాలు లేదా వ్యాధి వ్యాప్తి జరిగి నెలలు గడిచాయి, ఎలా ముగిసిందో మేము చూసిన పత్రాల్లో లేదు; మా పత్రాలు ఏ తేదీ వరకు ఉన్నాయో మాత్రమే చెబుతాం"),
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
with (ROOT / "sources.csv").open(encoding="utf-8", newline="") as _f:
    KNOWN = {r["url"].replace("/amp/", "/"): r["id"] for r in csv.DictReader(_f)}
NEW = {}  # lines for sources.csv
MONTH = "January February March April May June July August September October November December".split()


def nice(d):
    p = d.split("-")
    return " ".join(t for t in (str(int(p[2])) if len(p) > 2 else "", MONTH[int(p[1]) - 1] if len(p) > 1 else "", p[0]) if t)


def page(entry, url):
    """Id of a page: the one it has in sources.csv, or a new one of the same form as in opened.py."""
    if url.replace("/amp/", "/") in KNOWN:
        return KNOWN[url.replace("/amp/", "/")]
    s = next(q for q in READ[entry]["sources"] if q["url"] == url)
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


def view(entry, key, value, unit, as_of, number, note):
    """A figure that stands only in one of the two views of a disagreement."""
    v = READ[entry]["disagree"][0]["views"][number]
    return f(key, value, unit, as_of, page(entry, v["source_url"]), "reported", note)


NAMES = {"Anantapur": "Anantapuramu", "Sri Satya Sai": "Sri Sathya Sai"}
def codes(entry):
    return [CODE[NAMES.get(d, d)] for d in READ[entry]["districts"]]


HANS = "https://www.thehansindia.com/"
PROMISE = ("x:drought-2026", HANS + "top-stories/andhra-input-subsidy-crop-insurance-for-farmers-affected-by-natural-disasters-1156897")
LIST = ("easing", "On the list of works under way of 1 December 2026", "2026 డిసెంబర్ 1 నాటి ‘జరుగుతున్న పనుల’ జాబితాలో ఉంది")
# Status of every entry by RULES["status"], and why (for `unclear`: up to when our papers speak, and what the last one says), in a few words from the papers of the entry. After the texts: pages that only this reason needs.
WHY = {
    "road-deaths": ("open", "7,529 deaths counted in 2026 up to December", "2026లో డిసెంబర్ వరకు 7,529 మరణాలు"),
    "accident-stretches": ("open", "384 stretches on the list of August 2026", "2026 ఆగస్టు జాబితాలో 384 భాగాలు ఉన్నాయి"),
    "groundwater": ("open", "In 9 mandals more is pumped than comes back", "9 మండలాల్లో తిరిగి చేరే నీటి కంటే ఎక్కువ తోడుతున్నారు"),
    "drought-2026": ("open", "Payments to farmers were still a promise on 28 December 2026", "రైతులకు సాయం 2026 డిసెంబర్ 28 నాటికి హామీ దశలోనే ఉంది"),
    "coast-erosion": ("open", "Land was still being lost in the last survey, up to 2022", "2022 వరకు జరిగిన చివరి సర్వేలోనూ కోత కనిపించింది"),
    "uppada-erosion": ("open", "Clearances for the sea wall were pending in December 2026", "రక్షణ గోడ అనుమతులు 2026 డిసెంబర్ నాటికి రాలేదు"),
    "cyclone-arnab": ("easing", "The storm is past; repairs and relief were under way on 31 October, payments to farmers were promised on 28 December 2026", "తుపాను దాటిపోయింది; అక్టోబర్ 31న మరమ్మతులు, సహాయం కొనసాగుతున్నాయి; రైతులకు సాయం అందిస్తామని 2026 డిసెంబర్ 28న హామీ", PROMISE),
    "cyclone-murasu": ("easing", "The storm is past; repairs were under way on 6 November, payments to farmers were promised on 28 December 2026", "తుపాను దాటిపోయింది; నవంబర్ 6న మరమ్మతులు జరుగుతున్నాయి; రైతులకు సాయం అందిస్తామని 2026 డిసెంబర్ 28న హామీ", PROMISE),
    "cyclone-montha": ("unclear", "Our papers end on 13 March 2026: aid of the Centre approved", "మా పత్రాలు 2026 మార్చి 13 వరకే: కేంద్ర సాయానికి ఆమోదం"),
    "vijayawada-floods-2024": ("easing", "The flood is past and the breaches are closed; in mid-2025 lasting protection was said to need three to four more years", "వరద తగ్గింది, గండ్లు పూడ్చారు; శాశ్వత రక్షణకు ఇంకా మూడు నాలుగేళ్లు పడుతుందని 2025 మధ్యలో చెప్పారు"),
    "air-visakhapatnam": ("open", "All 10 stations above the limit up to September 2026", "2026 సెప్టెంబర్ వరకు మొత్తం 10 కేంద్రాల్లోనూ పరిమితి దాటింది"),
    "uddanam-kidney-disease": ("open", "The study was still running in September 2026; for 399 people the cause is unknown", "2026 సెప్టెంబర్‌లో అధ్యయనం ఇంకా జరుగుతోంది; 399 మందికి కారణం తెలియదు"),
    "mango-prices-2026": ("unclear", "Our papers end on 4 July 2026: payment for part of the price gap approved", "మా పత్రాలు 2026 జూలై 4 వరకే: ధర తేడాలో కొంత చెల్లింపునకు ఆమోదం"),
    "chilli-prices-2026": ("unclear", "Our papers end on 26 January 2026: the price stood above the support price", "మా పత్రాలు 2026 జనవరి 26 వరకే: ధర మద్దతు ధర కంటే ఎక్కువ"),
    "heat-2026": ("unclear", "Our papers end on 23 May 2026", "మా పత్రాలు 2026 మే 23 వరకే"),
    "drinking-water-shortage-2026": ("open", "On 23 December 2026 help was still a plan", "2026 డిసెంబర్ 23 నాటికి సాయం ప్రణాళిక దశలోనే ఉంది"),
    "fodder-shortage-2026": ("open", "On 24 December 2026 the collector of Anantapur ordered fodder to be secured for the next six months", "రాబోయే ఆరు నెలలకు పశుగ్రాసం సిద్ధం చేయాలని 2026 డిసెంబర్ 24న అనంతపురం కలెక్టర్ ఆదేశించారు",
                             ("x:fodder-shortage-2026", HANS + "news/cities/anantapur/ensure-fodder-water-for-summer-1155580")),
    "srikakulam-diarrhoea-2026": ("unclear", "Our papers end on 28 February 2026: 111 people were still being treated", "మా పత్రాలు 2026 ఫిబ్రవరి 28 వరకే: అప్పటికి ఇంకా 111 మందికి చికిత్స",
                                  ("x:srikakulam-diarrhoea-2026", "https://www.deccanchronicle.com/southern-states/andhra-pradesh/ram-mohan-promises-aid-to-families-hit-by-diarrhoea-1940145")),
    "malaria-dengue-2026": ("unclear", "Our papers end on 13 September 2026: more malaria cases than a year before", "మా పత్రాలు 2026 సెప్టెంబర్ 13 వరకే: మలేరియా కేసులు గత ఏడాది కంటే ఎక్కువ"),
    "rayalaseema-fruit-prices-2026": ("unclear", "Our papers end on 12 April 2026 for bananas and sweet lime", "అరటి, బత్తాయి ధరలపై మా పత్రాలు 2026 ఏప్రిల్ 12 వరకే"),
    "town-waste": ("easing", "About 60 of 106 plants stood in November 2026", "2026 నవంబర్ నాటికి 106లో సుమారు 60 ప్లాంట్లు ఏర్పాటయ్యాయి"),
    "floods-2024": ("easing", "567 of 1,256 road repairs were done by December 2024", "2024 డిసెంబర్ నాటికి 1,256 మరమ్మతుల్లో 567 పూర్తి"),
    "cyclone-michaung": ("unclear", "Our paper speaks up to December 2024: 273 repairs approved", "మా పత్రం 2024 డిసెంబర్ వరకే: 273 మరమ్మతులు మంజూరు"),
    "anaemia": ("open", "34.22% in 2024-25, after 33.38% a year before", "2024-25లో 34.22%; అంతకు ముందు ఏడాది 33.38%"),
    **{f"accident-spots-{n}": LIST for n in ("nellore", "nagulauppalapadu", "jonnada", "madiki", "gammon-junction")},
}


def named_mandals(entry):
    """Codes of the mandals that the file names. What does not fit exactly one mandal of its district is printed and left out."""
    units, out, plain = json.loads((ROOT / "out/units/mandals.json").read_text("utf-8"))["units"], [], lambda t: re.sub("[^a-z0-9]", "", t.lower())
    for g in READ[entry]["mandals"]:
        for n in g["names"]:
            hit = [u["id"] for u in units if u["parent"] == CODE[NAMES.get(g["district"], g["district"])] and plain(u["name"]["en"]) == plain({"Nuzvid": "Nuzividu"}.get(n, n))]
            if len(hit) == 1:
                out.append(hit[0])
            else:
                print("no such mandal in", g["district"] + ":", n)
    return out


def spot(slug, key, en, te, text, te_text, contract):
    p = POS[key]
    return x(f"accident-spots-{slug}", "roads", en, te, [CODE[p["district"]]], 1, None, {"en": "List of contracts of December 2026", "te": "2026 డిసెంబర్ కాంట్రాక్టుల జాబితా"},
             [f("repair_contract", contract, "crore rupees", "2026-12-01", NH)], text, te_text, at=p["at"])


# Accident-prone stretches by district (districts of 2025), src:dc-stretches-2026-08-14.
STRETCHES = {"East Godavari": 46, "Anakapalli": 33, "S.P.S.R. Nellore": 31, "Srikakulam": 30, "Kakinada": 28, "Krishna": 25, "NTR": 24, "Visakhapatnam": 23, "Eluru": 19, "Guntur": 17, "Vizianagaram": 13, "Prakasam": 12, "Tirupati": 12,
             "Chittoor": 11, "Annamayya": 9, "Kurnool": 8, "West Godavari": 7, "Palnadu": 7, "Konaseema": 6, "Sri Sathya Sai": 6, "Nandyal": 4, "Bapatla": 3, "Anantapuramu": 2, "YSR Kadapa": 2}
assert sum(STRETCHES.values()) + 6 == 384
# Share of the coast that lost land 1990 to 2022, in %: src:dc-coast-2026-07-24, and src:dc-coast-2026-03-09 for Nellore, Konaseema, Prakasam, Tirupati, Bapatla. None published for Anakapalli.
COAST_SHARE = {"Kakinada": 52.99, "West Godavari": 52.54, "Krishna": 42.71, "S.P.S.R. Nellore": 33.3, "Srikakulam": 32.14, "Konaseema": 31.1, "Visakhapatnam": 26.85, "Prakasam": 25.3, "Tirupati": 22, "Bapatla": 20, "Vizianagaram": 3.26}
# The 12 districts with a coast, measured in units/districts.geojson.
COAST = [CODE[d] for d in [*COAST_SHARE, "Anakapalli"]]
FRUIT_TIME = span("Spring 2026", "2026 వేసవి ఆరంభం")
P = [
    x("road-deaths", "roads", "Deaths on the roads", "రోడ్డు ప్రమాద మరణాలు", ["s:28"], 2, None, span("2023 to December 2026", "2023 నుంచి 2026 డిసెంబర్ వరకు"),
      [press("road_deaths_2026", 7529, "people", "2026-12", "southfirst-roads-2026-12-16", ("Police count reported in mid-December; the exact period is not given", "డిసెంబర్ మధ్యలో వెల్లడించిన పోలీసు లెక్క; కచ్చితమైన కాలం చెప్పలేదు")),
       press("road_accidents_2026", 16724, "accidents", "2026-12", "southfirst-roads-2026-12-16"),
       press("road_deaths_2025", 8123, "people", "2025-12", "dc-police-2025-12-29", ("Police review of the year", "పోలీసుల వార్షిక సమీక్ష")),
       press("road_deaths_2025_other", 6433, "people", "2025-12", "ians-roads-2026-03-26", ("Another official count for the same year", "అదే ఏడాదికి మరో అధికారిక లెక్క")),
       f("road_death_rate", 15.3, "for every 100,000 people", "2023", ABS, "estimated", method="8,137 deaths of 2023 divided by 53.2 million people, a value between the official projections for 2021 (52.849 million) and 2026 (53.740 million)."),
       got("x:road-deaths", "accidents_vijayawada"), f("road_deaths_2023", 8137, "people", "2023", ABS), f("road_accidents_2023", 19949, "accidents", "2023", ABS)],
      "Police counted 7,529 deaths in 16,724 road accidents in 2026, as reported in mid-December. For 2025 there are two official counts, 8,123 and 6,433. In 2023 there were 8,137 deaths. The level uses the rate of 2023.",
      "2026లో 16,724 రోడ్డు ప్రమాదాల్లో 7,529 మంది మరణించారని డిసెంబర్ మధ్యలో పోలీసులు వెల్లడించారు. 2025కు రెండు అధికారిక లెక్కలు ఉన్నాయి: 8,123, 6,433. 2023లో 8,137 మంది మరణించారు. స్థాయిని 2023 రేటు ప్రకారం నిర్ణయించాం.", main="road_deaths_2026"),
    x("accident-stretches", "roads", "Accident-prone stretches of national highways", "జాతీయ రహదారులపై ప్రమాదకర భాగాలు", ["s:28", *(CODE[d] for d in STRETCHES)], 1, "2023", span("August 2026, accidents of 2023 to 2025", "2026 ఆగస్టు; 2023 నుంచి 2025 వరకు ప్రమాదాలు"),
      [press("accident_stretches", 384, "stretches", "2026-08", "dc-stretches-2026-08-14", ("Whole state", "రాష్ట్రం మొత్తం"))],
      "The road ministry lists 384 accident-prone stretches of national highways in the state, by accidents of 2023 to 2025. East Godavari has the most (46). Six of them cross a district border and are counted in no district. The list gives no number of deaths for the state.",
      "2023 నుంచి 2025 వరకు జరిగిన ప్రమాదాల ఆధారంగా రాష్ట్రంలోని జాతీయ రహదారులపై 384 ప్రమాదకర భాగాలను కేంద్ర రహదారుల మంత్రిత్వ శాఖ గుర్తించింది. తూర్పు గోదావరిలో అత్యధికంగా 46 ఉన్నాయి. జిల్లా సరిహద్దు దాటే ఆరు భాగాలను ఏ జిల్లాలోనూ లెక్కించలేదు. రాష్ట్రంలో మరణాల సంఖ్యను జాబితా ఇవ్వలేదు.",
      by={CODE[d]: n for d, n in STRETCHES.items()}),
    x("groundwater", "groundwater", "Over-used groundwater", "అధికంగా తోడుతున్న భూగర్భ జలాలు", ["s:28"], 1, None, span("2023-24, depth of October 2026", "2023-24; లోతు 2026 అక్టోబర్"),
      [f("groundwater_use", 29.8, "% of yearly supply", "2024"), f("mandals_over_exploited", 9, "mandals", "2024"), f("mandals_critical", 2, "mandals", "2024"), f("mandals_semi_critical", 38, "mandals", "2024"), f("villages_over_exploited", 830, "villages", "2024"),
       got("x:groundwater", "depth_rayalaseema"), got("x:groundwater", "depth_eluru"), got("x:groundwater", "depth_sri_sathya_sai")],
      "In 9 of 679 mandals and 830 villages more groundwater is pumped than comes back in a year (estimate 2023-24). For the whole state the use is 29.8% of the yearly supply. The survey does not name the mandals. At the end of the 2026 monsoon the water stood 14.14 metres deep in Rayalaseema and 8.55 metres in the coastal districts.",
      "679 మండలాల్లో 9 మండలాల్లో, అలాగే 830 గ్రామాల్లో ఏడాదిలో తిరిగి చేరే నీటి కంటే ఎక్కువ భూగర్భ జలాన్ని తోడుతున్నారు (2023-24 అంచనా). రాష్ట్రం మొత్తంగా చూస్తే ఏడాదికి లభించే నీటిలో 29.8% వాడుతున్నారు. ఆ మండలాల పేర్లు సర్వేలో లేవు. 2026 వర్షాకాలం చివర భూగర్భ జలాల లోతు రాయలసీమలో 14.14 మీటర్లు, కోస్తా జిల్లాల్లో 8.55 మీటర్లు.", main="mandals_over_exploited", unnamed=True),
    x("drought-2026", "drought", "Drought mandals, monsoon season 2026", "కరువు మండలాలు, ఖరీఫ్ 2026", ["s:28", *codes("x:drought-2026"), *named_mandals("x:drought-2026")], 3, "2026", span("October to December 2026", "2026 అక్టోబర్ నుంచి డిసెంబర్ వరకు"),
      [press("drought_mandals", 412, "mandals", "2026-11-04", "dc-drought-2026-11-04", ("Of 688 mandals, in 21 districts", "688 మండలాల్లో; 21 జిల్లాల్లో")),
       press("drought_mandals_severe", 283, "mandals", "2026-10-01", "tnm-drought-2026-10-09", ("Of the 388 mandals of the first order", "మొదటి ఉత్తర్వులోని 388 మండలాల్లో")),
       press("drought_mandals_added", 24, "mandals", "2026-10-31", "dc-drought-2026-11-01"),
       got("x:drought-2026", "drought_mandals_rayalaseema"), got("x:drought-2026", "farmers_hit"), got("x:drought-2026", "crops_damaged"),
       press("rain_shortfall", 53.4, "% below normal", "2026-08-31", "tnm-drought-2026-10-09", ("1 June to 31 August 2026", "2026 జూన్ 1 నుంచి ఆగస్టు 31 వరకు")),
       f("drought_mandals_kharif", 103, "mandals", "2023", note=("For comparison: monsoon season of 2023", "పోలిక కోసం: 2023 ఖరీఫ్"))],
      "The state declared 412 of its 688 mandals drought-hit for the monsoon season of 2026, in two orders. From June to August the rain was 53.4% below normal. The farmers whose crops were hit by drought and cyclones are put at 15.29 lakh. Our sources do not name the 388 mandals of the first order.",
      "2026 ఖరీఫ్‌కు ప్రభుత్వం రెండు ఉత్తర్వుల్లో 688 మండలాల్లో 412 మండలాలను కరువు మండలాలుగా ప్రకటించింది. జూన్ నుంచి ఆగస్టు వరకు సాధారణం కంటే 53.4% తక్కువ వర్షం కురిసింది. కరువు, తుపాన్ల వల్ల పంట నష్టపోయిన రైతులు 15.29 లక్షల మంది అని లెక్కించారు. మొదటి ఉత్తర్వులోని 388 మండలాల పేర్లు మా ఆధారాల్లో లేవు.", main="drought_mandals", unnamed=True, only=codes("x:drought-2026")),
    x("coast-erosion", "erosion", "The sea takes land", "సముద్ర కోత", ["s:28", *(CODE[d] for d in COAST_SHARE)], 2, "1990", span("1990 to 2022", "1990 నుంచి 2022 వరకు"),
      [press("coast_eroded_share", 31, "% of the coast", "2022", "dc-coast-2026-03-09", ("Whole state", "రాష్ట్రం మొత్తం")), press("coast_growing_share", 44, "% of the coast", "2022", "dc-coast-2026-03-09"), press("coast_stable_share", 24.9, "% of the coast", "2022", "dc-coast-2026-03-09"),
       press("coast_eroded_kakinada", 52.99, "% of the coast", "2022", "dc-coast-2026-07-24")],
      "From 1990 to 2022 about 31% of the coast lost land, 44% gained land and 24.9% stayed the same. Kakinada (53%) and West Godavari (52.5%) have the highest shares. Two reports of 2026 differ by about one percentage point for some districts. An older survey (1990 to 2021) gives 26% for the state.",
      "1990 నుంచి 2022 వరకు దాదాపు 31% తీరం కోతకు గురైంది; 44% తీరంలో భూమి పెరిగింది; 24.9% మారలేదు. కాకినాడ (53%), పశ్చిమ గోదావరి (52.5%) జిల్లాల్లో ఈ వాటా ఎక్కువ. కొన్ని జిల్లాలకు 2026 నాటి రెండు కథనాల్లో దాదాపు ఒక శాతం తేడా ఉంది. పాత సర్వే (1990–2021) రాష్ట్రానికి 26% అని చెబుతోంది.",
      by={CODE[d]: n for d, n in COAST_SHARE.items()}, level_by={CODE[d]: 3 if n >= 50 else 2 if n >= 25 else 1 for d, n in COAST_SHARE.items()}, only=COAST),
    x("uppada-erosion", "erosion", "The sea takes land at Uppada", "ఉప్పాడ వద్ద సముద్ర కోత", ["m:4912", CODE["Kakinada"]], 3, None, span("December 2024 to December 2026", "2024 డిసెంబర్ నుంచి 2026 డిసెంబర్ వరకు"),
      [press("land_lost", 1320, "acres", "2024-12-21", "etv-uppada-2024-12-21", ("Eight villages; the report does not name who made the survey", "ఎనిమిది గ్రామాల్లో; సర్వే ఎవరు చేశారో కథనంలో లేదు")), press("coast_eroded_share", 52.99, "% of the coast", "2022", "dc-coast-2026-07-24", ("Kakinada district", "కాకినాడ జిల్లా")),
       press("sea_wall_length", 9, "km", "2026-12-18", "dc-uppada-2026-12-19", ("Planned", "ప్రణాళిక")), press("sea_wall_cost", 323, "crore rupees", "2026-12-18", "hans-uppada-2026-12-19", ("Estimate", "అంచనా")), got("x:uppada-erosion", "sea_wall_months")],
      "A survey quoted in 2024 puts the land lost to the sea at 1,320 acres in eight villages. A sea wall of 9 km for ₹323 crore is planned; in December 2026 its clearances were still pending.",
      "2024లో పేర్కొన్న ఒక సర్వే ప్రకారం ఎనిమిది గ్రామాల్లో 1,320 ఎకరాల భూమి సముద్రంలో కలిసిపోయింది. ₹323 కోట్లతో 9 కి.మీ. రక్షణ గోడ కట్టాలని ప్రణాళిక; 2026 డిసెంబర్ నాటికి దాని అనుమతులు ఇంకా రాలేదు.", main="land_lost", at=[82.3333, 17.0833]),
    x("cyclone-arnab", "cyclone", "Cyclone Arnab, October 2026", "అర్నాబ్ తుపాను, అక్టోబర్ 2026", [CODE["Konaseema"], CODE["West Godavari"], "s:28"], 3, "2026-10-28", span("October 2026", "2026 అక్టోబర్"),
      [press("cyclone_loss", 4764, "crore rupees", "2026-10-31", "air-arnab-2026-10-31", ("Preliminary, 12 districts", "ప్రాథమిక అంచనా; 12 జిల్లాలు")), press("deaths", 9, "people", "2026-10-28", "dc-arnab-2026-10-28", ("Another report says seven", "మరో కథనంలో ఏడుగురు")),
       press("crops_damaged", 224489, "hectares", "2026-10-28", "dc-arnab-2026-10-28", ("First count, 14 districts", "మొదటి లెక్క; 14 జిల్లాలు")), press("crops_damaged_west_godavari", 76176, "hectares", "2026-10-28", "dc-arnab-2026-10-28")],
      "The cyclone crossed the coast near Narsapur on 28 October 2026. The preliminary loss is ₹4,764 crore. Reports of the deaths differ between seven and nine. Crops were damaged in 14 districts, most of all in West Godavari.",
      "2026 అక్టోబర్ 28న నరసాపురం సమీపంలో తుపాను తీరం దాటింది. ప్రాథమిక అంచనా ప్రకారం నష్టం ₹4,764 కోట్లు. మరణాల సంఖ్య ఒక కథనంలో ఏడు, మరో దానిలో తొమ్మిది. 14 జిల్లాల్లో పంటలు దెబ్బతిన్నాయి; పశ్చిమ గోదావరిలో అత్యధికం.",
      main="cyclone_loss", district_count=12, at=[81.9, 16.45], extra=["src:pioneer-arnab-2026-10-29"]),
    x("cyclone-murasu", "cyclone", "Cyclone Murasu, November 2026", "మురసు తుపాను, నవంబర్ 2026", [CODE[d] for d in ("Prakasam", "Bapatla", "Guntur", "Palnadu", "S.P.S.R. Nellore", "NTR", "West Godavari")], 3, "2026-11-03", span("November 2026", "2026 నవంబర్"),
      [press("cyclone_loss", 1918.55, "crore rupees", "2026-11-06", "tt-murasu-2026-11-06", ("Preliminary", "ప్రాథమిక అంచనా")), press("deaths", 8, "people", "2026-11-06", "tt-murasu-2026-11-06", ("Bapatla 5, Guntur 2, Palnadu 1", "బాపట్ల 5, గుంటూరు 2, పల్నాడు 1")),
       press("crops_damaged", 143122, "hectares", "2026-11-06", "tt-murasu-2026-11-06"), press("houses_damaged", 983, "houses", "2026-11-06", "tt-murasu-2026-11-06"), press("roads_damaged", 760.1, "km", "2026-11-06", "tt-murasu-2026-11-06"),
       got("x:cyclone-murasu", "farmers_hit"), got("x:cyclone-murasu", "relief_released")],
      "The cyclone came ashore close to Ongole on 3 November 2026, six days after Cyclone Arnab. Officials counted eight deaths and put the preliminary loss at ₹1,918.55 crore.",
      "అర్నాబ్ తుపాను వచ్చిన ఆరు రోజులకు, 2026 నవంబర్ 3న ఒంగోలు సమీపంలో ఈ తుపాను తీరం దాటింది. అధికారుల ప్రాథమిక లెక్క ప్రకారం ఎనిమిది మంది మరణించారు; నష్టం ₹1,918.55 కోట్లు.", main="cyclone_loss", at=[80.049, 15.506],
      extra=[page("x:cyclone-murasu", "https://www.deccanchronicle.com/southern-states/andhra-pradesh/union-minister-assures-maximum-aid-for-aps-farmers-hit-by-cyclones-2001848")]),
    x("cyclone-montha", "cyclone", "Cyclone Montha, October 2025", "మొంథా తుపాను, అక్టోబర్ 2025", ["s:28"], 3, "2025-10", span("October 2025", "2025 అక్టోబర్"),
      [press("cyclone_loss", 6384, "crore rupees", "2025-11-10", "outlook-montha-2025-11-10", ("Revised estimate of the state", "ప్రభుత్వం సవరించిన అంచనా")), press("deaths", 3, "people", "2025-11-10", "outlook-montha-2025-11-10"),
       press("mandals_hit", 443, "mandals", "2025-11-10", "outlook-montha-2025-11-10", ("In 24 districts", "24 జిల్లాల్లో")), press("central_aid", 341.48, "crore rupees", "2026-03-13", "dc-montha-2026-03-13", ("Together with the floods of 2025", "2025 వరదలతో కలిపి"))],
      "The state put the loss at ₹6,384 crore and the area at 443 mandals in 24 districts. In March 2026 the Centre approved ₹341.48 crore for the floods of 2025 and the cyclone together.",
      "24 జిల్లాల్లోని 443 మండలాల్లో నష్టం జరిగిందని, మొత్తం నష్టం ₹6,384 కోట్లని ప్రభుత్వం అంచనా వేసింది. 2025 వరదలు, తుపాను రెండింటికీ కలిపి 2026 మార్చిలో కేంద్రం ₹341.48 కోట్లు ఆమోదించింది.", main="cyclone_loss"),
    x("vijayawada-floods-2024", "flood", "Vijayawada floods, September 2024", "విజయవాడ వరదలు, సెప్టెంబర్ 2024", ["t:251746", CODE["NTR"]], 3, "2024-09", span("September 2024, repairs of June 2025", "2024 సెప్టెంబర్; మరమ్మతులు 2025 జూన్ నాటికి"),
      [press("deaths", 35, "people", "2024-09-09", "siasat-floods-2024-09-09", ("NTR district", "ఎన్టీఆర్ జిల్లా")), got("x:vijayawada-floods-2024", "deaths_state"), press("wall_built", 0.365, "km", "2025-06-30", "hans-budameru-2025-07-01"), press("gates_replaced", 12, "gates", "2025-06-30", "hans-budameru-2025-07-01")],
      "Heavy rain and breaches in the banks of the Budameru stream flooded large parts of the city. 35 people died in NTR district and 45 in the whole state. By mid-2025 a wall of 365 metres closed three breaches and 12 gates were replaced.",
      "భారీ వర్షాలు, బుడమేరు గట్లకు పడిన గండ్ల వల్ల నగరంలో చాలా భాగం నీట మునిగింది. ఎన్టీఆర్ జిల్లాలో 35 మంది, రాష్ట్రం మొత్తం 45 మంది మరణించారు. 2025 మధ్య నాటికి 365 మీటర్ల గోడతో మూడు గండ్లను పూడ్చారు; 12 గేట్లను మార్చారు.", at=[80.6192, 16.5144]),
    x("air-visakhapatnam", "air", "Dust in the air of Visakhapatnam", "విశాఖపట్నం గాలిలో ధూళి", ["t:251719", CODE["Visakhapatnam"]], 2, None, span("2024 to September 2026", "2024 నుంచి 2026 సెప్టెంబర్ వరకు"),
      [press("pm10_mean", 108.7, "µg/m³", "2024-12", "dc-air-2026-05-29", ("Yearly mean at the station of the municipal corporation; limit 60", "నగరపాలక సంస్థ కేంద్రంలో వార్షిక సగటు; పరిమితి 60")),
       got("x:air-visakhapatnam", "pm25_mean"),
       press("stations_above_limit", 10, "stations", "2026-09", "hellovizag-air-2026-10-11", ("All 10 stations, October 2025 to September 2026", "మొత్తం 10 కేంద్రాల్లోనూ; 2025 అక్టోబర్ నుంచి 2026 సెప్టెంబర్ వరకు")), press("poor_air_days", 41, "days", "2026-01", "hellovizag-air-2026-10-11", ("Of 60 daily readings in December 2025 and January 2026", "2025 డిసెంబర్, 2026 జనవరిలోని 60 రోజువారీ లెక్కల్లో"))],
      "All 10 stations had a yearly mean of dust (PM10) above the limit of 60 µg/m³ up to September 2026. In December 2025 and January 2026, 41 of 60 daily readings were poor or very poor.",
      "2026 సెప్టెంబర్ వరకు మొత్తం 10 కేంద్రాల్లోనూ ధూళి (PM10) వార్షిక సగటు 60 µg/m³ పరిమితిని దాటింది. 2025 డిసెంబర్, 2026 జనవరిలో 60 రోజువారీ లెక్కల్లో 41 రోజులు గాలి నాణ్యత తక్కువగా లేదా చాలా తక్కువగా ఉంది.", main="pm10_mean", at=[83.29222, 17.69389]),
    x("uddanam-kidney-disease", "health", "Kidney disease in the Uddanam area", "ఉద్దానం ప్రాంతంలో కిడ్నీ వ్యాధి", ["m:4779", CODE["Srikakulam"]], 2, None, span("September 2026, study still running", "2026 సెప్టెంబర్; అధ్యయనం కొనసాగుతోంది"),
      [press("kidney_share", 24.35, "% of people tested", "2026-09-12", "tnm-uddanam-2026-09-13", ("949 of 3,897 people in four mandals", "నాలుగు మండలాల్లో పరీక్షించిన 3,897 మందిలో 949 మంది")), press("kidney_unknown_cause", 399, "people", "2026-09-12", "tnm-uddanam-2026-09-13", ("Of the 949", "ఆ 949 మందిలో")), got("x:uddanam-kidney-disease", "study_size")],
      "A running study tested 3,897 people in four mandals; 949 of them (24.35%) have kidney disease. For 399 the cause is unknown. Kaviti mandal has the highest share.",
      "ఇంకా జరుగుతున్న అధ్యయనంలో నాలుగు మండలాల్లో 3,897 మందిని పరీక్షించారు; 949 మందికి (24.35%) కిడ్నీ వ్యాధి ఉంది. 399 మందికి కారణం తెలియదు. కవిటి మండలంలో ఈ వాటా అత్యధికం.", at=[84.6833, 19.0167]),
    x("mango-prices-2026", "prices", "Low prices for Totapuri mangoes", "తోతాపురి మామిడికి తక్కువ ధరలు", [CODE["Chittoor"]], 3, "2026", span("June and July 2026", "2026 జూన్, జూలై"),
      [press("mango_price", 5, "rupees per kg", "2026-06-19", "dc-mango-2026-06-19", ("Lower end of the factories' offer; upper end 6", "ఫ్యాక్టరీలు ఇవ్వజూపిన కనిష్ఠ ధర; గరిష్ఠం 6")), press("mango_state_payment", 4, "rupees per kg", "2026-06-19", "dc-mango-2026-06-19"), press("mango_reference", 1747, "rupees per quintal", "2026-07-04", "ruralvoice-mango-2026-07-04", ("17.47 rupees per kg", "కిలోకు 17.47 రూపాయలు"))],
      "In June 2026 pulp factories offered 5 to 6 rupees per kg; the reference price of the Centre is 17.47 rupees. The state adds 4 rupees per kg, and the Centre approved a payment for part of the price gap.",
      "2026 జూన్‌లో పల్ప్ ఫ్యాక్టరీలు కిలోకు 5 నుంచి 6 రూపాయలు ఇవ్వజూపాయి; కేంద్రం ప్రామాణిక ధర 17.47 రూపాయలు. రాష్ట్రం కిలోకు 4 రూపాయలు అదనంగా ఇస్తోంది; ధర తేడాలో కొంత భాగం చెల్లించడానికి కేంద్రం ఆమోదించింది."),
    x("chilli-prices-2026", "prices", "Red chilli prices", "ఎండు మిర్చి ధరలు", [CODE["Guntur"]], 1, None, span("January 2026", "2026 జనవరి"),
      [press("chilli_price", 20500, "rupees per quintal", "2026-01-26", "hans-chilli-2026-01-26", ("Teja type at the Guntur yard, about", "గుంటూరు యార్డులో తేజ రకం, సుమారు")), press("chilli_support", 11750, "rupees per quintal", "2025", "hans-chilli-2026-01-08", ("Previous season", "గత సీజన్")), press("chilli_area", 1.06, "lakh hectares", "2026-01", "hans-chilli-2026-01-08", ("1.96 a year earlier", "అంతకు ముందు ఏడాది 1.96"))],
      "The area under chilli fell from 1.96 to 1.06 lakh hectares. In January 2026 the price at the Guntur yard had risen to about 20,500 rupees per quintal for the Teja type.",
      "మిర్చి సాగు 1.96 లక్షల హెక్టార్ల నుంచి 1.06 లక్షల హెక్టార్లకు తగ్గింది. 2026 జనవరిలో గుంటూరు యార్డులో తేజ రకం ధర క్వింటాలుకు దాదాపు 20,500 రూపాయలకు పెరిగింది."),
    x("heat-2026", "heat", "Heat of summer 2026", "2026 వేసవి ఎండలు", ["s:28", CODE["Palnadu"]], 3, "2026-03", span("March to May 2026", "2026 మార్చి నుంచి మే వరకు"),
      [got("x:heat-2026", "highest_temperature"),
       got("x:heat-2026", "suspected_heatstroke_cases", note=("1 March to 19 May 2026", "2026 మార్చి 1 నుంచి మే 19 వరకు")),
       view("x:heat-2026", "heat_deaths_official", 0, "people", "2026-05-19", 0, ("Health department, from 1 March", "ఆరోగ్య శాఖ, మార్చి 1 నుంచి")),
       view("x:heat-2026", "heat_deaths_reported", 21, "people", "2026-05-22", 1, ("One news site, for this one day", "ఒక వార్తా సంస్థ, ఈ ఒక్క రోజుకు"))],
      "In May 2026 the heat reached 48.1 °C at Piduguralla. On deaths there are two views: the health department counted none up to 19 May, a news site reports 21 on 22 May alone. We found no official count for the whole summer.",
      "2026 మేలో పిడుగురాళ్లలో 48.1 డిగ్రీల ఉష్ణోగ్రత నమోదైంది. మరణాలపై రెండు లెక్కలు ఉన్నాయి: మే 19 వరకు మరణాలు లేవని ఆరోగ్య శాఖ తెలిపింది; మే 22న ఒక్క రోజే 21 మంది మరణించారని ఒక వార్తా సంస్థ రాసింది. వేసవి మొత్తానికి అధికారిక లెక్క దొరకలేదు.", main="highest_temperature"),
    x("drinking-water-shortage-2026", "drought", "Drinking water shortage, 2026-27", "తాగునీటి కొరత, 2026-27", ["s:28", *codes("x:drinking-water-shortage-2026")], 2, "2026", span("December 2026", "2026 డిసెంబర్"),
      [got("x:drinking-water-shortage-2026", k) for k in ("places_at_risk", "places_annamayya", "places_sri_sathya_sai", "plan_cost")],
      "In December 2026 the state counted 5,402 habitations at high risk of running short of drinking water; 2,387 of them are in Annamayya and Sri Sathya Sai districts. It plans to flush and deepen borewells and to bring water from other sources.",
      "తాగునీటి కొరత ముప్పు ఎక్కువగా ఉన్న 5,402 ఊళ్లు, పల్లెలను 2026 డిసెంబర్‌లో ప్రభుత్వం గుర్తించింది; వీటిలో 2,387 అన్నమయ్య, శ్రీ సత్యసాయి జిల్లాల్లో ఉన్నాయి. బోర్లను శుభ్రం చేసి లోతు పెంచాలని, వేరే వనరుల నుంచి నీరు అందించాలని ప్రణాళిక.", main="places_at_risk",
      by={CODE["Annamayya"]: got("x:drinking-water-shortage-2026", "places_annamayya")["value"], CODE["Sri Sathya Sai"]: got("x:drinking-water-shortage-2026", "places_sri_sathya_sai")["value"]}, only=codes("x:drinking-water-shortage-2026")),
    x("fodder-shortage-2026", "drought", "Fodder shortage in Anantapur and Sri Sathya Sai", "అనంతపురం, శ్రీ సత్యసాయి జిల్లాల్లో పశుగ్రాసం కొరత", codes("x:fodder-shortage-2026"), 2, "2026", span("November 2026", "2026 నవంబర్"),
      [got("x:fodder-shortage-2026", "fodder_shortfall")], READ["x:fodder-shortage-2026"]["today_en"], READ["x:fodder-shortage-2026"]["today_te"]),
    x("srikakulam-diarrhoea-2026", "health", "Diarrhoea in Srikakulam town, February 2026", "శ్రీకాకుళం పట్టణంలో అతిసారం, 2026 ఫిబ్రవరి", ["t:251700", CODE["Srikakulam"]], 2, "2026-02", span("February 2026", "2026 ఫిబ్రవరి"),
      [got("x:srikakulam-diarrhoea-2026", "cases"), got("x:srikakulam-diarrhoea-2026", "deaths", "deaths", ("Health department", "వైద్య శాఖ")),
       view("x:srikakulam-diarrhoea-2026", "deaths_other", 1, "people", "2026-02-25", 1, ("District Collector: a patient who also had other illnesses", "జిల్లా కలెక్టర్: ఇతర జబ్బులు కూడా ఉన్న రోగి"))],
      READ["x:srikakulam-diarrhoea-2026"]["today_en"], READ["x:srikakulam-diarrhoea-2026"]["today_te"], main="cases"),
    x("malaria-dengue-2026", "health", READ["x:malaria-dengue-2026"]["name_en"], READ["x:malaria-dengue-2026"]["name_te"], ["s:28", *(CODE[d] for d in ("Alluri Sitharama Raju", "Polavaram", "Vizianagaram"))], 1, "2026", span("2026, up to September", "2026 సెప్టెంబర్ వరకు"),
      [got("x:malaria-dengue-2026", "malaria_cases"), got("x:malaria-dengue-2026", "dengue_cases"), got("x:malaria-dengue-2026", "scrub_typhus_cases")],
      READ["x:malaria-dengue-2026"]["today_en"], READ["x:malaria-dengue-2026"]["today_te"], main="malaria_cases"),
    x("rayalaseema-fruit-prices-2026", "prices", "Low prices for bananas and sweet lime in Rayalaseema", "రాయలసీమలో అరటి, బత్తాయికి తక్కువ ధరలు", [CODE[d] for d in ("Kurnool", "Nandyal", "Anantapuramu", "Sri Sathya Sai", "YSR Kadapa", "Annamayya", "Chittoor")], 3, "2026", FRUIT_TIME,
      [got("x:rayalaseema-fruit-prices-2026", k) for k in ("banana_price", "sweet_lime_price", "onion_price")],
      READ["x:rayalaseema-fruit-prices-2026"]["today_en"], READ["x:rayalaseema-fruit-prices-2026"]["today_te"], main="banana_price"),
    x("town-waste", "waste", "Waste plants of the towns", "పట్టణాల వ్యర్థాల ప్లాంట్లు", ["s:28"], 2, None, span("November 2026", "2026 నవంబర్"),
      [press("waste_plants_approved", 106, "plants", "2026-11-11", "dc-waste-2026-11-11", ("About 60 of them are set up", "వీటిలో సుమారు 60 ఏర్పాటయ్యాయి")), got("x:town-waste", "waste_processed"), got("x:town-waste", "old_waste_cleared")],
      "106 plants for solid waste are approved; about 60 of them are set up. The figures for old waste differ: 83.91 of 85.90 lakh tonnes cleared (state, September 2025), 114 of 153 lakh tonnes processed (April 2026). In November 2026 the minister said that almost all of about 153 lakh tonnes was cleared.",
      "ఘన వ్యర్థాల కోసం 106 ప్లాంట్లు మంజూరయ్యాయి; వాటిలో సుమారు 60 ఏర్పాటయ్యాయి. పాత వ్యర్థాల లెక్కల్లో తేడా ఉంది: 85.90 లక్షల టన్నుల్లో 83.91 లక్షలు తొలగించారు (రాష్ట్రం, 2025 సెప్టెంబర్); 153 లక్షల టన్నుల్లో 114 లక్షలు శుద్ధి చేశారు (2026 ఏప్రిల్). సుమారు 153 లక్షల టన్నుల్లో దాదాపు మొత్తం తొలగించామని 2026 నవంబర్‌లో మంత్రి చెప్పారు.", main="waste_plants_approved"),
    x("floods-2024", "flood", "Roads damaged by rain and floods, 2024", "2024 వర్షాలు, వరదల్లో దెబ్బతిన్న రోడ్లు", ["s:28"], 2, "2024-07", span("July to September 2024", "2024 జూలై నుంచి సెప్టెంబర్ వరకు"),
      [f("road_repairs_planned", 1256, "works", "2024-12"), f("road_repairs_done", 567, "works", "2024-12")],
      "Heavy rain and floods from July to September 2024 damaged state highways and culverts. Of 1,256 repair works 567 were complete and 689 in progress when the survey was written. This entry speaks of roads only.",
      "2024 జూలై నుంచి సెప్టెంబర్ వరకు భారీ వర్షాలు, వరదల వల్ల రాష్ట్ర రహదారులు, కల్వర్టులు దెబ్బతిన్నాయి. సర్వే రాసే నాటికి 1,256 మరమ్మతు పనుల్లో 567 పూర్తయ్యాయి, 689 జరుగుతున్నాయి. ఈ వివరాలు రోడ్లకు మాత్రమే సంబంధించినవి."),
    x("cyclone-michaung", "cyclone", "Cyclone Michaung, December 2023", "మిచాంగ్ తుపాను, డిసెంబర్ 2023", ["s:28"], 2, "2023-12", {"en": "December 2023, repairs as of December 2024", "te": "2023 డిసెంబర్; మరమ్మతులు 2024 డిసెంబర్ నాటికి"},
      [f("road_repairs_sanctioned", 273, "works", "2024-12"), f("road_repair_money", 62, "crore rupees", "2024-12")],
      "The state sanctioned ₹62 crore for 273 repair works on state roads and culverts. This entry speaks of roads only; the survey does not list the districts.",
      "దెబ్బతిన్న రాష్ట్ర రహదారులు, కల్వర్టుల 273 మరమ్మతు పనులకు ప్రభుత్వం ₹62 కోట్లు మంజూరు చేసింది. ఈ వివరాలు రోడ్లకు మాత్రమే సంబంధించినవి; జిల్లాల జాబితా సర్వేలో లేదు."),
    x("anaemia", "health", "Anaemia in pregnant women", "గర్భిణుల్లో రక్తహీనత", ["s:28"], 2, None, span("2024-25, up to December 2024", "2024-25, డిసెంబర్ 2024 వరకు"),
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
