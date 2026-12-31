"""What happened here before: floods, droughts, highest temperatures. Only figures read on opened official pages.

    PYTHONPATH=. python pipelines/safety/past.py        writes out/safety/past.json
"""
import json
import shapely
from shapely.geometry import shape
from pipelines.safety.common import ROOT

AP = ["s:28"]
ATLAS = ("src:nrsc-flood-atlas", "https://www.nrsc.gov.in/nrscnew/assets/pdf/DMSP/FloodAffectedAreaAtlas_Digital.pdf", "2022")
SES = ("src:ap-ses-2024-25", "https://d1iqs11s118g8j.cloudfront.net/uploads/index-docs/AP_Socio_Economic_Survey_2024_25.pdf", "2024-12")
KDP = ("src:kadapa-dm-plan", "https://kadapa.ap.gov.in/district-disaster-management-plan/", "2026-12-23")
PIB = ("src:pib-ndrf-drought-2019", "https://www.pib.gov.in/newsite/PrintRelease.aspx?relid=190962", "2019-06-28")
NRSC = ("src:nrsc-budameru-2024", "https://apsac.ap.gov.in/wp-content/uploads/2024/09/Budameru_Flood%20Modelling_NRSC.pdf", "2024-09")
IMD = ("src:imd-normals-1981-2010", "https://imdpune.gov.in/library/public/1981-2010%20CLIM%20NORMALS%20(STATWISE).pdf", "2010")
ITEMS = [  # kind, year, units, en, te, value, unit, page
 ("flood", 2005, AP, "Floods in July and August and again in September: the Tungabhadra and Krishna rose.", "జూలై, ఆగస్టులో, మళ్లీ సెప్టెంబర్‌లో వరదలు: తుంగభద్ర, కృష్ణా నదుల్లో నీటిమట్టం పెరిగింది.", None, None, ATLAS),
 ("flood", 2006, AP, "Floods on the Godavari and Sabari, 5 to 18 August.", "గోదావరి, శబరి నదుల్లో వరదలు, ఆగస్టు 5 నుంచి 18 వరకు.", None, None, ATLAS),
 ("flood", 2007, AP, "Floods in June after a depression in the Bay of Bengal, and again in October.", "బంగాళాఖాతంలో వాయుగుండం తర్వాత జూన్‌లో వరదలు, మళ్లీ అక్టోబర్‌లో.", None, None, ATLAS),
 ("flood", 2008, AP, "Floods in August, September and November.", "ఆగస్టు, సెప్టెంబర్, నవంబర్‌లో వరదలు.", None, None, ATLAS),
 ("flood", 2009, ["d:511"], "Flood of the first week of October in Kurnool town: backwater of the Srisailam dam and an inflow never seen before.", "అక్టోబర్ మొదటి వారంలో కర్నూలు పట్టణంలో వరద: శ్రీశైలం డ్యామ్ బ్యాక్‌వాటర్, అంతకు ముందు ఎప్పుడూ రానంత వరద నీరు.", None, None, ATLAS),
 ("flood", 2009, ["d:755"], "In October the Kundu river surrounded the town of Nandyal for 5 days.", "అక్టోబర్‌లో కుందూ నది నీరు నంద్యాల పట్టణాన్ని 5 రోజుల పాటు చుట్టుముట్టింది.", None, None, KDP),
 ("flood", 2010, AP, "Cyclone Laila in May; floods after heavy rain in September and November.", "మేలో లైలా తుఫాను; సెప్టెంబర్, నవంబర్‌లో భారీ వర్షాల తర్వాత వరదలు.", None, None, ATLAS),
 ("flood", 2012, AP, "Floods after the rain of Cyclone Nilam in the first week of November.", "నవంబర్ మొదటి వారంలో నీలం తుఫాను వర్షాల తర్వాత వరదలు.", None, None, ATLAS),
 ("flood", 2015, AP, "Floods after heavy rain.", "భారీ వర్షాల తర్వాత వరదలు.", None, None, ATLAS),
 ("flood", 2018, ["d:519"], "Floods in October under the influence of Cyclone Titli.", "అక్టోబర్‌లో తిత్లీ తుఫాను ప్రభావంతో వరదలు.", None, None, ATLAS),
 ("flood", 2019, AP, "Floods in August: the Godavari and Krishna rose.", "ఆగస్టులో వరదలు: గోదావరి, కృష్ణా నదుల్లో నీటిమట్టం పెరిగింది.", None, None, ATLAS),
 ("flood", 2022, AP, "Floods: the Godavari and Sabari rose.", "వరదలు: గోదావరి, శబరి నదుల్లో నీటిమట్టం పెరిగింది.", None, None, ATLAS),
 ("flood", 2024, AP, "Heavy rain and floods from July to September; 1,256 repair works on roads were needed.", "జూలై నుంచి సెప్టెంబర్ వరకు భారీ వర్షాలు, వరదలు; రోడ్లకు 1,256 మరమ్మతు పనులు అవసరమయ్యాయి.", 1256, "works", SES),
 ("flood", 2024, ["d:749"], "Flood in parts of Vijayawada: 177.2 mm of rain in one day on 31 August at Prakasam Barrage; the Budameru rose.", "విజయవాడలో కొన్ని ప్రాంతాల్లో వరద: ఆగస్టు 31న ప్రకాశం బ్యారేజీ వద్ద ఒకే రోజు 177.2 మి.మీ. వర్షం; బుడమేరు పొంగింది.", 177.2, "mm in a day", NRSC),
 ("flood", 2001, ["d:504"], "Floods in October on the Papagni, Kundu, Bahuda and Sagileru; 73,488 houses were damaged.", "అక్టోబర్‌లో పాపాఘ్ని, కుందూ, బాహుదా, సగిలేరు నదుల్లో వరదలు; 73,488 ఇళ్లు దెబ్బతిన్నాయి.", 73488, "houses", KDP),
 ("drought", 2016, AP, "Drought in the monsoon season: the central government approved ₹518.93 crore from its disaster fund.", "ఖరీఫ్‌లో కరువు: కేంద్ర ప్రభుత్వం విపత్తుల నిధి నుంచి ₹518.93 కోట్లు ఆమోదించింది.", 518.93, "crore rupees", PIB),
 ("drought", 2018, AP, "Drought in the monsoon season: the central government approved ₹900.40 crore from its disaster fund.", "ఖరీఫ్‌లో కరువు: కేంద్ర ప్రభుత్వం విపత్తుల నిధి నుంచి ₹900.40 కోట్లు ఆమోదించింది.", 900.4, "crore rupees", PIB),
 ("drought", 2018, ["d:504"], "Declared drought-hit in the district of that time: 51 mandals in the monsoon season (all of them) and 43 in the winter season.", "అప్పటి జిల్లాలో కరువు మండలాలుగా ప్రకటించినవి: ఖరీఫ్‌లో 51 (అన్ని మండలాలూ), రబీలో 43.", 51, "mandals", KDP),
 ("drought", 2023, AP, "The state declared 103 mandals drought-hit in the monsoon season and 87 in the winter season that followed.", "ఖరీఫ్‌లో 103 మండలాలను, ఆ తర్వాతి రబీలో 87 మండలాలను రాష్ట్ర ప్రభుత్వం కరువు మండలాలుగా ప్రకటించింది.", 103, "mandals", SES),
]
MONTH = {5: ("May", "మే"), 6: ("June", "జూన్")}
HEAT = [  # station, Telugu, lon, lat (degrees and minutes of the book), highest, day, month, year
 ("Anantapur", "అనంతపురం", 77.617, 14.683, 44.1, 20, 5, 2005), ("Arogyavaram", "ఆరోగ్యవరం", 78.5, 13.533, 40.6, 2, 6, 2003), ("Bapatla", "బాపట్ల", 80.467, 15.9, 47.4, 31, 5, 2003),
 ("Kadapa", "కడప", 78.833, 14.483, 46.1, 18, 5, 1906), ("Gannavaram", "గన్నవరం", 80.8, 16.533, 48.8, 11, 5, 2002), ("Kakinada", "కాకినాడ", 82.233, 16.95, 47.2, 8, 6, 1923),
 ("Kavali", "కావలి", 79.983, 14.9, 47.2, 31, 5, 2003), ("Kurnool", "కర్నూలు", 78.067, 15.833, 45.6, 10, 5, 1921), ("Machilipatnam", "మచిలీపట్నం", 81.133, 16.183, 47.8, 25, 5, 1906),
 ("Nandyal", "నంద్యాల", 78.483, 15.467, 48.2, 11, 5, 1994), ("Narsapur", "నర్సాపురం", 81.7, 16.433, 46.1, 31, 5, 1998), ("Nellore", "నెల్లూరు", 79.983, 14.45, 46.7, 15, 5, 1892),
 ("Nidadavolu", "నిడదవోలు", 81.667, 16.917, 48.9, 26, 5, 1962), ("Ongole", "ఒంగోలు", 80.05, 15.567, 47.4, 31, 5, 2003), ("Rentachintala", "రెంటచింతల", 79.55, 16.55, 49.9, 28, 5, 2003),
 ("Tuni", "తుని", 82.55, 17.35, 47.5, 30, 5, 1998), ("Visakhapatnam", "విశాఖపట్నం", 83.233, 17.717, 45.4, 9, 6, 1995),
]


def main() -> None:
    items = []
    for kind, year, units, en, te, value, unit, (src, url, as_of) in ITEMS:
        items.append({"kind": kind, "year": year, "units": units, "text": {"en": en, "te": te}, **({"value": value, "unit": unit} if value is not None else {}), "as_of": as_of, "source": src, "url": url})
    areas = [(f["properties"]["id"], shapely.make_valid(shape(f["geometry"]))) for f in json.loads((ROOT / "out/units/districts.geojson").read_text("utf-8"))["features"]]
    top = max(h[4] for h in HEAT)
    for name, te, lon, lat, value, day, month, year in HEAT:
        p = shapely.Point(lon, lat); unit = min(areas, key=lambda a: a[1].distance(p)); assert unit[1].distance(p) < 0.02, name
        items.append({"kind": "heat", "year": year, "units": [unit[0]] + (AP if value == top else []),
                      "text": {"en": f"{name}: {value} °C on {day} {MONTH[month][0]} {year}, the highest up to 2010 in the tables of the weather department.",
                               "te": f"{te}: {year} {MONTH[month][1]} {day}న {value} °C; వాతావరణ శాఖ పట్టికల్లో 2010 వరకు ఇదే అత్యధికం."},
                      "value": value, "unit": "°C", "date": f"{year}-{month:02d}-{day:02d}", "as_of": IMD[2], "source": IMD[0], "url": IMD[1]})
        print(name, unit[0])
    items.sort(key=lambda x: (x["kind"], -x["year"]))
    (ROOT / "out/safety/past.json").write_text(json.dumps({"items": items}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(len(items), "items")


if __name__ == "__main__":
    main()
