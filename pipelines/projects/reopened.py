"""The 21 changes and 8 better sources of data/reopened_2026-12-31.json (433 published facts opened again from India), one row each.   opened.apply() calls apply(); test_build.py proves every row with holds().

Row: (number in the file, entry, what, key, new values).
  line    a line of the history: key = (date, words of the old text) or (date, words) alone
  fact    a figure: key = (kind, value); a pair (crore, "money") = a row of `money`
  stage   status, status_as_of, status_source, confidence
  text    today or future: key = the field, new = {en, te}
  lines / views   a new line of the history or a disagreement
"""
import json
from pathlib import Path

import opened

DC, HANS = "https://www.deccanchronicle.com/southern-states/andhra-pradesh/", "https://www.thehansindia.com/"
AAI = ("https://www.projectstoday.ai/News/AAI-conducts-pre-feasibility-studies-for-proposed-airports-in-Andhra-Pradesh", "Projects Today", "2026-02")
METER = ("https://newsmeter.in/regional/andhra-pradesh/cm-naidu-sets-december-deadline-for-phase-1-of-andhra-ports-project-749466", "NewsMeter", "2025-06-03")
KUPPAM = ("https://newsarenaindia.com/states/naidu-unveils-industrial-roadmap-for-home-constituency-kuppam/81721", "News Arena India", "2026-07-06")
NHAI = "src:nhai-2026-12"
SRICITY = ("https://sricity.in/en/news_events/jagriti-yatra-2026-delegation-visits-sri-city-for-exposure-to-indias-leading-industrial-ecosystem/", "Sri City", "2026-11-29", "company")
CBG = ("https://www.autocarpro.in/news/ril-plans-rs-1-trillion-investment-in-andhra-pradesh-for-cbg-projects-135034", "Autocar Professional", "2026-10-03")

ROWS = [
    ("1.21", "renew-green-data-centre", "stage", None, {"status": "approved", "status_as_of": "2026-08-12", "status_source": ("https://aptopnews.com/en/articles/sipb-clears-rs-2-08-lakh-crore-investments-in-25-projects", "AP Top News", "2026-08-12")}),
    ("1.24", "kuppam-airport", "line", ("2026-02-09", "Airports Authority"), {"date": "2026-02", "source": AAI}),
    ("1.25", "srikakulam-airport", "line", ("2026-02-09", "Airports Authority"), {"date": "2026-02", "source": AAI}),
    ("1.63", "ntpc-green-hydrogen-hub-pudimadaka", "fact", ("land_acquired", 1600), {"value": 1200, "as_of": "2024-02-22", "source": ("https://powerline.net.in/2024/02/22/ngel-signs-land-lease-agreement-with-apiic-for-integrated-green-hydrogen-hub/", "Power Line", "2024-02-22"),
        "note": {"en": "Land under a lease agreement with the state's industrial corporation (February 2024); about 1,600 acres is the planned size.", "te": "రాష్ట్ర పారిశ్రామిక సంస్థతో లీజు ఒప్పందం కుదిరిన భూమి (2024 ఫిబ్రవరి); ప్రణాళికలోని విస్తీర్ణం సుమారు 1,600 ఎకరాలు."}}),
    ("1.63", "ntpc-green-hydrogen-hub-pudimadaka", "text", "today", {"en": "The hub is planned on about 1,600 acres; 1,200 acres are under a lease agreement. In December 2026 Germany granted up to €29.97 million for its first export plant for green ammonia, by Juno Joule. That company has finished the basic engineering and is choosing a builder.",
        "te": "సుమారు 1,600 ఎకరాల్లో హబ్ ప్రణాళిక; 1,200 ఎకరాలకు లీజు ఒప్పందం ఉంది. ఇక్కడ ఎగుమతి కోసం Juno Joule కట్టనున్న మొదటి గ్రీన్ అమ్మోనియా ప్లాంటుకు జర్మనీ 2026 డిసెంబర్‌లో 2.997 కోట్ల యూరోల వరకు సాయం మంజూరు చేసింది. కంపెనీ ప్రాథమిక ఇంజినీరింగ్ పూర్తి చేసి, నిర్మాణ సంస్థను ఎంపిక చేస్తోంది."}),
    ("1.63", "ntpc-green-hydrogen-hub-pudimadaka", "stage", None, {"status": "preparation"}),
    ("2.8", "kuppam-industrial-programme", "fact", (3847, "money"), {"crore": 9321, "source": KUPPAM}),
    ("2.8", "kuppam-industrial-programme", "fact", ("other", 9322), {"key": "cost", "value": 9321, "as_of": "2026-07-06", "source": KUPPAM, "note": {"en": "Investment proposed for the whole programme of 30 projects.", "te": "30 ప్రాజెక్టుల మొత్తం కార్యక్రమానికి ప్రతిపాదించిన పెట్టుబడి."}}),
    ("2.8", "kuppam-industrial-programme", "fact", ("cost", 3847), {"note": {"en": "First phase only: twelve projects for which foundation stones were laid in July 2026.", "te": "మొదటి దశ మాత్రమే: 2026 జూలైలో శంకుస్థాపన జరిగిన పన్నెండు ప్రాజెక్టులు."}}),
    ("2.19", "bhogapuram-airport", "line", ("2026-08-17", ""), {"source": ("https://telanganatoday.com/bhogapuram-airport-starts-commercial-operations-visakhapatnam-flights-shift-to-new-facility", "Telangana Today", "2026-08-16")}),
    ("2.64", "vakalapudi-annavaram-road", "stage", None, {"status": "construction", "status_as_of": "2026-12-01", "status_source": NHAI}),
    ("2.64", "vakalapudi-annavaram-road", "text", "today", {"en": "The highways authority's list of 1 December 2026 counts this road among the works under way, with 14 August 2026 as the start date. It shows no progress on the site.",
        "te": "జాతీయ రహదారుల సంస్థ 2026 డిసెంబర్ 1 జాబితాలో ఇది అమలులో ఉన్న పనుల్లో ఉంది; ప్రారంభ తేదీ 2026 ఆగస్టు 14. స్థలంలో పురోగతి ఎంతో అందులో లేదు."}),
    ("2.91", "upper-sileru-psp", "stage", None, {"status": "construction", "status_as_of": "2026-07-30"}),
    ("2.108", "sri-city", "stage", None, {"status": "operating", "status_as_of": "2026-11-29", "status_source": SRICITY}),
    ("2.114", "sri-city", "line", ("2026-12-03", "ESIC"), {"date": "2026-12-01", "source": ("https://sricity.in/en/news_events/esic-takes-possession-of-land-for-100-bedded-hospital-at-sri-city/", "Sri City", "2026-12-01", "company"),
        "text": {"en": "Report that the employees' insurance body ESIC took over five acres for a hospital with 100 beds.", "te": "100 పడకల ఆసుపత్రి కోసం ఉద్యోగుల బీమా సంస్థ ESIC ఐదు ఎకరాలు స్వాధీనం చేసుకున్నట్లు నివేదిక."}}),
    ("3.31", "am-green-metals-and-materials", "line", ("2025-11-14", "investment meeting"), {"source": ("https://deccanchronicle.com/southern-states/andhra-pradesh/ap-am-green-sign-mous-to-set-up-2-projects-at-54000-crore-1917766", "Deccan Chronicle", "2025-11-14")}),
    ("3.37", "veligonda", "line", ("2026-08-31", "first phase is opened"), {"text": {"en": "Water starts at 500 cusecs and later reaches 5,000.", "te": "నీరు 500 క్యూసెక్కులతో మొదలై తర్వాత 5,000కు చేరింది."}}),
    ("3.37", "veligonda", "lines", None, {"date": "2026-08-31", "type": "milestone", "text": {"en": "The Chief Minister opens the first phase.", "te": "ముఖ్యమంత్రి మొదటి దశను ప్రారంభించారు."},
        "source": ("https://newsonair.gov.in/andhra-pradesh-cm-n-chandrababu-naidu-inaugurates-first-phase-of-veligonda-project/", "News On AIR (All India Radio)", "2026-08-31", "official")}),
    ("3.44", "biyyaputhippa-fishing-harbour", "stage", None, {"status": "preparation", "status_as_of": "2026-09-21"}),
    ("3.60", "reliance-industries-2", "stage", None, {"status": "announced", "status_as_of": "2026-10-03", "status_source": CBG}),
    ("3.60", "reliance-industries-2", "text", "today", {"en": "Reliance plans 500 plants that make gas from Napier grass grown on barren and waste land. Ground was broken for the first one at Kanigiri on 2 April 2025.",
        "te": "బీడు, బంజరు భూముల్లో పెంచే నేపియర్ గడ్డి నుంచి గ్యాస్ తయారుచేసే 500 ప్లాంట్లు కట్టాలని Reliance ప్రణాళిక. మొదటి ప్లాంటుకు 2025 ఏప్రిల్ 2న కనిగిరిలో భూమిపూజ జరిగింది."}),
    ("4.1", "raiden-infotech-india", "stage", None, {"status": "construction", "status_as_of": "2026-10-09", "status_source": ("https://www.adani.com/newsroom/media-releases/google-breaks-ground-on-india-ai-hub-launching-a-national-industrial-ecosystem", "Adani", "2026-04-28", "company")}),
    ("4.8", "handri-neeva-2", "stage", None, {"status": "construction", "confidence": "low"}),
    ("4.8", "handri-neeva-2", "text", "today", {"en": "More money for lining the canal between km 260 and km 300 was sanctioned in September 2026 and for two further packages in December. The pages we read do not say how far these works are.",
        "te": "260 నుంచి 300 కిలోమీటర్ల మధ్య కాలువ లైనింగ్‌కు 2026 సెప్టెంబర్‌లో, మరో రెండు ప్యాకేజీలకు డిసెంబర్‌లో అదనపు నిధులు మంజూరయ్యాయి. ఈ పనులు ఎంతవరకు వచ్చాయో చూసిన పేజీల్లో లేదు."}),
    ("4.8", "handri-neeva-2", "text", "future", {"en": "The state's irrigation calendar of May 2026 names July 2027 for the second phase.", "te": "రెండో దశకు రాష్ట్ర సాగునీటి క్యాలెండర్ (2026 మే) చెప్పిన గడువు 2027 జూలై.",
        "source": (DC + "naidu-unveils-irrigation-calendar-1955539", "Deccan Chronicle", "2026-05")}),
    ("4.13", "polavaram-left-main-canal", "stage", None, {"status": "partly_operating", "status_as_of": "2026-09-02", "status_source": ("https://www.gktoday.in/godavari-water-reaches-north-andhra-through-polavaram-canal/", "GKToday", "2026-09-02")}),
    ("4.43", "penukonda-medical-college", "stage", None, {"status": "preparation", "status_as_of": "2026-09-14", "status_source": ("https://thesouthfirst.com/andhrapradesh/ap-governments-ppp-model-medical-college-dream-struggles-to-take-off-despite-centres-rs-1468-crore-vgf-push/", "The South First", "2026-09-14")}),
    ("4.53", "galeru-nagari-1", "fact", ("cost", 664.2), {"note": {"en": "Approved to finish the Sri Balaji reservoir near Tirupati. The pages do not agree to which phase of Galeru-Nagari it belongs.", "te": "తిరుపతి దగ్గర శ్రీ బాలాజీ జలాశయం పూర్తి చేయడానికి ఆమోదం. ఇది గాలేరు-నగరిలో ఏ దశకు చెందుతుందో పేజీల్లో ఒకే మాట లేదు."}}),
    ("5.5", "ramayapatnam-port", "fact", ("progress", 80), {"note": {"en": "About 80 percent of the port's construction was done.", "te": "పోర్టు నిర్మాణం సుమారు 80 శాతం పూర్తయింది."}}),
    ("5.23", "ramayapatnam-port", "fact", ("spent", 73.95), {"note": {"en": "Financial progress of the port.", "te": "పోర్టు ఆర్థిక పురోగతి."}}),
    ("5.27", "juvvaladinne-fishing-harbour", "line", ("2026-07-10", "private operator"), {"text": {"en": "Report that the state has approved the call for an operator.", "te": "నిర్వాహక సంస్థ కోసం ఆహ్వానాన్ని రాష్ట్రం ఆమోదించినట్లు నివేదిక."}}),
    ("5.28", "juvvaladinne-fishing-harbour", "line", ("2025-06-04", "97.72"), {"date": "2025-06-03", "source": METER}),
    ("5.29", "machilipatnam-port", "line", ("2025-06-04", "43.25"), {"date": "2025-06-03", "text": {"en": "A state review gives 43.25 percent; full completion is expected by November 2026.", "te": "రాష్ట్ర సమీక్ష ప్రకారం 43.25 శాతం; 2026 నవంబర్ నాటికి పూర్తవుతుందని అంచనా."}}),
    ("5.30", "nizampatnam-fishing-harbour", "line", ("2025-06-04", "81.17"), {"date": "2025-06-03", "source": METER}),
    ("5.32", "uppada-fishing-harbour", "line", ("2025-06-04", "December 2026"), {"date": "2025-06-03"}),
    ("5.37", "kamalapadu-psp", "stage", None, {"status": "preparation", "status_as_of": "2026-02-27"}),
    ("5.45", "budagatlapalem-fishing-harbour", "fact", ("cost", 444.75), {"note": {"en": "Revised cost approved for building the harbour.", "te": "హార్బర్ నిర్మాణానికి ఆమోదించిన సవరించిన వ్యయం."}}),
    # The page behind this row is of 29 January 2026. The Union ministry's own paper of 6 February 2026, which our second round opened, reports awarded contracts, a finished fence and a pipeline being laid:
    # the later date and the official page win; both views stand in the entry (data/read_2026-12-31_planner.json).
    ("5.47", "bulk-drug-park", "stage", None, {"status": "construction", "status_as_of": "2026-02-06", "confidence": "medium"}),
    ("5.47", "bulk-drug-park", "views", "Progress of the works", {}),
]

# The paper that tells the stage of an entry that was checked in the first round (31 December 2026: 26 of the state's list had none). Every page was asked for again; only a page
# that already stands in the entry and says the stage itself is named. (paper, day): the day is that of the paper, or of a later page of the entry that still speaks of the same plan.
# Without one, on purpose:
#   page not readable: cognizant-technology-solutions-india (403); ail-dixon-technologies: only in a figure;
#   the page does not say the stage of this entry: averon-panels, hwaseung-enterprise, npspl-advanced-materials (foundation stones "for several projects", none named),
#   advanced-system-in-package-technologies (written the day before the ceremony).
STAGE_PAPER = {
    "chettinad-cement-corporation-expansion": ("src:o-psuwatch-com-956175", "2026-05-14"),       # the cabinet approves the enlargement
    "infinx-technology-solutions": ("src:o-deccanchronicle-com-231e8f", "2026-06-29"),            # the state gives its nod and the land
    "eclat-health-solutions": ("src:o-deccanchronicle-com-231e8f", "2026-06-29"),
    "ctrls-datacenters": ("src:o-deccanchronicle-com-231e8f", "2026-06-29"),
    "sify-data-centre": ("src:o-deccanchronicle-com-231e8f", "2026-06-29"),                       # land for the second phase allotted in two parts: preparation
    "adani-hydro-energy-eleven": ("src:o-deccanchronicle-com-ddfc6e", "2026-05-20"),              # the investment board clears the allotment
    "arcelormittal-nippon-steel-plant": ("src:o-constructionworld-in-f09c20", "2026-03-26"),      # building began on 25 March
    "raymond-jk-maini-precision-technology-ltd": ("src:o-deccanchronicle-com-e02ae8", "2026-10-12"),  # foundation stone in November 2025; on 12 October 2026 the company still speaks of the planned factory
    "silverspark-apparel-raymond-group": ("src:o-deccanchronicle-com-e02ae8", "2025-11-15"),      # foundation stone
    "waaree-energy-storage-systems-wesspl": ("src:o-powerline-net-in-226115", "2026-02-20"),      # approved in principle by the investment board
    "royal-enfield": ("src:o-thehansindia-com-5836f1", "2026-05-08"),                             # cleared by the investment board; the page of 18 May speaks of a plan only
    "am-ai-factory": ("src:o-deccanchronicle-com-b1c9bd", "2026-11-10"),                          # cleared by the cabinet
    "data-centre-holdings-india": ("src:o-aptopnews-com-563043", "2026-08-12"),                   # approved by the investment board
    "reliance-industries": ("src:o-thehansindia-com-a1692e", "2026-11-10"),                      # about 25 acres more by the cabinet; it was credited to another paper until the page was found
    "tillman": ("src:o-analyticsindiamag-com-4becba", "2025-11-13"),                              # memorandum: announced
    "dalmia-cement-bharat-expansion-2": ("src:o-nbmcw-com-3c5de2", "2026-07-15"),                 # foundation stone laid, no building reported: preparation, as in all entries of this kind
}
# CONTRACT.md: preparation = land, clearance, tender. Land counts when an order, the cabinet or an authority has given it, not when a company asks for it or a board clears a plan "on 200 acres".
# A foundation stone without a word of building is preparation too. Read one by one on 31 December 2026: (paper, day), or None = paper and day stay as they are.
PREPARATION = {
    "dalmia-cement-bharat-expansion-2": None, "infinx-technology-solutions": None, "eclat-health-solutions": None, "ctrls-datacenters": None, "royal-enfield": None,
    "dixon-technologies-india": None, "skicorp": None, "jakson-integrated-solar": None, "renaissance-solar-and-electronic-material": None,  # the cabinet clears the land
    "shree-cement": ("src:o-defence-newsd-in-e3437d", "2026-12-02"),              # 452 acres by the cabinet in October
    "shree-cement-anakapalli": None, "ferno-glass-tirupati": None, "aero-grid-airtrunk-anakapalli": None,
    "reliance-consumer-orvakal": ("src:o-thehansindia-com-cb6fe8", "2026-12-24"),
    "nielit-quantum-ai-campus-nidamarru": None,                                   # 8.5 acres from the capital authority
    "wind-119mw-tadipatri": None,                                                 # government land leased
    "infosys": ("src:o-thehansindia-com-205531", "2026-10-26"),                   # 20 acres allotted
    "tata-consultancy-services-2": ("src:o-outlookbusiness-com-3bf0a9", "2025-12-20"),  # land by the cabinet in April 2025; the page of December plans the foundation stone
    "burripalem-3d-printed-houses": ("src:o-newsonair-gov-in-0bc0b3", "2026-10-04"), "uddanam-water-phase-2": ("src:o-deccanchronicle-com-0ac686", "2025-06-29"),  # foundation stone
}
ANNOUNCED = {"lulu-group": ("src:o-channeliam-com-0070b3", "2026-01-27")}  # a memorandum, and building "soon": no land, clearance or tender in the page


def found(e, what, key):
    """The place in the entry that a row speaks of."""
    if what == "line":
        return next((t for t in e.get("timeline") or [] if t["date"] == key[0] and key[1] in t["text"]["en"]), None)
    if key[1] == "money":
        return next((m for m in e.get("money") or [] if m["crore"] == key[0] and m["what"] != "spent"), None)
    return next((f for f in e.get("facts") or [] if (f["key"], f["value"]) == key), None)


def source(v):
    return opened.paper(*v) if isinstance(v, tuple) else v


def apply(items):
    have = {e["id"][2:]: e for e in items}
    for no, id_, what, key, new in ROWS:
        e, new = have[id_], {k: source(v) if k.endswith("source") else v for k, v in new.items()}
        if what == "stage":
            before, place = {k: e.get(k) for k in new}, e
        elif what == "text":
            before, place = (e.get(key) or {}).get("en"), e.setdefault(key, {})
            new = {**({"source": place["source"]} if place.get("source") and "source" not in new else {}), **new}
            place.clear()
        elif what == "lines":
            before, place = None, {}
            e["timeline"].append(place)
        elif what == "views":
            assert any(d["topic"]["en"] == key for d in e["disagree"]), (no, id_)
            continue
        else:
            place = found(e, what, key)
            if place is None:
                raise SystemExit(f"reopened.py {no}: {id_} has no {what} {key} any more; read the row again")
            before = {k: place.get(k) for k in new}
        place.update(new)
        if what == "stage" and e.get("checked") and new.get("status_as_of"):
            e["checked"] = new["status_as_of"]  # the day of the paper that tells the stage
        if new.get("note") and "method" in place:
            place.pop("method")
        show = lambda v: json.dumps(v, ensure_ascii=False)[:110]  # noqa: E731
        print("   ", no, id_, what, key or "", show(before), "->", show({k: v for k, v in new.items() if k != "te"}))


LINES = {"shree-cement": {"date": "2026-10-29", "type": "milestone", "text": {"en": "Cabinet clears the land.", "te": "భూమి ఇవ్వడాన్ని మంత్రివర్గం ఆమోదించింది."}, "source": "src:o-defence-newsd-in-e3437d"},
         "berger-paints-hindupur": {"date": "2026-09-08", "type": "other", "text": {"en": "Company notice to the stock exchange: commercial production of the new solvent-based paint unit \"shall commence\" on 9 September 2026.",
                                    "te": "కొత్త సాల్వెంట్ ఆధారిత పెయింట్ యూనిట్‌లో వాణిజ్య ఉత్పత్తి 2026 సెప్టెంబర్ 9న మొదలవుతుందని కంపెనీ స్టాక్ ఎక్స్ఛేంజీకి తెలిపింది."}, "source": "src:o-nsearchives-nseindia-com-d758ec"}}
# Two entries of one company at one place; no page says that they are one work (150 crore in the state's list, 188 and 176 crore in the press). They stay two, and each card names the other (the other half: `today` of berger-paints-hindupur).
SEE = {"berger-paints-india-expansion": {"en": "Berger Paints has another entry at the same place, \"Berger Paints new factory, Hindupur\"; no page we read says whether the two are one project.",
                                         "te": "ఇదే చోట \"Berger Paints కొత్త ఫ్యాక్టరీ, హిందూపురం\" అని మరో ప్రాజెక్టు ఉంది; రెండూ ఒకటేనా అనేది మేము చూసిన పేజీల్లో లేదు."}}
# Sentences set right after the pages were read once more on 31 December 2026: (entry, old English) -> new text.
WORDS = {
    # The page prints 1.99 lakh acres, but its own parts add up to 1.00 lakh, and it calls that 97 percent.
    ("polavaram", "1.99 lakh acres, with 97,120 acres bought and 2,979 acres missing (18 December 2026)."): {
        "en": "97,120 acres bought and 2,979 missing, together 1.00 lakh acres; the same page also prints 1.99 lakh as the need (18 December 2026).",
        "te": "97,120 ఎకరాలు సేకరించారు, 2,979 ఎకరాలు మిగిలాయి: మొత్తం 1.00 లక్ష ఎకరాలు; అదే పేజీలో అవసరం 1.99 లక్షల ఎకరాలు అని కూడా ఉంది (2026 డిసెంబర్ 18)."},
    ("polavaram", "Share of the 1.99 lakh acres needed that has been acquired; the rest is due by January 2027."): {
        "en": "Share of the land needed that has been acquired; the rest is due by January 2027.", "te": "కావాల్సిన భూమిలో సేకరించిన భాగం; మిగతాది 2027 జనవరి నాటికి రావాలి."},
    ("amaravati-outer-ring-road", "195.13 km including the 5.2 km link road."): {
        "en": "195.13 km: a ring of 189.93 km and a link road of 5.2 km.", "te": "195.13 కి.మీ.: 189.93 కి.మీ. రింగ్ రోడ్డు, 5.2 కి.మీ. లింకు రోడ్డు."},
}


def set_right(items):
    have = {e["id"][2:]: e for e in items}
    for (id_, old), new in WORDS.items():
        e = have[id_]
        places = [v["text"] for d in e.get("disagree") or [] for v in d["views"]] + [f["note"] for f in e.get("facts") or [] if f.get("note")]
        hit = [t for t in places if t.get("en") == old]
        assert hit, (id_, old)
        for t in hit:
            t.clear()
            t.update(new)


def stage_papers(items):
    have = {e["id"][2:]: e for e in items}
    for id_, line in LINES.items():
        have[id_]["timeline"].append(dict(line))
    for id_, more in SEE.items():
        have[id_]["today"] = {k: f"{have[id_]['today'][k]} {more[k]}" for k in ("en", "te")}
    set_right(items)
    for id_, (paper, day) in STAGE_PAPER.items():
        have[id_].update(status_source=paper, status_as_of=day, checked=day)
    for stage, rows in (("preparation", PREPARATION), ("announced", ANNOUNCED)):
        for id_, told in rows.items():
            e = have[id_]
            e["status"] = stage
            if told:
                e.update(status_source=told[0], status_as_of=told[1], **({"checked": told[1]} if e.get("checked") else {}))
    have["arcelormittal-nippon-steel-plant"]["confidence"] = "medium"  # one trade magazine tells of the start of building
    for id_ in [*STAGE_PAPER, *PREPARATION, *ANNOUNCED]:
        e = have[id_]
        assert not e.get("status_source") or f'"{e["status_source"]}"' in json.dumps([e.get("timeline"), e.get("facts")]), id_


def holds(e, what, key, new):
    """Is the new state in the written entry?"""
    want = {k: source(v) if k.endswith("source") else v for k, v in new.items()}
    fits = lambda place: all((place.get(k) or {}).get("en") == v["en"] if isinstance(v, dict) else place.get(k) == v for k, v in want.items())  # noqa: E731
    if what == "stage":
        return fits(e)
    if what == "text":
        return (e.get(key) or {}).get("en") == want["en"]
    if what == "views":
        return any(d["topic"]["en"] == key for d in e["disagree"])
    rows = e["timeline"] if what in ("line", "lines") else e["money"] if key[1] == "money" else e["facts"]
    old = found(e, what, key) if what in ("line", "fact") and ("date" in new or "value" in new or "crore" in new) else None
    return any(fits(r) for r in rows) and old is None


def numbers():
    """Rows of the file that ask for something."""
    rows = json.loads((Path(__file__).parent / "data/reopened_2026-12-31.json").read_text("utf-8"))["facts"]
    return {r["no"] for r in rows if r["result"] != "equal"}
