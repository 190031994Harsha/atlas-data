"""Entries from pages opened one by one on 23 December 2026 (data/opened_2026-12-23.json, collected in India, read again by a second reader).

apply(items, api) is called by build.py. An opened page updates the entry we have, otherwise it adds one. What the second reader called wrong is corrected, what stayed
unclear or was not opened again is left out (DROP, STATUS). Press figures are `reported`. Telugu texts: data/opened_te.json. Sources go into sources.csv.
"""
import csv, hashlib, json, re
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).parent
FILE = HERE / "data/opened_2026-12-23.json"
MONTH = "January February March April May June July August September October November December".split()

# Left out: a group of places that have their own entries, and two whose sources stayed unread or whose subject falls under the stricter rule.
SKIP = {"second-group-fishing-harbours", "indosol-solar-karedu-ramayapatnam", "bpcl-ramayapatnam-refinery"}

# opened page -> the entry we already have. "c" = central project: the ministry's status, percent and date stay, only text and facts are added. "s" = survey of 2024, renewed. "l" = the state's list.
SAME = {
    "amaravati-railway-line": ("c", "amaravati-railway"), "orvakal-industrial-node": ("c", "orvakal-node"), "kopparthi-industrial-node": ("c", "kopparthi-node"), "krishnapatnam-industrial-node": ("c", "krishnapatnam-node"),
    "kazipet-vijayawada-third-line": ("c", "kazipet-vijayawada-third-line"), "central-tribal-university-ap": ("c", "tribal-university"), "polavaram-project": ("c", "polavaram"),
    "upper-sileru-pumped-storage-apgenco": ("s", "upper-sileru-psp"), "kamalapadu-pumped-storage-apgenco": ("s", "kamalapadu-psp"), "nakkapalli-bulk-drug-park": ("s", "bulk-drug-park"),
    "nizampatnam-fishing-harbour": ("s", "nizampatnam-fishing-harbour"), "uppada-fishing-harbour": ("s", "uppada-fishing-harbour"), "machilipatnam-fishing-harbour": ("s", "machilipatnam-fishing-harbour"),
    "juvvaladinne-fishing-harbour": ("s", "juvvaladinne-fishing-harbour"), "budagatlapalem-fishing-harbour": ("s", "budagatlapalem-fishing-harbour"), "biyyaputhippa-fishing-harbour": ("s", "biyyaputhippa-fishing-harbour"),
    "machilipatnam-port": ("s", "machilipatnam-port"), "ramayapatnam-port": ("s", "ramayapatnam-port"), "mulapeta-port": ("s", "mulapeta-port"), "kakinada-gateway-port": ("s", "kakinada-gateway-port"),
    "kuppam-airport": ("s", "kuppam-airport"), "srikakulam-airport-palasa": ("s", "srikakulam-airport"), "tuni-annavaram-airport": ("s", "tuni-annavaram-airport"), "tadepalligudem-airport": ("s", "tadepalligudem-airport"),
    "dagadarthi-airport": ("s", "dagadarthi-airport"), "amaravati-capital-city": ("s", "amaravati-capital-city"), "amaravati-outer-ring-road": ("s", "amaravati-outer-ring-road"),
    "veligonda-project": ("s", "veligonda"), "handri-neeva-hnss": ("s", "handri-neeva-2"), "galeru-nagari-gnss": ("s", "galeru-nagari-1"), "vamsadhara-phase-2": ("s", "vamsadhara-stage-2"),
    "chintalapudi-lift": ("s", "chintalapudi-lift"), "vedavathi-lift": ("s", "vedavathi-lift"), "uttarandhra-sujala-sravanthi": ("s", "uttarandhra-sujala-sravanthi"),
    "amns-steel-rajayyapeta": ("l", "arcelormittal-nippon-steel-plant"), "ctrls-data-centre-rambilli": ("l", "ctrls-datacenters"), "epack-data-centre-modules-rambilli": ("l", "epack-data-center-solutions"),
    "renew-green-data-centre-anakapalli": ("l", "renew-green-data-centre"), "waaree-battery-factory-rambilli": ("l", "waaree-energy-storage-systems-wesspl"), "tcs-campus-rushikonda": ("l", "tata-consultancy-services-2"),
    "sify-500mw-paradesipalem": ("l", "sify-data-centre"), "rmz-colt-data-centre-jagannadhapuram": ("l", "data-centre-holdings-india"), "tillman-data-centre-visakhapatnam": ("l", "tillman"),
    "cognizant-campus-kapuluppada": ("l", "cognizant-technology-solutions-india"), "infosys-campus-yendada": ("l", "infosys"), "infinx-campus-kapuluppada": ("l", "infinx-technology-solutions"),
    "eclat-campus-rushikonda": ("l", "eclat-health-solutions"), "lulu-mall-visakhapatnam": ("l", "lulu-group"), "steel-exchange-sreerampuram": ("l", "steel-exchange-india"), "reliance-data-centre-bhogapuram": ("l", "reliance-industries"),
    "jsw-steel-sunnapurallapalle": ("l", "jsw-steel-plant"), "dalmia-cement-kadapa-second-unit": ("l", "dalmia-cement-bharat-expansion-2"), "shree-cement-jammalamadugu": ("l", "shree-cement"),
    "chettinad-cement-palnadu": ("l", "chettinad-cement-corporation-expansion"), "royal-enfield-satyavedu": ("l", "royal-enfield"), "lg-electronics-sri-city": ("l", "lg-electronics-plant"), "carrier-sri-city": ("l", "carrier-air-conditioning-and-refrigeration"),
    "naidupeta-circuit-boards": ("l", "syrma-sgs-technology"), "hwaseung-footwear-kuppam": ("l", "hwaseung-enterprise"), "averon-fibreboard-kuppam": ("l", "averon-panels"), "maf-clothing-kuppam": ("l", "maf-clothing"),
    "atha-battery-material-kuppam": ("l", "npspl-advanced-materials"), "raymond-auto-parts-gudipalli": ("l", "raymond-jk-maini-precision-technology-ltd"), "am-green-aluminium-kakinada": ("l", "am-green-metals-and-materials"),
    "am-green-ammonia-kakinada": ("l", "am-green-ammonia-india"), "am-ai-data-centre-amanam": ("l", "am-ai-factory"), "asip-chip-packaging-visakhapatnam": ("l", "advanced-system-in-package-technologies"),
    "ail-dixon-kopparthi": ("l", "ail-dixon-technologies"), "reliance-compressed-biogas-andhra-pradesh": ("l", "reliance-industries-2"), "google-ai-hub-visakhapatnam": ("l", "raiden-infotech-india"), "raymond-apparel-raptadu": ("l", "silverspark-apparel-raymond-group"), "gandikota-2-pumped-storage-adani": ("l", "adani-hydro-energy-eleven"),
}
NAME = {"reliance-industries": ("Reliance AI data centre, Bhogapuram", "రిలయన్స్ ఏఐ డేటా సెంటర్, భోగాపురం"), "tata-consultancy-services-2": ("TCS campus, Visakhapatnam", "టీసీఎస్ క్యాంపస్, విశాఖపట్నం"), "data-centre-holdings-india": ("RMZ and Colt data centre, Jagannadhapuram (Data Centre Holdings India)", "RMZ, Colt డేటా సెంటర్, జగన్నాధపురం (Data Centre Holdings India)"), "raiden-infotech-india": ("Google AI hub (Raiden Infotech India)", "గూగుల్ ఏఐ హబ్ (Raiden Infotech India)")}
ALSO = {"reliance-data-centre-bhogapuram": ["Reliance", "రిలయన్స్"], "google-ai-hub-visakhapatnam": ["Google", "గూగుల్"], "aiims-mangalagiri": ["AIIMS", "ఎయిమ్స్"], "vijayawada-metro": ["metro", "మెట్రో"], "visakhapatnam-metro": ["Vizag metro", "metro", "మెట్రో"],
        "visakhapatnam-steel-plant": ["Vizag Steel", "RINL", "వైజాగ్ స్టీల్", "ఉక్కు కర్మాగారం"], "bhogapuram-airport": ["Bhogapuram airport", "Vizag airport", "భోగాపురం విమానాశ్రయం"], "tcs-campus-rushikonda": ["TCS", "టీసీఎస్"]}

# status that the second reader found better supported; None = keep what we have (only text and facts are added)
STATUS = {"bits-pilani-amaravati": "announced", "reliance-compressed-biogas-andhra-pradesh": "preparation", "premier-energies-naidupeta": "construction", "maf-clothing-kuppam": None, "nakkapalli-bulk-drug-park": None, "biyyaputhippa-fishing-harbour": None, "handri-neeva-hnss": "construction"}
AS_OF = {"tirupati-railway-station": "2025-10-13"}
# facts (key, value) and timeline dates that stayed unclear, were not opened again, or are wrong
DROP = {
    "polavaram-project": [("land_acquired", None), ("spent", 8323)], "bits-pilani-amaravati": [], "ibm-quantum-computer-amaravati": [("other", 156), ("cost", 137), ("cost", 103.96)], "amaravati-secretariat-towers": [("area", 71.43)],
    "amaravati-second-land-pooling": [("land_acquired", 35100)], "machilipatnam-port": [("cost", 5156), ("capacity", None)], "adoni-medical-college": [("count", 1)], "veligonda-project": [("other", 6.88), ("other", 3.24), ("capacity", None)],
    "pinnapuram-pumped-storage-greenko": [("capacity", 1680)], "handri-neeva-hnss": [("capacity", None)], "piduguralla-medical-college": [("capacity", 100)], "hyderabad-amaravati-expressway": [("cost", 25000)], "ramayapatnam-port": [("share", 10.08)],
    "ap-ppp-medical-colleges": [("cost", 8480)], "ap-tidco-houses": [("cost", 4500)], "pmay-gramin-2-ap": [("cost", 3600)], "hilltop-footwear-srikalahasti": [("other", 15000)], "lulu-mall-visakhapatnam": [("cost", 1066), ("area", None)],
    "am-ai-data-centre-amanam": [("other", 28)], "tcs-campus-rushikonda": [("cost", 80)], "reliance-data-centre-bhogapuram": [("cost", 108010)], "polavaram-nallamala-sagar-link": [("length", 345.6), ("area", None), ("people_affected", None), ("other", 60)],
    "naidupeta-circuit-boards": [("jobs", 5400), ("cost", None)], "jsw-steel-sunnapurallapalle": [("jobs", 2700)], "tirumala-meal-complex": [], "chitravathi-pumped-storage-adani": [], "visakhapatnam-steel-plant": [("jobs", 8498)],
}
DROP_DATES = {"amaravati-capital-city": ["2026-04-06"], "ibm-quantum-computer-amaravati": ["2025-05-02", "2026-01-09", "2026-11-05", "2026-11-20"], "ntr-statue-neerukonda": ["2025-09-13"], "kurnool-ultra-mega-solar-park": ["2017-07"],
              "pinnapuram-pumped-storage-greenko": ["2026-11-30"], "hyderabad-amaravati-expressway": ["2025-04", "2025-09-09", "2026-10-05"], "ap-ppp-medical-colleges": ["2025-12-22"], "lg-electronics-sri-city": ["2026-10-18"],
              "am-ai-data-centre-amanam": ["2026-08-22"], "lulu-mall-visakhapatnam": ["2018", "2025-07-27"], "maf-clothing-kuppam": ["2026-07-03", "2026-07-02", "2026-07"], "polavaram-nallamala-sagar-link": ["2025-10-31", "2025-12", "2026-01", "2026-07-13", "2026-07-15"], "handri-neeva-hnss": ["2025-08-21", "2026-04-12"]}
# facts, dates, problems and views whose text matches are left out: they rest on pages that were not opened again, or on an inference
CUT_TEXT = {"aero-grid-airtrunk-anakapalli": "AirTrunk", "maf-clothing-kuppam": "twelve", "ibm-quantum-computer-amaravati": "156|Neoteo|qubit", "pinnapuram-pumped-storage-greenko": "private hydro|central table", "jsw-steel-sunnapurallapalle": "2,700",
            "lulu-mall-visakhapatnam": r"13\.|July 2025", "tirupati-railway-station": "five finished", "adoni-medical-college": "one bid|One bid", "naidupeta-circuit-boards": "4,175"}
FACT_TEXT = {"State estimate of direct and indirect jobs per year for 2028 to 2032; a forecast, not people employed now.": "Estimate of a study for the company (Access Partnership) of direct and indirect jobs per year for 2028 to 2032; a forecast, not people employed now.",
             "About 188,220 direct and indirect jobs a year in 2028 to 2032, a state estimate.": "About 188,220 direct and indirect jobs a year in 2028 to 2032, an estimate of a study for the company."}
DONATION = {"tirumala-meal-complex"}  # the sum is an offered donation, not the cost
TODAY = {  # texts without the parts that stayed unclear
    "veligonda-project": ("The first phase was opened on 31 August 2026, and Krishna water reached the Nallamala Sagar reservoir through the tunnels.", "మొదటి దశను 2026 ఆగస్టు 31న ప్రారంభించారు. కృష్ణా నీళ్లు సొరంగాల ద్వారా నల్లమల సాగర్ జలాశయానికి చేరాయి."),
    "handri-neeva-hnss": ("Lining of the canal and the rest of the second phase are not finished (September 2026).", "కాలువ లైనింగ్, రెండో దశలోని మిగతా పనులు ఇంకా పూర్తి కాలేదు (సెప్టెంబర్ 2026)."),
    "maf-clothing-kuppam": ("MAF Clothing plans a garment factory in the Kuppam area with about 4,000 jobs.", "కుప్పం ప్రాంతంలో సుమారు 4,000 ఉద్యోగాలతో దుస్తుల ఫ్యాక్టరీ పెట్టాలని MAF Clothing అనుకుంటోంది."),
    "ibm-quantum-computer-amaravati": ("It was reported on 8 December 2026 that engineers have begun to put the IBM quantum computer together.", "IBM క్వాంటమ్ కంప్యూటర్‌ను ఇంజినీర్లు అమర్చడం మొదలుపెట్టారని 2026 డిసెంబర్ 8న వార్తా కథనం వచ్చింది."),
    "pinnapuram-pumped-storage-greenko": ("The plant pumps water uphill when power is plentiful and generates when demand is high. It has been working at least in part since June 2025.",
                                          "ఈ కేంద్రం, విద్యుత్ ఎక్కువగా ఉన్నప్పుడు నీటిని పైకి పంపి, డిమాండ్ ఎక్కువగా ఉన్నప్పుడు విద్యుత్ తయారుచేస్తుంది. 2025 జూన్ నుంచి కనీసం కొంత భాగం పనిచేస్తోంది."),
    "tirupati-railway-station": ("The rebuilding was about 95 percent done in October 2025, according to South Central Railway. No newer progress report was found.", "దక్షిణ మధ్య రైల్వే ప్రకారం 2025 అక్టోబర్‌లో పునర్నిర్మాణం సుమారు 95 శాతం పూర్తయింది. పురోగతిపై అంతకంటే కొత్త సమాచారం దొరకలేదు."),
    "reliance-compressed-biogas-andhra-pradesh": ("Reliance has agreed with the state to build 500 plants that make gas from Napier grass and other crops grown on waste land. The foundation stone of the first plant was laid at Kanigiri in April 2025.",
                                                  "బీడు భూముల్లో పెంచే నేపియర్ గడ్డి, ఇతర పంటల నుంచి గ్యాస్ తయారుచేసే 500 ప్లాంట్లు కట్టేందుకు రిలయన్స్ రాష్ట్రంతో ఒప్పందం చేసుకుంది. కనిగిరిలో మొదటి ప్లాంటుకు 2025 ఏప్రిల్‌లో శంకుస్థాపన జరిగింది."),
    "lulu-mall-visakhapatnam": ("A new memorandum was signed in November 2025. In January 2026 the company said that building would begin soon.", "2025 నవంబర్‌లో కొత్త అవగాహన ఒప్పందం కుదిరింది. నిర్మాణం త్వరలో మొదలవుతుందని కంపెనీ 2026 జనవరిలో చెప్పింది."),
    "polavaram-nallamala-sagar-link": ("The state wants to move about 200 TMC of Godavari flood water a year towards Nallamala Sagar. In July 2026 the Central Water Commission was still examining the first study, and the detailed project report was being written.",
                                       "ఏడాదికి సుమారు 200 టీఎంసీల గోదావరి వరద నీటిని నల్లమల సాగర్ వైపు తరలించాలని రాష్ట్రం అనుకుంటోంది. 2026 జూలై నాటికి కేంద్ర జల సంఘం తొలి అధ్యయనాన్ని ఇంకా పరిశీలిస్తూనే ఉంది; సమగ్ర ప్రాజెక్టు నివేదిక తయారవుతూ ఉంది."),
    "adoni-medical-college": ("The state had partly built this college and now offers it to a private partner. Reports differ on whether a bid came in; no contract had been reported by mid-September 2026.",
                              "ఈ కాలేజీని ప్రభుత్వం కొంతవరకు నిర్మించి, ఇప్పుడు ప్రైవేటు భాగస్వామికి ఇవ్వాలనుకుంటోంది. బిడ్ వచ్చిందా లేదా అనే దానిపై వార్తా కథనాల్లో తేడా ఉంది; 2026 సెప్టెంబర్ మధ్య నాటికి కాంట్రాక్టు కుదిరినట్లు సమాచారం లేదు."),
    "aero-grid-airtrunk-anakapalli": ("On 18 December 2026 the state's investment board approved a data centre proposal by Aero Grid Data Network and Data Dynamics in Anakapalli district. The reports name no village.",
                                      "అనకాపల్లి జిల్లాలో ఏరో గ్రిడ్ డేటా నెట్‌వర్క్, డేటా డైనమిక్స్ సంస్థల డేటా సెంటర్ ప్రతిపాదనను రాష్ట్ర పెట్టుబడుల బోర్డు 2026 డిసెంబర్ 18న ఆమోదించింది. ఏ ఊళ్లో అనేది వార్తా కథనాల్లో లేదు."),
    "atha-battery-material-kuppam": ("The Atha Group plans a factory for anode material, a part of batteries, in the Kuppam area.", "కుప్పం ప్రాంతంలో, బ్యాటరీల్లో వాడే యానోడ్ పదార్థం తయారుచేసే ఫ్యాక్టరీ పెట్టాలని అథా గ్రూప్ అనుకుంటోంది."),
    "am-ai-data-centre-amanam": ("The cabinet cleared a data centre at Amanam in November 2026.", "అమనంలో డేటా సెంటర్‌ను క్యాబినెట్ 2026 నవంబర్‌లో ఆమోదించింది."),
}
NO_FUTURE = {"aero-grid-airtrunk-anakapalli", "chitravathi-pumped-storage-adani", "am-ai-data-centre-amanam", "kuppam-industrial-programme", "atha-battery-material-kuppam"}
NEW_NAME = {"aero-grid-airtrunk-anakapalli": ("Aero Grid data centre, Anakapalli district", "ఏరో గ్రిడ్ డేటా సెంటర్, అనకాపల్లి జిల్లా")}
MORE = {  # both sides of what the two readers found
    "kakinada-gateway-port": [("Date promised today", "ప్రస్తుత గడువు", [("September 2027, said by the Chief Minister on 15 December 2026, for \"Kakinada\"", "deccanchronicle"), ("September 2028 for commercial operation (December 2026)", "maritimegateway")])],
    "machilipatnam-fishing-harbour": [("When it will be ready", "ఎప్పటికి సిద్ధమవుతుంది", [("December 2026 (the state's list of harbours, June 2026)", ""), ("About two more years may be needed (local report, June 2026)", "etvbharat.com/te")])],
    "orvakal-industrial-node": [("How much is done", "ఎంత పూర్తయింది", [("About 30% (press report, November 2026)", ""), ("25% physical progress (ministry's report, October 2026)", "src:mospi-2026-10")])],
    "kopparthi-industrial-node": [("How much is done", "ఎంత పూర్తయింది", [("About 12% (press report, November 2026)", ""), ("6.25% physical progress (ministry's report, October 2026)", "src:mospi-2026-10")])],
    "royal-enfield-satyavedu": [("Investment", "పెట్టుబడి", [("About 2,200 crore in two phases (state board, May 2026)", "thehansindia"), ("About 2,500 crore (company filing, 18 May 2026)", "autocar")])],
    "berger-paints-hindupur": [("Investment", "పెట్టుబడి", [("188 crore (September 2026)", "indianchemicalnews"), ("176 crore (December 2026)", "uniindia")])],
}
TARGET = {"chitravathi-pumped-storage-adani": (None, None), "premier-energies-naidupeta": (None, None), "google-ai-hub-visakhapatnam": ("2028-07", None), "kakinada-gateway-port": ("2028-09", "2026-07"), "renew-anantapur-hybrid-complex": ("2026-10-27", None), "reliance-compressed-biogas-andhra-pradesh": (None, None)}

# which facts carry the progress of the whole work (oldest first), and which cost is the cost of the whole
PROGRESS = {"nizampatnam-fishing-harbour": [0], "uppada-fishing-harbour": [1, 0], "machilipatnam-fishing-harbour": [0], "machilipatnam-port": [1], "kakinada-gateway-port": [1, 0], "ramayapatnam-port": [1], "mulapeta-port": [1],
            "juvvaladinne-fishing-harbour": [0], "amaravati-assembly": [0], "amaravati-high-court": [0], "amaravati-ngo-towers": [0], "amaravati-secretariat-towers": [0], "tirupati-railway-station": [0]}
NO_COST = set("""kuppam-branch-canal amaravati-capital-city ntr-statue-neerukonda kondaveeti-vagu-flood-works srisailam-temple-works handri-neeva-hnss galeru-nagari-gnss hyderabad-amaravati-expressway pmay-gramin-2-ap pmay-urban-2-ap ap-tidco-houses dixon-tirupati
    iit-tirupati tirumala-meal-complex naidupeta-industrial-city biyyaputhippa-fishing-harbour uttarandhra-sujala-sravanthi ap-ppp-medical-colleges vamsadhara-phase-2 premier-energies-naidupeta nalco-smelter-srikakulam polavaram-project""".split())
COST = {"amaravati-seed-access-road": 1519, "vijayawada-metro": 11009, "amaravati-outer-ring-road": 30491}
FLAG = set("""bhogapuram-airport visakhapatnam-metro vijayawada-metro visakhapatnam-steel-plant aiims-mangalagiri google-ai-hub-visakhapatnam amaravati-high-court amaravati-assembly amaravati-secretariat-towers ntpc-green-hydrogen-hub-pudimadaka
    pinnapuram-pumped-storage-greenko south-coast-railway-zone kia-penukonda sri-city veligonda-project reliance-data-centre-bhogapuram kurnool-ultra-mega-solar-park""".split())
COMPLETED = {"bhogapuram-airport": ("2026-08-17", "Scheduled flights begin", "షెడ్యూల్డ్ విమానాలు మొదలు")}
DISTRICTS = {"SPSR Nellore": "Sri Potti Sri Ramulu Nellore", "Anantapur": "Anantapuramu", "Dr. B. R. Ambedkar Konaseema": "Konaseema", "Sri Potti Sriramulu Nellore": "Sri Potti Sri Ramulu Nellore"}

ALSO_THERE = {"handri-neeva-hnss": ["handri-neeva-1"], "galeru-nagari-gnss": ["galeru-nagari-2"]}  # other phases of the same work, same districts

used = {}


def plain(t):
    """Our own way of working does not belong into texts for visitors."""
    t = FACT_TEXT.get(t, t)
    for a, b in ((r"\bopened pages\b", "pages we read"), (r"\bopened page\b", "page we read"), (r"\ban page we read\b", "a page we read"), (r"\b([Tt]he) opened (reports?)\b", r"\1 \2"), (r"in the pages opened", "in the pages we read"),
                 (r"No page opened reports", "No page we read reports"), (r"could be opened", "was found"), (r"\bfirst promised for\b", "first named for")):
        t = re.sub(a, b, t)
    return t


def L(en, te=None):
    en = plain(en)
    return {"en": en, **({"te": te} if te else {})}


def nice(day):
    found = re.match(r"\d{4}(-\d\d){0,2}", day or "")
    if not found:
        return ""
    p = found.group().split("-")
    return " ".join([str(int(p[2])) if len(p) > 2 else "", MONTH[int(p[1]) - 1] if len(p) > 1 else "", p[0]]).strip()


def make_source(x):
    """url -> id; keeps the line for sources.csv."""
    about = {s["url"]: s for s in x["sources"]}

    def of(url):
        s = about.get(url, {})
        host = re.sub(r"^(www|m|en)\.", "", urlsplit(url).netloc)
        id_ = f"src:o-{re.sub('[^a-z0-9]+', '-', host.lower()).strip('-')}-{hashlib.md5(url.encode()).hexdigest()[:6]}"
        who = s.get("publisher") or host
        used.setdefault(id_, [id_, ", ".join(t for t in (who, nice(s.get("date"))) if t), who, url, "link only", "Page opened on 23 December 2026; own words, single figures with a link", "2026-12-23", "figures"])
        return id_
    return of


def districts():
    from shapely.geometry import Point, shape
    shapes = [(f["properties"]["id"], shape(f["geometry"])) for f in json.loads((HERE.parents[1] / "out/units/districts.geojson").read_text("utf-8"))["features"]]
    return lambda at: next((i for i, s in shapes if s.contains(Point(at))), None)


def apply(items, api):
    body = json.loads(FILE.read_text("utf-8"))["entries"]
    te_file = HERE / "data/opened_te.json"
    te = json.loads(te_file.read_text("utf-8")) if te_file.exists() else {}
    have = {e["id"]: e for e in items}
    inside = districts()
    n = {"c": 0, "s": 0, "l": 0, "new": 0, "pins refused": 0}
    for x in body:
        if x["type"] != "project" or x["slug"] in SKIP:
            continue
        slug, src, tr = x["slug"], make_source(x), te.get(x["slug"], {})
        way, old = SAME.get(slug, ("new", slug))
        kinds = {s["url"]: s["type"] for s in x["sources"]}
        cut = DROP.get(slug, [])
        bad = CUT_TEXT.get(slug)
        fine = lambda *texts: not (bad and any(re.search(bad, t) for t in texts))  # noqa: E731
        facts = []
        for i, f in enumerate(x["facts"]):
            if not fine(f["text"]) or any(k == f["key"] and (v is None or v == f["value"]) for k, v in cut):
                continue
            own = bool(re.search(r"\bown (sum|calculation|conversion|subtraction)|worked out", f["text"]))
            facts.append((i, {"key": "other" if slug in DONATION and f["key"] == "cost" else f["key"], "value": f["value"], "unit": f["unit"], "as_of": f["as_of"], "kind": "estimated" if own else "official" if kinds.get(f["source_url"]) == "official" else "reported", "source": src(f["source_url"]),
                              "note": L(f["text"]), **({"method": f["text"]} if own else {})}))
        at = dict(facts)
        first = src(x["sources"][0]["url"])
        today = L(*TODAY[slug]) if slug in TODAY else L(x["today_en"], tr.get("today"))
        future = None if slug in NO_FUTURE or not x["future_en"] else {**L(x["future_en"], tr.get("future")), "source": first}
        lines = [{"date": t["date"], "type": "milestone", "text": L(t["text"]), "source": src(t["source_url"])} for t in x["timeline"] if fine(t["text"]) and t["date"] not in DROP_DATES.get(slug, [])]
        views = [{"topic": L(d["topic"]), "views": [{"text": L(v["text"]), "source": src(v["source_url"])} for v in d["views"] if fine(v["text"])]} for d in x["disagree"]]
        views = [v for v in views if len(v["views"]) > 1]
        for topic, topic_te, sides in MORE.get(slug, []):
            urls = [h if h.startswith("src:") else next((s["url"] for s in x["sources"] if h in s["url"].replace("-", "")), None) for _, h in sides]
            assert all(urls), (slug, "source of a view is missing")
            views = [v for v in views if v["topic"]["en"] != topic] + [{"topic": L(topic, topic_te), "views": [{"text": L(t), "source": u if u.startswith("src:") else src(u)} for (t, _), u in zip(sides, urls)]}]
        troubles = [{"text": L(p["text"]), "source": src(p["source_url"])} for p in x["problems"] if fine(p["text"])]
        costs = [f for i, f in facts if f["key"] == "cost" and f["unit"] == "crore rupees" and slug not in NO_COST and (slug not in COST or f["value"] == COST[slug])]

        if way == "new":
            e = {"id": "p:" + slug, "name": L(NEW_NAME[slug][0], NEW_NAME[slug][1]) if slug in NEW_NAME else L(x["name_en"], tr.get("name") or x.get("name_te")), "kind": x["kind"], "district": None, "at": None, "position": "district", "progress": [], "money": [], "timeline": [],
                 "promoter": x["promoter"] if slug != "aero-grid-airtrunk-anakapalli" else "Aero Grid Data Network and Data Dynamics", "sec": "opened", "late_months": None, "updated": "2026-12-23"}
            place = x.get("at")
            d = inside(place) if place else None
            name = DISTRICTS.get(x["district"], re.sub(r" \(.*", "", x["district"]))
            wanted = api.CODE.get(name)
            if place and d and (not wanted or d == wanted):
                e.update(at=[round(c, 5) for c in place], position="approximate", pin=L(re.sub(r" \(pin.*?\)", "", x["place"] or name)), pin_source="src:wikipedia-coordinates", district=d)
            else:
                n["pins refused"] += bool(place)
                e["district"] = wanted
            items.append(e)
        else:
            e = have["p:" + old]
            if way != "c":
                e.setdefault("also", [])
                e["also"] = [*e["also"], x["name_en"]]
        n[way] += 1
        named = [api.CODE[k] for k in (DISTRICTS.get(t, t) for t in re.split(r", | and ", re.sub(r" \(.*", "", x["district"]))) if k in api.CODE]
        for y in [e, *(have["p:" + o] for o in ALSO_THERE.get(slug, ()))]:
            if len(named) > 1:
                y["districts"] = named
            elif named and not y.get("district"):
                y["district"] = named[0]
        if old in NAME:
            e["name"] = L(*NAME[old])
        if slug in ALSO:
            e["also"] = [*e.get("also", []), *ALSO[slug]]
        if slug in FLAG:
            e["flag"] = True
        e["opened"] = "2026-12-23"

        status = STATUS.get(slug, x["status"])
        if way != "c" and status:
            if way == "s" and e.get("progress") and slug not in PROGRESS:  # an old percent must not stand under a new date
                p = e["progress"][-1]
                lines.append({"date": p["date"], "type": "other", "text": L(f"The state's survey gives {p['percent']}%", f"రాష్ట్ర సర్వే ప్రకారం {p['percent']}%"), "source": p["source"]})
                e["progress"] = []
            e["status"], e["status_as_of"], e["confidence"] = status, AS_OF.get(slug, x["status_as_of"]), x["confidence"]
            if way == "l":
                e["kind"] = "datacentre" if x["kind"] == "datacentre" else e["kind"]
                e["checked"] = e["status_as_of"]
        if way != "c":
            e["today"] = today
        else:
            e["today"] = {k: " ".join(t for t in ((e.get("today") or {}).get(k), today.get(k)) if t) for k in ("en", "te") if today.get(k)}
        if future:
            e["future"] = future if way != "c" or not e.get("future") else e["future"]
        for i in PROGRESS.get(slug, []):
            f = at[i]
            e.setdefault("progress", []).append({"date": f["as_of"][:7], "percent": f["value"], "source": f["source"]})
        moment = max(e["status_as_of"], *(p["date"] for p in e.get("progress") or [{"date": "0"}]))
        if way != "c":
            date, start = TARGET.get(slug, (x.get("target"), x.get("first_target")))
            iso = lambda t: t if t and re.fullmatch(r"\d{4}(-\d\d){0,2}", t) else None  # noqa: E731
            date, start = iso(date), iso(start)
            before = e.get("target") or {}
            starts = [t for t in (start, before.get("first_target"), before.get("date")) if t]
            if date:
                e["target"] = {"date": date, "first_target": min(starts, default=None), "source": first}
            elif start and not before and slug not in TARGET:
                e["target"] = {"date": start, "first_target": start, "source": first}
        if way in ("new", "s") and costs and slug not in ("lulu-mall-visakhapatnam",):
            c = costs[0]
            text = c["note"]["en"].lower()
            what = "estimate" if "not an approved" in text else "announced" if slug in ("aero-grid-airtrunk-anakapalli", "reliance-consumer-orvakal") else "sanctioned" if re.search(r"sanction|approved", text) else "announced" if re.search(r"invest", text) else "estimate"
            e["money"] = [m for m in e.get("money", []) if m["what"] == "spent"] + [{"crore": c["value"], "what": what, "as_of": c["as_of"], "source": c["source"]}]
        if way == "l":
            for what, topic, unit in (("cost", L("Investment", "పెట్టుబడి"), "crore rupees"), ("jobs", L("Jobs", "ఉద్యోగాలు"), "people")):
                rows = e.get("money" if what == "cost" else "jobs") or []
                now = [f for _, f in facts if f["key"] == what and f["unit"] == unit]
                if rows and now and not any(v["topic"]["en"].startswith(topic["en"]) or (what == "cost" and "nvest" in v["topic"]["en"]) for v in views):
                    listed = rows[0]["crore" if what == "cost" else "value"]
                    if abs(listed - now[0]["value"]) > 0.02 * listed:
                        views.append({"topic": topic, "views": [{"text": L(f"{listed:,.0f} {'crore' if what == 'cost' else 'jobs'}, the state's list (November 2026)", f"{listed:,.0f} {'కోట్లు' if what == 'cost' else 'ఉద్యోగాలు'}, రాష్ట్ర ప్రభుత్వ జాబితా (నవంబర్ 2026)"), "source": rows[0]["source"]},
                                                              {"text": L(f"{now[0]['value']:,.0f}: {now[0]['note']['en']}"), "source": now[0]["source"]}]})
        if slug in COMPLETED:
            d, a, b = COMPLETED[slug]
            lines = [t for t in lines if t["date"] != d] + [{"date": d, "type": "completed", "text": L(a, b), "source": first}]
        spent = {id(at[i]) for i in PROGRESS.get(slug, [])}
        e["facts"] = [*(e.get("facts") or []), *(f for _, f in facts if id(f) not in spent)]
        e["timeline"] = [*e.get("timeline", []), *lines]
        e["disagree"] = [*(e.get("disagree") or []), *views]
        e["problems"] = [*(e.get("problems") or []), *troubles]
    for ln in (HERE / "data/districts_by_name.tsv").read_text("utf-8").splitlines():  # the place in the title is in our units in this district only
        id_, codes = ln.split("\t")
        codes, e = ["d:" + c for c in codes.split(",")], have["p:" + id_]
        if not e.get("district") and not e.get("districts"):
            e.update({"districts": codes} if len(codes) > 1 else {"district": codes[0]})
    print("opened pages:", n, "| Telugu", sum(1 for v in te.values() if v.get("today")), "| sources", len(used))
    register()


def register():
    path = HERE.parents[1] / "sources.csv"
    used.setdefault("src:wikipedia-coordinates", ["src:wikipedia-coordinates", "Coordinates of places", "Wikipedia contributors", "https://en.wikipedia.org/wiki/Special:Nearby", "CC BY-SA 4.0", "Coordinates only", "2026-12-23", "data"])
    text = path.read_text("utf-8")
    known = {r[0] for r in csv.reader(text.splitlines()) if r}
    new = [r for i, r in sorted(used.items()) if i not in known]
    if new:
        with path.open("a", encoding="utf-8", newline="") as f:
            if not text.endswith("\n"):
                f.write("\n")
            csv.writer(f, lineterminator="\n").writerows(new)
