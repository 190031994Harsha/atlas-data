"""Capital plan layers for the map from the public map service of the capital authority.

python pipelines/projects/capital.py FOLDER_WITH_GEOJSON      (release `raw`, apcrda.zip)   -> out/projects/capital/*.geojson
python pipelines/projects/capital.py plots                   only the later papers on the plots (data/plots_2026-12-31.json) -> allotments.geojson
Not used on purpose: gas pipelines, high-voltage lines, village and parcel outlines, plot numbers.
Possible volume of a plot: floor area = plot area x floor-space index; height = index / share of ground covered (0.4) x 3.5 m a floor.
"""
import json, sys
from pathlib import Path
from shapely.geometry import mapping, shape
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).parent))
import rules
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pipelines.common.no_label import NoLabel

LATER = {  # plot in the layer of February 2025 -> the same plot in the papers read on 31 December 2026
    "VIT-AP University": "vit-ap-campus", "Amrita University": "amrita-campus", "National Institute of Design (NID)": "nid-campus", "Employees' State Insurance Corporation (ESIC)": "esic-hospital-medical-college",
    "Tirumala Tirupati Devasthanams (TTD)": "ttd-temple-venkatapalem", "XLRI": "xlri-campus", "Pullela Gopichand Badminton Academy": "gopichand-badminton-academy", "International cricket academy": "international-cricket-academy",
    "Brahma Kumaris Educational Society": "brahma-kumaris-centre", "AP Non Resident Telugu Society (APNRT)": "apnrts-plot", "CITD": "citd", "Kendriya Vidyalaya 2": "kendriya-vidyalaya", "Global Indian International School": "giis-school",
    "Civil Services Institute": "civil-services-institute", "Ryan International School": "ryan-school", "Podar International School": "podar-school", "Chinmaya Mission School": "chinmaya-school", "DAV School": "dav-school",
    "NSM Public School": "st-mathews-school", "Daspalla Hotels": "hotel-daspalla", "Manjeera Hotel and Resort": "hotel-manjeera", "Green Park Hotels and Resorts": "hotel-green-park", "Kandhari Hotels": "hotel-kandhari",
    "Ramakrishna Mission": "ramakrishna-mission", "NABARD": "nabard", "Bank of Baroda": "bank-of-baroda", "Bank of India": "bank-of-india", "State Bank of India": "sbi-office-housing", "Zoological Survey of India": "zoological-survey",
    "Videsh Bhavan, Ministry of External Affairs": "videsh-bhavan", "Department of Posts": "posts-department", "IGNOU": "ignou-centre", "L&T Construction Skills Training Institute": "lt-education-plot",
    "Canara Bank": "canara-bank", "Basavatarakam cancer foundation": "basavatarakam-cancer-hospital"}
GIVEN_UP = {"GRT Hotels and Resorts", "Splendor Landbase, hotel"}  # reported on 30 May 2026


def newer(features):
    """Adds stage, stage_as_of, village, paper_acres and paper where a later paper speaks of the same plot. Same = the institution, and an area within a quarter of the one in the layer; otherwise the plot may have moved."""
    import opened
    rows = {e["slug"][10:]: e for e in json.loads((Path(__file__).parent / "data/plots_2026-12-31.json").read_text("utf-8"))["entries"]}
    n, checks = 0, NoLabel()
    for f in features:
        p = f["properties"]
        for k in ("stage", "stage_as_of", "village", "paper_acres", "paper"):
            p.pop(k, None)
        e = rows["land-allotments-total"] if p["en"] in GIVEN_UP else rows.get(LATER.get(p["en"], ""))
        if not e:
            continue
        areas = [a for a in e["facts"] if a["key"] == "area" and a["unit"] == "acres"]
        if p["en"] in GIVEN_UP:
            s = e["sources"][0]
            p.update(stage="cancelled", stage_as_of=e["status_as_of"], paper=opened.paper(s["url"], s["publisher"], s["date"]))
        else:
            a = min(areas, key=lambda a: abs(a["value"] - p["acres"]), default=None)
            village = e["place"].split(",")[0]
            if not a or not 0.75 <= a["value"] / p["acres"] <= 1.34 or not (rules.ok(village) and checks.name_ok(village)):
                continue
            s = next(s for s in e["sources"] if s["url"] == a["source_url"])
            p.update(stage=e["status"], stage_as_of=e["status_as_of"], village=village, paper_acres=a["value"], paper=opened.paper(s["url"], s["publisher"], s["date"], s["type"]))
        n += 1
    opened.register()
    print("plots with a later paper:", n, "of", len(features))


if sys.argv[1:] == ["plots"]:
    path = Path(__file__).resolve().parents[2] / "out/projects/capital/allotments.geojson"
    body = json.loads(path.read_text("utf-8"))
    newer(body["features"])
    path.write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":")), "utf-8")
    sys.exit()

SRC, OUT = Path(sys.argv[1]), Path(__file__).resolve().parents[2] / "out/projects/capital"
OUT.mkdir(parents=True, exist_ok=True)
COVER, FLOOR = 0.4, 3.5


def load(prefix):
    return json.loads(next(SRC.glob(prefix + "*.geojson")).read_text("utf-8"))["features"]


def rnd(c, n):
    return [rnd(x, n) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], n), round(c[1], n)]


def geom(g, tol, n=6):
    s = shape(g) if isinstance(g, dict) else g
    s = s.buffer(0) if s.geom_type.endswith("Polygon") else s
    m = mapping(s.simplify(tol))
    return {"type": m["type"], "coordinates": rnd(m["coordinates"], n)}


def save(name, features, as_of="2026-12-23"):
    features = [f for f in features if f]
    body = {"type": "FeatureCollection", "source": "src:apcrda-gis", "as_of": as_of, "features": features}
    p = OUT / f"{name}.geojson"
    p.write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(name, len(features), "features", p.stat().st_size, "bytes")


def feat(g, **p):
    return {"type": "Feature", "geometry": g, "properties": {k: v for k, v in p.items() if v is not None}}


save("roads", [feat(geom(f["geometry"], 0.000004), en=f["properties"]["roadname"].upper().replace(" ", ""), w=int(f["properties"]["rd_width"]))
               for f in load("AmaravatiCapitalCityLayers_00")]
     + [feat(geom(f["geometry"], 0.000004), block=f["properties"]["category"]) for f in load("AmaravatiCapitalCityLayers_32")])

TE = {"Health": "ఆరోగ్య నగరం", "Knowledge": "విజ్ఞాన నగరం", "Media": "మీడియా నగరం", "Justice": "న్యాయ నగరం", "Sports": "క్రీడా నగరం",
      "Electronics": "ఎలక్ట్రానిక్స్ నగరం", "Tourism": "పర్యాటక నగరం", "Finance": "ఆర్థిక నగరం", "Government": "ప్రభుత్వ నగరం"}
cities = []
for f in load("AmaravatiCapitalCityLayers_35"):
    p, s = f["properties"], shape(f["geometry"]).buffer(0)
    c = s.representative_point()
    cities.append(feat(geom(s, 0.00003), id=p["layer"].lower(), en=f"{p['layer']} City", te=TE[p["layer"]], jobs=p["jobs"],
                       area_km2=round(p["area_ha"] / 100, 1), at=[round(c.x, 5), round(c.y, 5)]))
save("theme_cities", cities)

plots, skipped = [], 0
for prefix, part in (("AmaravatiCapitalCityLayers_26", "government"), ("AmaravatiCapitalCityLayers_27", "seed"), ("AmaravatiCapitalCityLayers_28", "industry")):
    for f in load(prefix):
        p = f["properties"]
        try:
            fsi = float(p["fsi"])
        except ValueError:
            fsi, skipped = None, skipped + 1
        zone = p["zoning"].split("-", 1)[-1].strip() if "-" in p["zoning"] else p["zoning"].split(" ", 1)[-1]
        area = p["st_area(shape)"]
        s = shape(f["geometry"]).buffer(0)
        c = s.representative_point()
        plots.append(feat(geom(s, 0.000005), id=f"{part}-{p['objectid']}", part=part, zone=zone, fsi=fsi, m2=round(area),
                          floor_m2=round(area * fsi) if fsi else None, h=round(fsi / COVER * FLOOR, 1) if fsi else None,
                          at=[round(c.x, 6), round(c.y, 6)]))
save("plots", plots)
print("plots without a fixed index:", skipped)

# Institutions that were allotted a plot, by the layer of February 2025. Every name was read one by one: only names in this table are published.
# An allotment that a later paper calls cancelled is not in the table (government order MS 122 of 2025 as reported by the Deccan Chronicle).
# name in the layer: (English, Telugu or None = no settled Telugu name)
INSTITUTIONS = {
    "National Institute of Design (NID)": ("National Institute of Design (NID)", "జాతీయ డిజైన్ సంస్థ (NID)"),
    "VIT-AP": ("VIT-AP University", "విట్-ఏపీ విశ్వవిద్యాలయం"),
    "IGC": ("IGC", None),
    "Dr. B R Ambedkar Smruthi Vanam": ("Dr. B. R. Ambedkar Smruthi Vanam", "డా. బి.ఆర్. అంబేడ్కర్ స్మృతివనం"),
    "Rail India Technical Economic Services (RITES)": ("RITES", None),
    "Bureau of Indian Standards (BIS)": ("Bureau of Indian Standards (BIS)", "భారత ప్రమాణాల బ్యూరో (BIS)"),
    "AP Civil Supplies Corp (APSCSC)": ("AP Civil Supplies Corporation", "ఏపీ పౌర సరఫరాల సంస్థ"),
    "Comptroller and Auditor General of India (CAG)": ("Comptroller and Auditor General of India (CAG)", "కాగ్ (CAG)"),
    "Hyderabad Eye Institute (LVPEI)": ("L V Prasad Eye Institute", "ఎల్వీ ప్రసాద్ నేత్ర వైద్య సంస్థ"),
    "Brahmakumari's Educational Society": ("Brahma Kumaris Educational Society", "బ్రహ్మకుమారీస్ ఎడ్యుకేషనల్ సొసైటీ"),
    "Xavier Labour Relations Institute (XLRI)": ("XLRI", None),
    "Nandamuri Basavataraka Rama Rao Memorial Cancer Foundation (NBTRCF)": ("Basavatarakam cancer foundation", "బసవతారకం క్యాన్సర్ ఫౌండేషన్"),
    "Anandilal Ganesh Podar Society (Podar International School)": ("Podar International School", None),
    "Reserve Bank of India": ("Reserve Bank of India", "రిజర్వ్ బ్యాంక్ ఆఫ్ ఇండియా"),
    "St. Lawrence Education Society Trust (Ryan International School)": ("Ryan International School", None),
    "AP Human Resources Development Institute (APHRDI)": ("AP Human Resource Development Institute", "ఏపీ మానవ వనరుల అభివృద్ధి సంస్థ"),
    "Pullela Gopichand Badminton Academy": ("Pullela Gopichand Badminton Academy", "పుల్లెల గోపీచంద్ బ్యాడ్మింటన్ అకాడమీ"),
    "Indian Meteorological Department (IMD)": ("India Meteorological Department (IMD)", "భారత వాతావరణ శాఖ (IMD)"),
    "Indira Gandhi National Open University (IGNOU)": ("IGNOU", "ఇగ్నో (IGNOU)"),
    "Syndicate Bank": ("Syndicate Bank", "సిండికేట్ బ్యాంక్"),
    "Civil Services Institute (CSI)": ("Civil Services Institute", None),
    "Tirumala Tirupathi Devasthanam (TTD)": ("Tirumala Tirupati Devasthanams (TTD)", "తిరుమల తిరుపతి దేవస్థానం (TTD)"),
    "CII Startup Area": ("CII start-up area", None),
    "RailTel Corporation of India Limited": ("RailTel", None),
    "Inland Waterways Authority of India (IWAI)": ("Inland Waterways Authority of India (IWAI)", "భారత అంతర్గత జలమార్గాల సంస్థ (IWAI)"),
    "The International Centre for Alternate Dispute Resolution (ICADR)": ("International Centre for Alternative Dispute Resolution", None),
    "Endiya Fund Advisors for the establishment of Amaravati Venture Habitate Centre": ("Amaravati Venture Habitat Centre", None),
    "Amaravati Accredited Journalists Mutually Aided Cooperative House Building Society Limited": ("Journalists' house building society", "జర్నలిస్టుల గృహ నిర్మాణ సంఘం"),
    "IGECC": ("IGECC", None),
    "Phule Bhavan and Memorial park": ("Phule Bhavan and memorial park", "ఫూలే భవన్, స్మారక పార్కు"),
    "Dr. Babu Jagjeevan Ram Memorial": ("Dr. Babu Jagjivan Ram memorial", "డా. బాబూ జగ్జీవన్ రామ్ స్మారకం"),
    "N. St. Mathew's Public School (NSM) by St. Gabrial Educational Society": ("NSM Public School", None),
    "Garden High School by Satikanta Guha Foundation": ("Garden High School", None),
    "Amaravati Educational and Cultural Academy (Dayanand Anglo Vedic (DAV) School)": ("DAV School", None),
    "Ramakrishna Mission": ("Ramakrishna Mission", "రామకృష్ణ మిషన్"),
    "AP Centre for Financial Systems & Services (APCFSS)": ("AP Centre for Financial Systems and Services", None),
    "Institute of Leadership Excellence and Governance (ILEG)": ("Institute of Leadership Excellence and Governance", None),
    "National Centre for Disease Control (NCDC)": ("National Centre for Disease Control (NCDC)", "జాతీయ వ్యాధి నియంత్రణ కేంద్రం (NCDC)"),
    "Bharat Scouts & Guides": ("Bharat Scouts and Guides", "భారత్ స్కౌట్స్ అండ్ గైడ్స్"),
    "SAPNET": ("SAPNET", None),
    "AP State FiberNet Limited (APSFL)": ("AP State FiberNet", "ఏపీ ఫైబర్‌నెట్"),
    "Andhra Pradesh Non Residential Telugu Society (APNRT)": ("AP Non Resident Telugu Society (APNRT)", "ఏపీ ప్రవాసాంధ్రుల సంఘం (APNRT)"),
    "Central Chinmaya Mission Trust (Chinmaya Mission School)": ("Chinmaya Mission School", None),
    "Splendor Land base Limited": ("Splendor Landbase, hotel", None),
    "Kandhari Hotels Private Limited": ("Kandhari Hotels", None),
    "Swagath Motels Private Limited": ("Swagath Motels", None),
    "Malaxmi Infra Ventures (India) Private Limited and Consortium": ("Malaxmi Infra Ventures, hotel", None),
    "GRT Hotels and Resorts Private Limited": ("GRT Hotels and Resorts", None),
    "Manjeera Hotel and Resort Private Limited and Consortium": ("Manjeera Hotel and Resort", None),
    "Southern Travels Private Limited": ("Southern Travels, hotel", None),
    "Om Sree Bhavana Sai Associates LLP": ("Om Sree Bhavana Sai Associates, hotel", None),
    "G.V. Estates & Hotels Pvt. Ltd.": ("G.V. Estates & Hotels", None),
    "Varun Hospitality Private Limited and Consortium": ("Varun Hospitality, hotel", None),
    "Green Park Hotels and Resorts Limited": ("Green Park Hotels and Resorts", None),
    "Amaravati Convention Centre Developer: Varun Hospitality Pvt Ltd": ("Amaravati Convention Centre", "అమరావతి కన్వెన్షన్ సెంటర్"),
    "Fortune Murali Resort Hotel Developer: Kandhari Hotels Pvt Ltd": ("Fortune Murali resort hotel", None),
    "Amaravati Marina Developer: Kosta Marine": ("Amaravati Marina", "అమరావతి మెరీనా"),
    "Retail cum Entertainment Centre (RiverBay Group & Consortium)": ("Shops and entertainment centre", "షాపింగ్, వినోద కేంద్రం"),
    "Zoological Survey of India": ("Zoological Survey of India", "భారత జంతుశాస్త్ర సర్వేక్షణ సంస్థ"),
    "Project Office": ("Project office", "ప్రాజెక్టు కార్యాలయం"),
    "AMRDA Office Thulluru": ("AMRDA office, Thulluru", "AMRDA కార్యాలయం, తుళ్లూరు"),
    "Judges Housing": ("Judges' housing", "న్యాయమూర్తుల గృహాలు"),
    "Reserve Bank of India (RBI)": ("Reserve Bank of India", "రిజర్వ్ బ్యాంక్ ఆఫ్ ఇండియా"),
    "Kendriya Vidyalaya- 2 (KV-2)": ("Kendriya Vidyalaya 2", "కేంద్రీయ విద్యాలయం 2"),
    "Hyderabad Educational Academy (Glendale Academy)": ("Glendale Academy", None),
    "Law Universtity Option 1": ("Law university, option 1", "న్యాయ విశ్వవిద్యాలయం, ప్రత్యామ్నాయం 1"),
    "Law Universtity Option 2": ("Law university, option 2", "న్యాయ విశ్వవిద్యాలయం, ప్రత్యామ్నాయం 2"),
    "Employees State Insurance Corporation (ESIC)": ("Employees' State Insurance Corporation (ESIC)", "ఉద్యోగుల రాజ్య బీమా సంస్థ (ESIC)"),
    "Global Indian International School (GIIS)": ("Global Indian International School", None),
    "Hudco Option 1": ("HUDCO, option 1", "హడ్కో, ప్రత్యామ్నాయం 1"),
    "Hudco Option 2": ("HUDCO, option 2", "హడ్కో, ప్రత్యామ్నాయం 2"),
    "Birla Institute of Technology and Science (BITS)": ("BITS", "బిట్స్ (BITS)"),
    "International Cricket Academy": ("International cricket academy", "అంతర్జాతీయ క్రికెట్ అకాడమీ"),
    "CITD": ("CITD", None),
    "Larsen & Turbo Ltd (L&T) for the establishment Construction Skills Training Institute (CSTI)": ("L&T Construction Skills Training Institute", "ఎల్ అండ్ టీ నిర్మాణ నైపుణ్య శిక్షణ సంస్థ"),
    "Indroyal Hotels Private Limited and Consortium": ("Indroyal Hotels", None),
    "Happy Nest": ("Happy Nest housing", "హ్యాపీ నెస్ట్ గృహాలు"),
    "Kendriya Vidyalaya- 1 (KV-1)": ("Kendriya Vidyalaya 1", "కేంద్రీయ విద్యాలయం 1"),
    "Central Public Works Department (CPWD)": ("Central Public Works Department (CPWD)", "కేంద్ర ప్రజా పనుల శాఖ (CPWD)"),
    "SRM University": ("SRM University", "ఎస్‌ఆర్‌ఎం విశ్వవిద్యాలయం"),
    "Amritha University": ("Amrita University", "అమృత విశ్వవిద్యాలయం"),
    "Ministry of External Affairs (Videsh Bhavan)": ("Videsh Bhavan, Ministry of External Affairs", "విదేశ్ భవన్, విదేశాంగ శాఖ"),
    "KIMS": ("KIMS", "కిమ్స్ (KIMS)"),
    "Daspalla Hotels Private Limited and Consortium": ("Daspalla Hotels", "దసపల్లా హోటల్స్"),
    "Department of Posts": ("Department of Posts", "తపాలా శాఖ"),
    "SBI": ("State Bank of India", "స్టేట్ బ్యాంక్ ఆఫ్ ఇండియా"),
    "Bank of Baroda": ("Bank of Baroda", "బ్యాంక్ ఆఫ్ బరోడా"),
    "CANARA Bank": ("Canara Bank", "కెనరా బ్యాంక్"),
    "Bank of India": ("Bank of India", "బ్యాంక్ ఆఫ్ ఇండియా"),
    "Indian Bank": ("Indian Bank", "ఇండియన్ బ్యాంక్"),
    "Union Bank": ("Union Bank of India", "యూనియన్ బ్యాంక్ ఆఫ్ ఇండియా"),
    "LIC": ("LIC", "ఎల్ఐసీ (LIC)"),
    "NABARD": ("NABARD", "నాబార్డ్ (NABARD)"),
}
# Group of the layer as a key for the words of the app. What the layer leaves open ("Others", "Land Allotments") stays open, and so do two plain slips of the layer.
GROUPS = {"GOI": "centre", "GOI GOI": "centre", "GoAP": "state", "GOI PSUs": "centre_company", "GOAP PSUs": "state_company", "University": "university", "Schools": "school", "Health care": "health",
          "Spiritual": "faith", "Religious": "faith", "Sports": "sport", "PPP": "partnership", "3*Hotel": "hotel", "4*Hotel": "hotel", "5*Hotel": "hotel", "Housing policy": "housing"}
SLIPS = {"AMRDA Office Thulluru", "Larsen & Turbo Ltd (L&T) for the establishment Construction Skills Training Institute (CSTI)"}
names = NoLabel()
allotted = []
for f in load("AmaravatiCapitalCityLayers_25"):
    p = f["properties"]
    raw = p["name"].strip()
    known = INSTITUTIONS.get(raw)
    if not known or not all(n is None or (rules.ok(n) and names.name_ok(n)) for n in (raw, *known)):
        continue
    s = shape(f["geometry"]).buffer(0)
    c = s.representative_point()
    allotted.append(feat(geom(s, 0.000005), id=f"allotted-{len(allotted) + 1}", en=known[0], te=known[1], group=None if raw in SLIPS else GROUPS.get(" ".join(p["category"].split())),
                         acres=round(p["area_ac"], 2), at=[round(c.x, 6), round(c.y, 6)]))
newer(allotted)
save("allotments", allotted, "2025-02")

lines = []
for prefix, kind, en, te in (
    ("AmaravatiCapitalCityLayers_12", "ring", "Outer ring road, draft line", "ఔటర్ రింగ్ రోడ్డు, ముసాయిదా మార్గం"),
    ("AmaravatiCapitalCityLayers_09", "road", "Highway towards Rayalaseema, draft line", "రాయలసీమ వైపు రహదారి, ముసాయిదా మార్గం"),
    ("AmaravatiCapitalCityLayers_10", "road", "Vijayawada western bypass", "విజయవాడ పశ్చిమ బైపాస్"),
    ("AmaravatiCapitalCityLayers_15", "rail", "Railway line to Amaravati, planned line", "అమరావతికి రైలు మార్గం, ప్రణాళికలో ఉంది"),
    ("DMPRoads_05", "rail", "Freight rail corridor, draft line", "సరుకు రవాణా రైలు కారిడార్, ముసాయిదా మార్గం"),
    ("DMPRoads_06", "rail", "High-speed rail, draft line", "హైస్పీడ్ రైలు, ముసాయిదా మార్గం")):
    g = unary_union([shape(f["geometry"]) for f in load(prefix)])
    lines.append(feat(geom(g, 0.00004, 5), k=kind, en=en, te=te))
save("lines", lines)

b = [("capital", "Capital city area", "రాజధాని నగర ప్రాంతం", "AmaravatiCapitalCityLayers_01"), ("government", "Government complex", "ప్రభుత్వ సముదాయం", "AmaravatiCapitalCityLayers_02"),
     ("seed", "Start-up (seed) area", "సీడ్ రాజధాని ప్రాంతం", "AmaravatiCapitalCityLayers_03")]
save("areas", [feat(geom(load(x)[0]["geometry"], 0.00002), id=i, en=en, te=te, area_km2=round(load(x)[0]["properties"]["st_area(shape)"] / 1e6, 2)) for i, en, te, x in b])
save("water", [feat(geom(f["geometry"], 0.00001), en=f["properties"]["name"]) for f in load("AmaravatiInfra_05") if f["properties"]["symbology"].startswith(("P3", "SP3"))])
