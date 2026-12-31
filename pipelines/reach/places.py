"""Facilities with positions for the minutes to help: OpenStreetMap joined with open lists of the government.

    PYTHONPATH=. python -m pipelines.reach.places work/ap.osm.pbf work/reach [EXTRA folder]
EXTRA may hold (what is missing is left out):
  pmgsy/<State>.zip   data/Facilities/<State>.zip of github.com/datameet/pmgsy-geosadak (copy of geosadak-pmgsy.nic.in/opendata)
  health.csv          "Geocoded Public Health Centres of India": district, sub-district hospitals, community and primary health centres with positions
  overture.parquet    pipelines/places/overture.py
Writes places.json {"kinds": {kind: [[lon, lat, en, te, source, district or null], ...]}, "sources": [...]} and coverage.json.

A name is shown only if it is a plain one: names of persons go (the place stays), lists without checked names give generic words only.
"""
from __future__ import annotations
import csv, json, re, struct, sys, zipfile
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path
import numpy as np
import osmium, shapely
from scipy.spatial import cKDTree
from pipelines.common.no_label import NoLabel
from pipelines.travel.along import OTHER_CARE, PERSON, names

RULES = NoLabel()
ROOT = Path(__file__).resolve().parents[2]
KINDS = ["care", "hospital", "hospital_emergency", "health_centre", "college_degree", "school_high", "station", "bus_station", "bank", "police", "fuel"]
SOURCES = {
    "src:osm": {"name": "OpenStreetMap", "url": "https://www.openstreetmap.org/copyright", "licence": "ODbL 1.0"},
    "src:health-directory": {"name": "All India Health Centres Directory (geocoded public health facilities)", "url": "https://data.gov.in/catalog/all-india-health-centres-directory", "licence": "Government Open Data License - India"},
    "src:overture-places": {"name": "Overture Maps, places", "url": "https://docs.overturemaps.org/attribution/", "licence": "CDLA-Permissive-2.0"},
    "src:pmgsy-facilities": {"name": "PMGSY Rural Connectivity Dataset, facilities", "url": "https://geosadak-pmgsy.nic.in/opendata/", "licence": "Government Open Data License - India",
                             "citation": "Ministry of Rural Development, 2022. PMGSY Rural Connectivity Datasets, https://geosadak-pmgsy.nic.in/opendata/. Published under India's Government Open Data License: https://data.gov.in/government-open-data-license-india"},
}
KM = 111.2                     # one degree of latitude; longitudes are shrunk before distances are taken
SHRINK = np.cos(np.radians(15.9))
RIM = 30 / KM
HOLDER = re.compile(PERSON.pattern + r"|\b(?:smt|late|kum)\b\.?", re.I)

I = re.I
NOT_CARE = re.compile(r"\bveter\w*|\bvet\b|\bpasu\b|live ?stock|\bayur\w*|\bunani\b|\bhom(?:oe|eo|oeo)\w*|\bsiddha\b|\bnaturo\w*|physio\w*|acupunct\w*|diagnost\w*|\bscans?\b|\blab\w*|medicals?$|medical (?:store|shop|hall)|pharmacy|"
                      r"\bhair\b|\bskin\w*|derma\w*|ferti\w*|\bivf\b|\brmp\b|\bclinic\w*|\bpoly ?clinic|\bbeauty\b|slimming|orthodon\w*|prostho\w*|\bnature cure|panchakarma|ayush(?=man| hosp.*ayur)|\bpet\b|cosmet\w*|aesthet\w*|\bpiles\b|optic\w*|netra\w*|nethra\w*|\beyes?\b|kanti|test tube|blood bank|\bdent\w*|rehabilitation|de-?addiction|పశు|కంటి|దంత|ఆయుర్వేద|హోమియో", I)
SUB = re.compile(r"\bsub[\s-]*(?:health[\s-]*)?cent(?:re|er)|\bs\.?h\.?c\b|\banm\b|wellness|dispensar", I)
PHC = re.compile(r"\b(?:u|e)?\.?p\.?h\.?c\b|p\.h\.c|(?:primary|public|urban|community)\s*(?:health|heath|helth)|\bprimary hos|health[\s-]*(?:care[\s-]*)?cent(?:re|er)|ప్రాథమిక ఆరోగ్య|ఆరోగ్య కేంద్ర", I)
CHC = re.compile(r"\bc\.?h\.?c\b|community\s*(?:health|heath|helth|hosp)|comm?unity health", I)
GOV_SURE = re.compile(r"\b(?:area|district|taluka?|civil|sub[- ]?district(?:ional)?|divisional|headquarters?)\s*(?:head ?quarters? |gov\w* )?hosp|general hosp\w*\W*(?:govt|gov)|(?:govt|gov\w*)\.?\W+(?:\w+\W+){0,2}?general hosp|\bg\.?g\.?h\b|\brims\b|\baiims\b|\bsvims\b|\besi\b.*hosp|"
                      r"(?:govt|gov\w*)\.?\W+(?:\w+\W+){0,3}?(?:maternity|children|mental|tb|chest|fever|teaching|medical college)|king george|\bswims\b", I)
GOV = re.compile(r"\b(?:govt|gov[er]*n?ment|goverment|govenment)\b.*(?:hosp|vaidya)|\b(?:hosp\w*)\W+(?:govt|government)|ప్రభుత్వ.*(?:ఆసుపత్రి|వైద్యశాల|హాస్పిటల్)", I)
SCHOOL = re.compile(r"\bhigh?\s*s?ch?o+l|high ?school|\bz\.?\s?p\.?\s?p?\.?\s?h\.?\s?(?:s\b|school)|\bzphs|secondary|\bg?h\.?s\.?s?\b|\bjawahar navodaya|\bnavodaya vidyalaya|kendriya vid|\bkgbv\b|kasturba|\bmodel school|ఉన్నత పాఠశాల|హైస్కూల్|matric", I)
NOT_HIGH = re.compile(r"\bprimary\b|\bm\.?p\.?(?:p|u\.?p)\.?\b|elementary|kinder|play ?school", I)
DEGREE = re.compile(r"\bdegree\b|\bdegre\b|\barts\b|\bscience\b|\bcommerce\b|autonomous|\bpg\b|\bp\.g\b|post ?graduate|first grade college|\bmahila (?:kalasala|college)|women'?s college|డిగ్రీ|\buniversity\b", I)
NOT_DEGREE = re.compile(r"\b(?:junior|jr|inter\w*|polytechnic|iti|i\.t\.i|nursing|b\.? ?ed|d\.? ?ed|education|engineering|engg|technolog\w*|medical|dental|pharma\w*|law|agricultur\w*|veterinary|horticult\w*|fisher\w*|pre university|puc?|ground|hostel|"
                        r"gate|statue|block|canteen|library|department|school|para ?medical|homoe\w*|ayurved\w*|management|vocational|tutorial|coaching|study cent\w*|administrative|office|bus stop|stadium)\b|\bi?iits?\b", I)
NOT_POLICE = re.compile(r"\boffice|\bs\.?p\.? off|control room|quarters|colony|training|college|\bcell\b|enforcement|outpost|out post|check ?post|chec?k ?post|headquarters|welfare|parade|ground|\bmess\b|canteen|commiss|excise|\bacp\b|\bdsp\b|\bsdpo\b|\bbooth|traffic control|\bcamp\b", I)
BANKS = [("State Bank of India", r"\bs\.?b\.?i\b|state ?bank"), ("Andhra Pradesh Grameena Bank", r"grame?e?na|gramin|\bapgv?b|\bapgb|vikas bank|\bcggb|saptag|saptha"), ("Union Bank of India", r"union ?bank|andhra ?bank|corporation ?bank"), ("Canara Bank", r"canara|syndicate"),
         ("Indian Overseas Bank", r"overseas|\biob\b"), ("Indian Bank", r"indian ?bank|allahabad"), ("Bank of Baroda", r"baroda|vijaya ?bank|dena bank"), ("Bank of India", r"^bank ?of ?india"), ("Central Bank of India", r"central ?bank"), ("Punjab National Bank", r"punjab ?national|\bpnb\b|oriental"),
         ("HDFC Bank", r"hdfc"), ("ICICI Bank", r"icici"), ("Axis Bank", r"\baxis\b"), ("Karur Vysya Bank", r"karur|\bkvb\b"), ("UCO Bank", r"\buco\b"), ("Kotak Mahindra Bank", r"kotak|\bing\b"), ("IDBI Bank", r"idbi"), ("Federal Bank", r"federal"), ("Bandhan Bank", r"bandhan"), ("Cooperative bank", r"co[\s-]*op|society|\bpacs\b|dccb|\bdcc\b")]
BANKS = [(n, re.compile(p, I)) for n, p in BANKS]
OILS = [(n, re.compile(p, I)) for n, p in [("Indian Oil", r"indian ?oil|\biocl?\b"), ("HP", r"\bhp(?:cl)?\b|hindustan p"), ("Bharat Petroleum", r"bharat ?p|\bbpcl?\b"), ("Nayara", r"nayara|essar"), ("Jio-bp", r"jio|reliance"), ("Shell", r"\bshell\b")]]


SPECIAL = re.compile(r"mental|psychiat|\bt\.?b\b|chest|fever|cancer|matern|children|\bmch\b|\bent\b|infectious|leprosy|victoria|\bvims\b", I)      # counted on their own in the official table
# For one kind of patient or illness: never the "nearest government hospital" for everybody. It stays in the wider kind "any hospital", under a name that says what it is for.
ONE_KIND = re.compile(r"matern|\bwom[ae]n|\bmother|\bchild|\bmch\b|paediat|pediat|\beyes?\b|ophthal|\bdent|\bent\b|mental|psychiat|\bt\.?b\b|tubercul|\bchest\b|lepro|cancer|oncolog|\bfever\b|infectious|ప్రసూతి|మాతా|శిశు|పిల్లల|క్షయ|కుష్ఠు|క్యాన్సర్|మానసిక", I)
CLOSED = re.compile(r"\besi\b|\be\.s\.i|railway|\bport hosp|\bjail\b|prison|\bpolice\b|steel plant|\bntpc\b|dispensar", I)                                     # not open to everybody
BAD_CARE = {"ophthalmology", "dentist", "dental", "dentistry", "orthodontics", "dermatology", "fertility", "physiotherapy", "ayurveda", "homeopathy", "unani", "siddha", "naturopathy", "veterinary", "optometry", "pharmacy", "diagnostic_radiology", "plastic_surgery", "trichology", "acupuncture", "laboratory", "pathology", "radiology"}


def brand(kind: str, text: str) -> str:
    return next((n for n, p in (BANKS if kind == "bank" else OILS if kind == "fuel" else []) if p.search(text)), "")


def care(text: str) -> set[str]:
    """Kinds that the words of a hospital or health centre stand for."""
    if NOT_CARE.search(text) or OTHER_CARE.search(text): return set()
    if CLOSED.search(text): return {"hospital"}
    if re.search(r"ground|campus|^old rims|\bunit\b|philadelphia|hostel", text, I): return set()
    if ONE_KIND.search(text) and not PHC.search(CHC.sub(" ", text)): return {"hospital"}
    if CHC.search(text): return {"hospital", "health_centre", "care"}
    if SUB.search(text): return set()
    if PHC.search(text): return {"health_centre"}
    if GOV_SURE.search(text): return {"hospital", "care"}
    return {"hospital"}


def of_osm(t: dict) -> set[str]:
    if t.get("disused") == "yes" or t.get("abandoned") == "yes" or any(k.startswith(("disused:", "abandoned:")) for k in t) or t.get("operational_status") in ("closed", "non_operational"): return set()
    a, h = t.get("amenity"), t.get("healthcare")
    n = " ".join(t.get(k, "") for k in ("name", "name:en", "name:te", "official_name", "alt_name")).strip()
    out: set[str] = set()
    if a == "hospital" or h == "hospital":
        out = care(n)
        s = {x.strip() for x in t.get("healthcare:speciality", "").split(";") if x.strip()}
        if s and s <= BAD_CARE: out = set()
        STAT["hospital in OpenStreetMap, state and rim"] += 1
        if "hospital" in out and "care" not in out and GOV.search(n) and not ONE_KIND.search(n): out.add("government?")
        if t.get("emergency") == "yes" and "hospital" in out: out.add("hospital_emergency")
    elif a in ("clinic", "health_post", "doctors") or h in ("centre", "yes"):
        out = care(n)
        if "health_centre" not in out: out = set()
        if out and t.get("operator:type") == "private" and not PHC.search(n): out = set()
    if a in ("college", "university") and (not NOT_DEGREE.search(n) or re.search(r"\bdegree\b", n, I) and not re.search(r"ground|hostel|\bstop\b|b\.? ?ed", n, I)) and (a == "university" and re.search("universit", n, I) or DEGREE.search(n)): out.add("college_degree")
    if a in ("school", "college"):
        g = re.fullmatch(r"[^0-9]*\d+\s*-\s*(\d+)", t.get("grades", ""))
        if g and int(g[1]) >= 10 or SCHOOL.search(n) and not (NOT_HIGH.search(n) and "secondary" not in n.lower()): out.add("school_high")
    if t.get("railway") in ("station", "halt") and t.get("station") not in ("subway", "light_rail", "monorail") and t.get("usage") != "freight": out.add("station")
    if a == "bus_station" and n and not re.search(r"\bstops?\b|shelter|\bauto\b|\btaxi\b", n, I): out.add("bus_station")       # nameless ones are nearly always a roadside shelter
    if a in ("bank", "atm") or t.get("atm") == "yes" and a == "bank": out.add("bank" if a == "bank" else "atm")
    if a == "police" and not NOT_POLICE.search(n): out.add("police")
    if a == "fuel": out.add("fuel")
    return out


STAT: Counter = Counter()
ALL: list = []            # every place of the directory: kind, folded name, stated position, row maker
FILLED: list = []
LEFT: list = []
LOST: list = []           # places of the directory whose own position cannot be used


def flag(kind: str, name: str, t: dict) -> str:
    """What the official number does not count."""
    if kind == "health_centre": return "chc" if CHC.search(name) else "urban" if re.search(r"urban|\buphc|\beuphc|colony|\bward\b", name, I) else ""
    if kind == "care": return "special" if SPECIAL.search(name) else ""
    if kind == "bank": return "atm" if t.get("amenity") == "atm" or re.search(r"\batm\b", name, I) else ""
    if kind == "college_degree": return "" if re.search(r"\bgov|\bgdc\b", name, I) else "private?"
    if kind == "station": return "halt" if t.get("railway") == "halt" else ""
    return ""


def n_all(t: dict) -> str:
    return " ".join(t.get(k, "") for k in ("name", "name:en", "name:te"))


def osm(src: Path, near) -> dict[str, list]:
    rows = defaultdict(list)
    for o in osmium.FileProcessor(str(src)).with_locations().with_areas().with_filter(osmium.filter.KeyFilter("amenity", "healthcare", "railway")):
        s = o.type_str()
        if s == "r": continue
        t = {x.k: x.v for x in o.tags}
        kinds = of_osm(t)
        if not kinds or RULES.verdict(t).drop: continue
        if s == "n": pts = [(o.location.lon, o.location.lat)]
        elif s == "a": pts = [(n.lon, n.lat) for r in o.outer_rings() for n in r if n.location.valid()]
        else:
            pts = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
            if len(pts) > 3 and pts[0] == pts[-1]: continue        # comes again as an area
        if not pts: continue
        x, y = np.mean(pts, axis=0)
        if not shapely.contains_xy(near, x, y): continue
        en, te = names(t)
        for k in kinds:
            e, l = en, te
            if k in ("bank", "atm", "fuel"):
                e = brand("fuel" if k == "fuel" else "bank", " ".join([en, t.get("brand", ""), t.get("operator", "")])) or (en if k != "fuel" else ""); l = te if en == e else ""
            if HOLDER.search(e + " " + l) or k == "fuel" and not brand("fuel", e): e = l = ""
            if k.startswith("hospital") and not e and not l: STAT[f"{k}: left out, no name to show"] += 1; continue
            rows[k].append([float(x), float(y), e, l, "src:osm", "care" if k == "hospital" and "care" in kinds else "gov" if k == "hospital" and GOV.search(n_all(t)) and not ONE_KIND.search(n_all(t)) else flag("bank" if k == "atm" else k, en + " " + te, t)])
    return rows


def pmgsy(folder: Path, near) -> dict[str, list]:
    """Rural facilities (2018 to 2022). Only a description in free words, no checked name: generic words go in, everything else is dropped."""
    rows = defaultdict(list)
    for z in sorted(folder.glob("*.zip")):
        with zipfile.ZipFile(z) as f: dbf, shp = (f.read(next(n for n in f.namelist() if n.endswith(e))) for e in (".dbf", ".shp"))
        n, head, size = struct.unpack("<IHH", dbf[4:12]); fields, p, o = {}, 32, 1
        while dbf[p] != 13: fields[dbf[p:p + 11].split(b"\0")[0].decode()] = (o, dbf[p + 16]); o += dbf[p + 16]; p += 32
        q = 100
        for i in range(n):
            length = struct.unpack(">I", shp[q + 4:q + 8])[0] * 2
            xy = struct.unpack("<2d", shp[q + 12:q + 28]) if struct.unpack("<I", shp[q + 8:q + 12])[0] == 1 else None
            q += 8 + length
            if not xy or not shapely.contains_xy(near, *xy): continue
            get = lambda k: dbf[head + i * size + fields[k][0]:][:fields[k][1]].decode("utf-8", "replace").strip()
            text, group = get("FAC_DESC"), get("FAC_CATEGO")
            if not RULES.name_ok(text): continue
            for k, name in rural(group, re.sub(r"[^a-z&. ]", " ", text.lower())): rows[k].append([*xy, name, "", "src:pmgsy-facilities", flag(k, name if k != "college_degree" else text, {})])
    return rows


def rural(group: str, d: str) -> list[tuple[str, str]]:
    j = re.sub(r"[ .]", "", d)
    if group == "Medical":
        if re.search(r"^v|vet|vert|vit[ae]n|vatern|vaten|veer?t|etern|animal|cattle|live|stock|stand|gopal|pas[hu]u|rlu|sub|anm|ayur|ayush|homeo|homoeo|unani|dispens|dental|eye|wellness|anganwad|medicalshop|medicalstore|milk|office|building$(?<!phcbuilding)|rmp|clinic|firstaid|blood|lab|private(?!hosp)", j): return []
        if re.search(r"^chc|chc$|comm?unity", j): return [("health_centre", "Community health centre")]
        if re.search(r"^u?phc|phc|^ph(?:centre|center)|pr[aeiy]*m[ae]?[nr]*[eiyar]*(?:h|c|$)|publichealth|h[ea]*l?th(?:care)?cent|h[ea]*lth$", j): return [("health_centre", "Primary health centre")]
        return []
    if group == "Education":
        out = []
        if re.search(r"degre|dcollege$|artsand|artsc", j) and not re.search(r"b\.?ed\b|d\.?ed\b", d): out.append(("college_degree", "Government degree college" if re.search("gov", j) else ""))
        if re.search(r"high?s?ch?|hi[gh]+s|hei?gh|z+i?l+a?h?\w*par\w*sc|z[po]p?h|zphs|zpschool|second|scondary|modelschool|kgbv|kasturi?ba|residentialschool|ashram(?!.*primary)|hschool|navodaya|gurukul", j) and not re.search(r"primary|m[pg]p|mpup|upschool|highereduc", j) and not re.search(r"degre", j):
            out.append(("school_high", "ZP High School" if re.search(r"^z", j) else "High school"))
        return out
    if group == "Transport/Admin":
        if re.search(r"polic", j): return [] if NOT_POLICE.search(d) else [("police", "Police station")]
        if re.search(r"petrol|fuel|filling|bunk|\bdiesel|indianoil|hpgas(?!ag)", j) and not re.search("lpg|gasag|office", j): return [("fuel", brand("fuel", d))]
        if re.search(r"bank|^sbi|apgvb|apgb", j) and not re.search(r"postal|post|milk|seed|blood|atm$|bankcolony|society|pacs|paymentsbank|customer|csp|mitra|kiosk", j): return [("bank", brand("bank", d))]
        if re.search(r"railwaystation|railstation", j): return [("station", "")]
        if re.search(r"rtc|busdepot|buscomplex", j): return [("bus_station", "")]
    return []


def fold(s: str) -> str:
    """Spelling of a settlement without the usual variants."""
    s = re.sub(r"\(.*?\)|\b(?:chc|phc|uphc|ah|dh|sdh|ggh|th|area|dist\w*|sub|divisional|community|primary|health|cent(?:re|er)|hosp\w*|govt|government|general|teaching|rims|mch|gmc|ufwc|new|old|the|mandal|rural|urban|town|headquarters?)\b|\s[ivx]+$", " ", s.lower())
    s = re.sub(r"[^a-z]", "", s)
    for a, b in (("th", "t"), ("dh", "d"), ("bh", "b"), ("gh", "g"), ("kh", "k"), ("ph", "p"), ("ch", "c"), ("sh", "s"), ("ksh", "x"), ("w", "v"), ("ee", "i"), ("oo", "u"), ("y", "i"), ("z", "j")): s = s.replace(a, b)
    return re.sub(r"e$", "i", re.sub(r"(.)\1+", r"\1", s))


def like(a: str, b: str) -> bool:
    return bool(a and b) and (a == b or min(len(a), len(b)) >= 5 and (a.startswith(b) or b.startswith(a)) or SequenceMatcher(None, a, b).ratio() >= .84)


def settlements(src: Path) -> tuple[list, cKDTree]:
    out = []
    for o in osmium.FileProcessor(str(src), osmium.osm.NODE).with_filter(osmium.filter.KeyFilter("place")):
        n = o.tags.get("name:en") or o.tags.get("name")
        if n and o.tags["place"] in ("city", "town", "village", "suburb", "hamlet", "neighbourhood", "quarter"): out.append([o.location.lon, o.location.lat, fold(n)])
    for f in [ROOT / "out/units/towns.json", ROOT / "out/units/mandals.json", *(ROOT / "out/units/villages").glob("*.json")]:
        out += [[*u["centre"], fold(u["name"]["en"])] for u in json.loads(f.read_text("utf-8"))["units"] if u.get("centre")]
    out = [r for r in out if r[2]]
    return out, cKDTree(flat(out))


def at_seat(m: str, heads: set[str]) -> bool:
    return m in heads or len(m) >= 5 and any(like(m, h) for h in heads)


def seats() -> list:
    """Towns and mandals: [x km, y km, folded name]."""
    return [[u["centre"][0] * SHRINK * KM, u["centre"][1] * KM, fold(u["name"]["en"])] for f in ("towns", "mandals") for u in json.loads((ROOT / f"out/units/{f}.json").read_text("utf-8"))["units"] if u.get("centre")]


SHORT = {"buci": "Buchireddypalem", "muncingput": "Munchingi Puttu", "ckpali": "Chennekothapalle", "jmadugu": "Jammalamadugu", "lrpali": "Lakkireddypalle", "pvpalem": "Pittalavanipalem", "ipalem": "Yerragondapalem", "rcodavaram": "Rampachodavaram", "rlikodur": "Koduru", "aruku": "Araku Valley", "skota": "Srungavarapukota", "citor": "Chittoor", "rajolu": "Razole"}      # as the directory writes them
BIG = re.compile(r"general|\bggh|medical|\bsvims|\brims|king george|\bfever|matern|district", I)
GENERAL = re.compile(r"\bggh\b|gov\w*\.? general hosp", I)
# The directory gives this hospital of the old Krishna district a position in Vizianagaram, 270 km away; OpenStreetMap has it at its true place.
MISPLACED = {("s_t_h", fold("Gudiwada"))}
# Districts of today that the districts of the directory (before 2022) were divided into.
OLD = {"Srikakulam": "519 743 521", "Vizianagaram": "521 743", "Vishakapatnam": "520 744 745", "East Godavari": "505 746 747 745 791", "West Godavari": "523 748 505 791", "Krishna": "510 749 748",
       "Guntur": "506 750 751", "Prakasam": "517 790 750 515", "Nellore": "515 752", "Chittoor": "503 752 753", "Cuddapah": "504 753 752", "Anantapur": "502 754", "Kurnool": "511 755"}
TYPES = {"chc": "Community health centre", "s_t_h": "Area hospital", "dis_h": "District hospital", "phc": "Primary health centre"}


def directory(file: Path, near, src: Path) -> dict[str, list]:
    """Government list of 2016 to 2018. Its positions hold errors: one counts only if a settlement of the facility's name lies within 7 km."""
    where, tree = settlements(src); heads = seats()
    rows, seen, bad = defaultdict(list), defaultdict(list), []
    with open(file, encoding="utf-8-sig", errors="replace", newline="") as f: all_rows = [r for r in csv.DictReader(f) if r["Facility Type"] in TYPES]
    all_rows.sort(key=lambda r: r["State Name"].endswith("Old"))          # the list of the undivided state only fills gaps
    for r in all_rows:
        try: x, y = float(r["Longitude"]), float(r["Latitude"])
        except ValueError: continue
        if not shapely.contains_xy(near, x, y): continue
        raw, k = r["Facility Name"].strip(), r["Facility Type"]
        me = fold(raw); me = fold(SHORT[me]) if me in SHORT else me
        text = f"{raw} {TYPES[k]}"
        if (k, me) in MISPLACED: continue
        if not me or not RULES.name_ok(raw) or NOT_CARE.search(raw) or OTHER_CARE.search(raw) or CLOSED.search(raw): continue
        one = k != "phc" and bool(ONE_KIND.search(raw))
        kind = "health_centre" if k == "phc" else "hospital" if one else "care"
        p = np.array([x * SHRINK * KM, y * KM])
        old = r["State Name"].endswith("Old"); ALL.append((kind, me, p))
        if old and any(like(me, m) and np.hypot(*(q - p)) < 40 for m, q in seen[k]): continue
        fine = any(like(me, where[i][2]) for i in tree.query_ball_point(p, 7))
        far = [float(np.hypot(a - p[0], b - p[1])) for a, b, m in heads if m == me]
        if far and 20 < min(far) < 90: fine = False            # the name of a mandal or town, but the position is at another place of that name
        exact = min(len(re.sub(r"0{3,}\d$|9{3,}\d?$", "", v).rstrip("0").split(".")[-1]) for v in (r["Longitude"], r["Latitude"])) >= 2
        if one:                                                # "MCH Adoni" stands beside "AH Adoni": taken for one place, it would hide the hospital for everybody
            STAT["directory: for one kind of patient, only in any hospital"] += 1
            if fine and exact: rows[kind].append(entry(k, raw, x, y))
            continue
        if not fine or not exact:
            LOST.append((kind, me, p, k, raw, r["District Name"])); bad.append((k, raw, r["District Name"], "position not near a settlement of this name" if not fine else "position too rough")); STAT[f"directory: {k} left out, position in doubt"] += 1; continue
        seen[k].append((me, p))
        rows[kind].append(entry(k, raw, x, y, r["Location Type"]))
        if k == "chc": rows["health_centre"].append(rows[kind][-1][:5] + ["chc"])
    globals()["DOUBT"], globals()["WHERE"] = bad, (where, tree)
    return rows


def entry(k: str, raw: str, x: float, y: float, urban: str = "") -> list:
    plain = re.sub(r"\s+", " ", re.sub(r"\b(?:CHC|PHC|AH|DH|SDH|TH|Area Hosp\w*|District Hosp\w*|Community Health Cent\w*|Primary Health Cent\w*)\b|[(),.]", " ", raw, flags=I)).strip()
    plain = re.sub(r"\bAPVVP\b", "", plain).strip()
    plain = plain.title() if plain.isupper() or plain.islower() else plain
    sure = re.search(r"\bGGH\b|general hosp|\bRIMS\b|\bKing George|\bSVRR|medical college", raw, I)
    name = (re.sub(r"\s+TH\b|\bTH\s+(?=[A-Z])", " ", raw).strip() if sure else f"{TYPES[k]}, {plain}") if plain and not HOLDER.search(raw) else TYPES[k]
    if k != "phc" and ONE_KIND.search(raw):
        name, plain = raw, re.sub(r"\s+", " ", re.sub(r"\bMCH\b|\bTH\b", " ", plain, flags=I)).strip()
        if re.search(r"\bMCH\b", raw, I): name = "Mother and child hospital" + (f", {plain}" if plain else "")
    kind = "health_centre" if k == "phc" else "care"
    return [x, y, name, "", "src:health-directory", "urban" if k == "phc" and re.search(r"\bu\.?p?h\.?c|urban|colony|ufwc|pp unit", raw, I) else "special" if kind == "care" and SPECIAL.search(raw) else ""]


def rescue(proof: dict[str, list]) -> dict[str, list]:
    """A place of the directory without a usable position gets the one of a health centre or government hospital that another list shows, without a telling name, in the settlement of that name."""
    where, tree = WHERE; rows, done, heads = defaultdict(list), set(), seats()
    for kind, me, p, k, raw, district in LOST:
        pts = proof.get(kind, [])
        near_by = sorted((float(np.hypot(where[i][0] * SHRINK * KM - p[0], where[i][1] * KM - p[1])), i) for i in tree.query_ball_point(p, 80) if like(me, where[i][2]) and (where[i][2] == me or len(me) > 7))
        near_by.sort(key=lambda a: (where[a[1]][2] != me, a[0]))
        spot = [np.array([a, b]) for a, b, m in heads if m == me] or [np.array([a, b]) for a, b, m in heads if len(me) > 6 and like(me, m) and np.hypot(a - p[0], b - p[1]) < 150]
        if len(spot) > 1:          # of two of one name the nearer one, with the mandal around it
            first = min(spot, key=lambda q: np.hypot(*(q - p))); spot = [q for q in spot if np.hypot(*(q - first)) < 15]
        if not spot and near_by: spot = [flat([where[near_by[0][1]]])[0]]
        if not pts or not spot or (kind, me, district) in done: continue
        t = cKDTree(flat(pts)); d, j = min(zip(*t.query(np.array(spot))))
        if d > (5 if k == "dis_h" else 2.5): continue
        done.add((kind, me, district)); row = entry(k, raw, *pts[j][:2]); row[4] += "+" + pts[j][4]; rows[kind].append(row)
        if k == "chc": rows["health_centre"].append(row[:5] + ["chc"])
        STAT[f"directory: {k} placed with another list"] += 1
    return rows


OV_OUT = re.compile(r"mitra|customer|\bcsp\b|\bkiosk|training|zonal|regional off|head office|\bcredit\b|\bloan|insur|securit|finance|gold", I)


def overture(file: Path, near) -> dict[str, list]:
    """Companies' lists behind a map. Only places the makers are fairly sure of, whose own name says what they are."""
    import pyarrow.parquet as pq
    t = pq.read_table(file, columns=["names", "basic_category", "confidence", "geometry", "operating_status"])
    xy = shapely.get_coordinates(shapely.from_wkb(t["geometry"].to_pylist())); ok = shapely.contains_xy(near, xy)
    rows, pile = defaultdict(list), Counter()
    cand = []
    for i, (n, c, s, live) in enumerate(zip(*(t[x].to_pylist() for x in ("names", "basic_category", "confidence", "operating_status")))):
        n = (n or {}).get("primary") or ""
        if not ok[i] or (s or 0) < .5 or live in ("permanently_closed", "temporarily_closed") or not n or not RULES.name_ok(n): continue
        k = None
        if c in ("bank_or_credit_union", "atm", "financial_service"):
            if s >= .6 and brand("bank", n) and not OV_OUT.search(n): k = "bank"
        elif c in ("hospital", "health_care", "specialized_health_care", "government_office"):
            if s >= .6 and not ONE_KIND.search(n) and (GOV.search(n) or GOV_SURE.search(n) or CHC.search(n)) and "care" in care(n) | ({"care"} if GOV.search(n) and care(n) == {"hospital"} else set()): k = "government?"
        elif c == "gas_station":
            if s >= .7 and brand("fuel", n): k = "fuel"
        elif c == "police_station":
            if re.search(r"police ?st|\bps\b", n, I) and not NOT_POLICE.search(n): k = "police"
        elif c in ("high_school", "place_of_learning", "college_university", "elementary_school", "education", "educational_service", "specialty_school") and s >= .6:
            if DEGREE.search(n) and (not NOT_DEGREE.search(n) or re.search(r"\bdegree\b", n, I) and not re.search(r"b\.? ?ed", n, I)): k = "college_degree"
            elif SCHOOL.search(n) and not NOT_HIGH.search(n): k = "school_high"
        if k: cand.append((k, n, c, tuple(xy[i]))); pile[k, tuple(xy[i].round(5))] += 1
    for k, n, c, p in cand:
        if pile[k, tuple(np.round(p, 5))] >= 5: STAT[f"overture: {k} left out, five or more on one point"] += 1; continue      # the middle of a town or postal area, not a place
        en = re.sub(r"\s+", " ", n).strip()[:70] if not re.search(r"[^\x00-\u024f\u2013\u2019]", n) else ""
        f = flag(k, n, {"amenity": "atm" if c == "atm" else ""})
        if k in ("bank", "fuel"): en = brand(k, n)
        if HOLDER.search(n): en = ""
        rows[k].append([float(p[0]), float(p[1]), en, "", "src:overture-places", f])
    return rows


def flat(rows) -> np.ndarray:
    return np.array([[r[0] * SHRINK * KM, r[1] * KM] for r in rows]).reshape(-1, 2)


def word(s: str) -> str:
    return re.sub(r"[^a-z\u0c00-\u0c7f]", "", re.sub(r"\b(the|sri|shri|govt|government|of|and)\b", "", s.lower()))


GENERIC = {word(x) for x in ("", "High school", "ZP High School", "Primary health centre", "PHC", "Community health centre", "CHC", "Government hospital", "Area hospital", "District hospital", "Police station", "Government degree college", "Bank", "ATM", "Hospital", "School", "Bus station", "Bus stand", "Degree college")}
NEAR = {"hospital": .3, "health_centre": 1.5, "care": 2.0, "station": .7, "bus_station": .3, "police": .4}      # km, between two lists


def join(kind: str, base: list, more: list, within: float) -> list:
    """Adds to base what is not there yet. Same place: no contradiction of names within `within` km, or the same telling name within 1.5 km."""
    out = [list(r) for r in base]
    more = sorted(more, key=lambda r: (word(r[2]) in GENERIC, r[0], r[1]))
    if not more: return out
    tree = cKDTree(flat(out)) if out else None
    old = tree.query_ball_point(flat(more), 8 if kind in ("care", "health_centre") else 1.5) if out else [[] for _ in more]
    cells, first, size = defaultdict(list), len(out), 8 if kind in ("care", "health_centre") else 1.5
    for r, hits in zip(more, old):
        p = np.array([r[0] * SHRINK * KM, r[1] * KM]); c = (int(p[0] // size), int(p[1] // size)); w = word(r[2])
        hits = list(hits) + [i for a in (-1, 0, 1) for b in (-1, 0, 1) for i in cells[c[0] + a, c[1] + b]]
        best = None
        for i in hits:
            d = float(np.hypot(*(flat([out[i]])[0] - p))); v = word(out[i][2])
            telling = v not in GENERIC and w not in GENERIC
            if kind in ("care", "health_centre"):       # their names are names of settlements: the same one within 8 km is one place
                a, b = fold(r[2]), fold(out[i][2]); big = [bool(BIG.search(z)) for z in (r[2], out[i][2])]
                if kind == "care" and d <= 2.5 and all(GENERAL.search(z) for z in (r[2], out[i][2])) and not (a and b): same = True        # one general hospital, once with and once without its town
                elif kind == "care" and d <= 5 and any(m in w1 for m, w1 in ((a, b), (b, a)) if len(m) >= 6): same = True
                elif kind == "care" and not any(big): same = d <= 3 or a == b and d <= 8 or not (a and b) and d <= 3.2
                else: same = d <= (.15 if kind == "care" and all(big) and not SPECIAL.search(r[2] + out[i][2]) else .1) or a and a == b and d <= 8 or like(a, b) and d <= 3 or not (a and b) and d <= within
            else: same = d <= .06 and (v == w or not telling) or d <= (within if i < first or kind in ("health_centre", "care") else min(within, .3)) and not (telling and v != w) or telling and v == w and d <= (1.5 if kind not in ("bank", "fuel") else .5)
            if same and (best is None or d < best[0]): best = (d, i)
        if best:
            q = out[best[1]]
            if kind in ("care", "health_centre") and best[0] > .3 and r[4] == "src:osm" and q[4].startswith("src:health"): q[0], q[1] = r[0], r[1]       # mapped by hand from pictures: nearer to the truth
            q[4] = "+".join(dict.fromkeys((q[4] + "+" + r[4]).split("+")))
            if word(q[2]) in GENERIC and w not in GENERIC or not q[2]: q[2] = r[2]
            q[3] = q[3] or r[3]
            if kind == "bank" and not r[5] or kind == "health_centre" and r[5]: q[5] = r[5]
        else:
            cells[c].append(len(out)); out.append(list(r))
    return out


def once(kind: str, rows: list) -> list:
    """The same place as a point and as an outline inside OpenStreetMap."""
    return join(kind, [], rows, {"station": .7, "fuel": .06, "bus_station": .2, "health_centre": .5, "care": 1.0, "college_degree": .3, "school_high": .15}.get(kind, .08))


LIKE = {"care": lambda f: f != "special", "health_centre": lambda f: f == "", "college_degree": lambda f: f == "", "bank": lambda f: f != "atm", "station": lambda f: f != "halt"}       # what the official number counts


OVER = {"care": "More on the map than in the table: raised to this rank after the count, or two entries of the lists for one place.",
        "health_centre": "More on the map than in the table: urban health centres that do not say so in their name, or centres opened or moved since.",
        "police": "More on the map than in the table: traffic, women's or railway police stations, or one station entered twice."}


def middle(src: Path, care_rows: list, vague: list, home) -> list:
    """The rest of the directory's community health centres and larger hospitals: at the one town or mandal seat of that name in the old district.
    A "Government Hospital" of the map within 3 km gives the position; otherwise it is the middle of the settlement, and the name says so."""
    load = lambda f: json.loads(f.read_text("utf-8"))["units"]
    towns, mandals = load(ROOT / "out/units/towns.json"), load(ROOT / "out/units/mandals.json")
    villages = [u for f in (ROOT / "out/units/villages").glob("*.json") for u in load(f) if not u.get("approximate")]
    spots = [[*u["centre"], fold(u["name"]["en"]), t] for t, g in ((0, towns), (3, villages)) for u in g if u.get("centre")]
    for o in osmium.FileProcessor(str(src), osmium.osm.NODE).with_filter(osmium.filter.KeyFilter("place")):
        n, t = o.tags.get("name:en") or o.tags.get("name"), {"city": 1, "town": 1, "village": 2}.get(o.tags["place"])
        if n and t: spots.append([o.location.lon, o.location.lat, fold(n), t])
    at = flat(spots); have = [(fold(r[2]), home(r)) for r in care_rows]
    out, done, gov = [], set(), cKDTree(flat(vague))
    for kind, me, p, k, raw, old in LOST:
        ids = {"d:" + i for i in OLD.get(old.strip(), "").split()}
        if kind != "care" or not ids or not me or (me, old) in done: continue
        done.add((me, old))
        if any(h in ids and m and (like(me, m) or min(len(m), len(me)) >= 6 and (m in me or me in m)) for m, h in have): continue
        heads = [u for g in (towns, mandals) for u in g if u.get("centre") and like(me, fold(u["name"]["en"])) and home([*u["centre"]]) in ids]
        exact = [u for u in heads if fold(u["name"]["en"]) == me]; heads = exact or heads
        h = flat([u["centre"] for u in heads])
        if not heads or np.ptp(h, axis=0).max() > 15: LEFT.append((raw, old, "no town or mandal seat of this name" if not heads else "more than one seat of this name")); continue
        want = {fold(u["name"]["en"]) for u in heads} | {me}
        found = [i for i, r in enumerate(spots) if r[2] in want and np.hypot(*(at[i] - h[0])) < 20]
        found = [i for i in found if spots[i][3] == min(spots[j][3] for j in found)]
        if not found or np.ptp(at[found], axis=0).max() > 4: LEFT.append((raw, old, "no settlement of this name" if not found else "more than one settlement of this name")); continue
        i = found[0]; d, j = gov.query(at[i])
        x, y = vague[j][:2] if d <= 3 else spots[i][:2]
        row = entry(k, heads[0]["name"]["en"], x, y)
        if d <= 3: row[4] += "+src:osm"
        else: row[2] += " (position approximate)"
        out.append(row); FILLED.append((row[2], old, spots[i][3]))
    return out


def rank(rows: list, care_rows: list, centres: list) -> tuple[list, list]:
    """A plain "Government Hospital" is a hospital of the higher level or a primary health centre: the lists of the government decide.
    Returns what stays in `hospital` and what must join `care`."""
    stay, up = [], []
    ct, pt, far = cKDTree(flat(care_rows)), cKDTree(flat(centres)), cKDTree(flat(rows))
    lost = [(me, p) for kind, me, p, *_ in LOST if kind == "care"]; phc = defaultdict(list)
    for kind, me, p in ALL:
        if kind == "health_centre": phc[me].append(p)
    for r, p in zip(rows, flat(rows)):
        if r[5] == "care": continue                                   # comes back with the whole kind
        if r[5] != "gov": stay.append(r); continue
        me = fold(r[2])
        if ct.query(p)[0] <= 3 or any(like(me, c) or min(len(me), len(c)) >= 6 and (me in c or c in me) for i in ct.query_ball_point(p, 8) for c in [fold(care_rows[i][2])]): STAT["Government Hospital: is a place of care"] += 1
        elif me and any(like(me, m) and np.hypot(*(q - p)) < 80 for m, q in lost): up.append(r[:5] + [""]); STAT["Government Hospital: care, by its name in the directory"] += 1
        elif pt.query(p)[0] <= 2.5 or me and any(np.hypot(*(q - p)) < 40 for q in phc.get(me, [])): STAT["Government Hospital: is a health centre"] += 1
        else: stay.append(r[:5] + ["left"]); STAT["Government Hospital: rank unknown, stays in hospital"] += 1
    return stay, up


def coverage(places: dict, ids, official: dict) -> dict:
    out = {}
    def line(m, n):
        s = round(m / n, 3) if n else None
        return {"mapped": m, "official": n, "share": s, "verdict": "unknown" if s is None else "full" if s >= .9 else "partly" if s >= .5 else "none"}
    for k, rows in places.items():
        o = official.get(k) or {}
        got = [r for r in rows if r[6] and LIKE.get(k, lambda f: True)(r[5])]
        by, all_in = Counter(r[6] for r in got), sum(1 for r in rows if r[6])
        d = o.get("districts") or {}
        known = [i for i in ids if d.get(i)]
        out[k] = {"state": line(len(got), o.get("state")), "all_in_state": all_in, "districts": {i: line(by[i], d.get(i)) for i in sorted(ids)}, "what": o.get("what", ""), "as_of": o.get("as_of"), "source": o.get("source")}
        if o.get("note"): out[k]["note"] = o["note"]
        if any(v["share"] and v["share"] > 1 for v in out[k]["districts"].values()): out[k]["over_one"] = OVER.get(k, "")
        if known and not o.get("state"):          # no number for the state: the districts that have one stand for it
            out[k]["state"] = {**line(sum(by[i] for i in known), sum(d[i] for i in known)), "districts_counted": len(known)}
    return out


def save(path: Path, data) -> None:
    new = path.with_suffix(".new"); new.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), "utf-8"); new.replace(path)


def main(src: Path, out: Path, extra: Path | None = None) -> dict:
    geo = json.loads((ROOT / "out/units/districts.geojson").read_text("utf-8"))["features"]
    ids, polys = [f["properties"]["id"] for f in geo], [shapely.from_geojson(json.dumps(f["geometry"])) for f in geo]
    near = shapely.union_all(polys).buffer(RIM); shapely.prepare(near)
    rows = osm(src, near)
    base = {k: once(k, rows[k]) for k in set(KINDS) | {"atm"}}
    heads = {m for *_, m in seats()}
    for k in ("care", "hospital"):       # a "General Hospital" of a village is its health centre
        for r in base[k]:
            if k == "hospital" and r[5] == "care" and re.search(r"general hosp", r[2], I) and "," in r[2] and not at_seat(fold(r[2].rsplit(",", 1)[1]), heads): r[5] = "gov"
        if k == "care": base[k] = [r for r in base[k] if not (re.search(r"general hosp", r[2], I) and "," in r[2] and r[5] == "" and not at_seat(fold(r[2].rsplit(",", 1)[1]), heads))]
    base["bank"] = join("bank", base["bank"], base.pop("atm"), .1)
    lists = []
    if extra and (extra / "health.csv").exists(): lists.append(directory(extra / "health.csv", near, src))
    if extra and (extra / "overture.parquet").exists(): lists.append(overture(extra / "overture.parquet", near))
    if extra and (extra / "pmgsy").is_dir():
        lists.append(pmgsy(extra / "pmgsy", near)); mine = lists[-1].pop("health_centre", [])       # in Andhra Pradesh three times as many as exist, sub-centres among them: they only confirm
        if (extra / "health.csv").exists():
            more = rescue({"health_centre": mine + [r for r in rows["health_centre"] if not fold(r[2])], "care": rows["government?"] + [r for r in rows["care"] if not fold(r[2])] + (lists[1].pop("government?", []) if len(lists) > 2 else []) + [r for r in mine if r[5] == "chc"]})
            for k in more: lists[0][k] += more[k]
    places = {}
    for k in KINDS:
        got = base[k]
        if k == "care" and lists: got, lists[0]["care"] = once(k, lists[0].get("care", [])) or got, base[k]      # the official list first: its names say the rank
        for more in lists: got = join(k, got, once(k, more.get(k, [])), NEAR.get(k, .3))
        places[k] = got
    def home(r):
        i = next(iter(shapely.STRtree(polys).query(shapely.points(r[0], r[1]), predicate="within")), None)
        return None if i is None else ids[i]
    if LOST:
        near_gov = [r for r in places["hospital"] if r[5] == "gov"]
        places["care"] = join("care", places["care"], middle(src, places["care"], near_gov, home), 2)
        for r in places["care"]:
            if "src:osm" in r[4]: r[2] = r[2].replace(" (position approximate)", "")          # the map has it after all, without a name
        for k, g in (("filled", FILLED), ("still missing", LEFT)): print(k, g)
        chc = [r[:5] + ["chc"] for r in places["care"] if r[2].startswith("Community") and "approximate" in r[2]]
        places["health_centre"] = join("health_centre", places["health_centre"], chc, 1.5)
    stay, up = rank(places["hospital"], places["care"], places["health_centre"])
    places["care"] = join("care", places["care"], up, 2)
    places["hospital"] = join("hospital", stay, places["care"], .1)
    index = shapely.STRtree(polys)
    for k, got in places.items():
        home = {}
        pairs = index.query(shapely.points([[r[0], r[1]] for r in got]), predicate="within").T if got else []
        for a, b in pairs: home.setdefault(int(a), ids[b])
        places[k] = sorted([round(r[0], 5), round(r[1], 5), r[2], r[3], r[4], r[5], home.get(i)] for i, r in enumerate(got) if RULES.name_ok(r[2]) and RULES.name_ok(r[3]))
    used = sorted({s for g in places.values() for r in g for s in r[4].split("+")})
    save(out / "places.json", {"kinds": {k: [r[:5] + r[6:] for r in g] for k, g in places.items()}, "sources": [{"id": s, **SOURCES[s]} for s in used]})
    f = Path(__file__).with_name("official.json")
    cov = coverage(places, ids, json.loads(f.read_text("utf-8")) if f.exists() else {})
    save(out / "coverage.json", cov)
    for k in KINDS:
        by = defaultdict(int)
        for r in places[k]: by[r[4]] += 1
        print(f"{k:20} {len(places[k]):6} in the state {cov[k]['all_in_state']}, compared {cov[k]['state']}", dict(by))
    for k, n in sorted(STAT.items()): print(n, k)
    return places


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:4]))
