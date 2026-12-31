"""Entries written by hand. Every figure was read in the paper named beside it (page numbers of the PDF in docs/status/projects.md of the app repository).

SES = Socio Economic Survey 2024-25 of the state, state of November/December 2024. The card shows the date of each figure.
"""
from derive import MO  # the newest report of the ministry

SES, ST, GIS, NH = "src:ap-ses-2024-25", "src:ap-projects-2026-11", "src:apcrda-gis", "src:nhai-2026-12"


def L(en, te=None):
    return {"en": en, **({"te": te} if te else {})}


def line(date, type_, en, te=None, src=SES):
    return {"date": date, "type": type_, "text": L(en, te), "source": src}


# Additions to entries that come from the MoSPI list. Keys: slug. {percent}, {spent}, {month}, {first} are filled by build.py from the newest report; `idle` replaces `today` while the report says 0%.
ENRICH = {
    "polavaram": dict(
        name_te="పోలవరం సాగునీటి ప్రాజెక్టు", promoter="Water Resources Department, Andhra Pradesh; national project",
        today=L("Main dam on the Godavari under construction. MoSPI reports {percent}% physical progress and ₹{spent} crore spent ({month}).",
                "గోదావరిపై ప్రధాన డ్యామ్ నిర్మాణంలో ఉంది. {month} నాటికి {percent}% పని పూర్తయిందని, ₹{spent} కోట్లు ఖర్చయ్యాయని కేంద్ర నివేదిక చెబుతోంది."),
        future={**L("Irrigation for 7.20 lakh acres, 960 MW of hydropower, 80 TMC a year moved to the Krishna, and drinking water for 28.5 lakh people in 540 villages, says the state's survey.",
                    "7.20 లక్షల ఎకరాలకు సాగునీరు, 960 మెగావాట్ల జలవిద్యుత్, ఏడాదికి కృష్ణా నదికి 80 టీఎంసీల మళ్లింపు, 540 గ్రామాల్లో 28.5 లక్షల మందికి తాగునీరు లక్ష్యమని రాష్ట్ర సర్వే చెబుతోంది."), "source": SES},
        timeline=[line("1941", "other", "Project first thought of"), line("2005", "started", "Work began under the Jalayagnam programme", "జలయజ్ఞం కార్యక్రమం కింద పనులు మొదలయ్యాయి"),
                  line("2014", "milestone", "Made a national project by the AP Reorganisation Act", "ఏపీ పునర్విభజన చట్టంతో జాతీయ ప్రాజెక్టు అయింది")],
        disagree=[{"topic": L("How much is done", "ఎంత పూర్తయింది"), "views": [
            {"text": L("MoSPI: {percent}% physical progress ({month})"), "source": MO},
            {"text": L("State survey: overall 53.47%; works alone 77%; \"23% progress is achieved considering Land Acquisition and Rehabilitation & Resettlement\" (December 2024)", "రాష్ట్ర సర్వే: మొత్తం 53.47%; పనులు మాత్రమే 77%; \"భూసేకరణ, పునరావాసం పరిగణనలోకి తీసుకుంటే 23% పురోగతి\" (డిసెంబర్ 2024)"), "source": SES},
            {"text": L("Same survey, annexure 7.2: 78.64% of the work done, target 2027"), "source": SES}]}],
        problems=[{"text": L("The state's survey of 2024-25 reports 23% progress \"considering land acquisition and rehabilitation and resettlement\"; it does not explain the figure further."), "source": SES}]),
    "thotapalli-barrage": dict(name_te="తోటపల్లి బ్యారేజీ", today=L("{percent}% complete by the MoSPI report of {month}; the original date in the reports is {first}.", "{month} నివేదిక ప్రకారం {percent}% పూర్తి; నివేదికల్లో ఉన్న అసలు గడువు {first}."),
        disagree=[{"topic": L("How much is done", "ఎంత పూర్తయింది"), "views": [{"text": L("MoSPI: {percent}% ({month})"), "source": MO},
                  {"text": L("State survey: main project 84.77%, Gajapathinagaram branch canal 43.90% (December 2024)"), "source": SES}]}]),
    "amaravati-railway": dict(name_te="అమరావతి రైలు మార్గం: ఎర్రుపాలెం, అమరావతి, నంబూరు, 57 కి.మీ.",
        today=L("Physical progress {percent}% and ₹{spent} crore spent by the MoSPI report of {month}.", "{month} నివేదిక ప్రకారం భౌతిక పని {percent}%; ₹{spent} కోట్లు ఖర్చయ్యాయి."),
        idle=L("Approved, no physical work reported: 0% in {month}, ₹{spent} crore spent.", "ఆమోదం లభించింది; {month} నాటికి భౌతిక పని 0%; ₹{spent} కోట్లు ఖర్చయ్యాయి."),
        future={**L("A new 57 km line from Errupalem through Amaravati to Namburu.", "ఎర్రుపాలెం నుంచి అమరావతి మీదుగా నంబూరుకు 57 కి.మీ. కొత్త రైలు మార్గం."), "source": MO}),
    "krishnapatnam-node": dict(name_te="కృష్ణపట్నం పారిశ్రామిక నోడ్, మొదటి దశ", future={**L("Start-up area of 2,500 acres in an industrial node of 10,834.5 acres on the Chennai–Bengaluru corridor."), "source": SES}),
    "orvakal-node": dict(name_te="ఓర్వకల్లు పారిశ్రామిక ప్రాంతం", future={**L("Phase 1 covers 2,621 acres on the Hyderabad–Bengaluru corridor."), "source": SES},
                         timeline=[line("2024-08-28", "approved", "Approved by the Cabinet Committee on Economic Affairs", "కేంద్ర మంత్రివర్గ ఆర్థిక వ్యవహారాల కమిటీ ఆమోదించింది")]),
    "kopparthi-node": dict(name_te="కొప్పర్తి పారిశ్రామిక ప్రాంతం", future={**L("Phase 1 covers 2,596 acres on the Visakhapatnam–Chennai corridor."), "source": SES},
                           timeline=[line("2024-08-28", "approved", "Approved by the Cabinet Committee on Economic Affairs", "కేంద్ర మంత్రివర్గ ఆర్థిక వ్యవహారాల కమిటీ ఆమోదించింది")]),
    "vijayawada-airport-terminal": dict(name_te="విజయవాడ విమానాశ్రయం: కొత్త ఇంటిగ్రేటెడ్ టెర్మినల్"),
    "rajahmundry-airport-terminal": dict(name_te="రాజమహేంద్రవరం విమానాశ్రయం: కొత్త టెర్మినల్"),
    "kadapa-airport-terminal": dict(name_te="కడప విమానాశ్రయం: కొత్త టెర్మినల్"),
    "kurnool-4-grid": dict(name_te="కర్నూలు-4 పునరుత్పాదక విద్యుత్ జోన్: 4.5 గిగావాట్ల గ్రిడ్ అనుసంధానం"),
    "anantapur-2-grid": dict(name_te="అనంతపురం-2 పునరుత్పాదక విద్యుత్ జోన్: 4.5 గిగావాట్ల గ్రిడ్ అనుసంధానం"),
    "tribal-university": dict(name_te="కేంద్రీయ గిరిజన విశ్వవిద్యాలయ క్యాంపస్, మొదటి దశ"),
    "esic-hospital-sheelanagar": dict(name_te="ఈఎస్‌ఐసీ ఆసుపత్రి, షీలానగర్ (350 + 50 పడకలు)"),
    "nadikude-srikalahasti-line": dict(name_te="నడికుడి–శ్రీకాళహస్తి రైలు మార్గం, 308.7 కి.మీ."),
    "kotipalli-narsapur-line": dict(name_te="కోటిపల్లి–నరసాపురం రైలు మార్గం, 57 కి.మీ."),
    "vijayawada-gudur-third-line": dict(name_te="విజయవాడ–గూడూరు మూడో రైలు మార్గం, 288 కి.మీ."),
    "guntakal-guntur-doubling": dict(name_te="గుంతకల్లు–గుంటూరు రెండో రైలు మార్గం, 401 కి.మీ."),
}
SECTION = {1: "కోడూరు–వనవోలు", 2: "వనవోలు–వంకరకుంట", 3: "వంకరకుంట–ఒద్దులపల్లె", 4: "ఒద్దులపల్లె–నల్లచెరువుపల్లె", 5: "నల్లచెరువుపల్లె–యెర్రగుడిపాడు", 6: "యెర్రగుడిపాడు–ఆదిరెడ్డిపల్లె", 13: "మర్రిపూడి–సోమవరప్పాడు", 14: "సోమవరప్పాడు–ముప్పవరం"}
for i in range(1, 15):
    ENRICH[f"blr-vijayawada-{i}"] = dict(name_te=f"బెంగళూరు–విజయవాడ ఎక్స్‌ప్రెస్‌వే, ప్యాకేజీ {i}" + (f" ({SECTION[i]})" if i in SECTION else ""))
for i in range(1, 5):
    ENRICH[f"raipur-vizag-{i}"] = dict(name_te=f"రాయ్‌పూర్–విశాఖపట్నం రహదారి, ప్యాకేజీ {i}")

FLAG = set(ENRICH) | {"kg-basin-98-2", "gudur-renigunta-third-line", "vijayawada-bypass-3", "kadapa-orampadu-road", "vakalapudi-annavaram-road"}


def P(slug, en, te, kind, district, at, position, status, as_of, **k):
    return dict(id=f"p:{slug}", name=L(en, te), kind=kind, district=district, at=at, position=position, status=status, status_as_of=as_of, confidence="high", flag=True, **k)


def money(crore, what, as_of, src=SES):
    return {"crore": crore, "what": what, "as_of": as_of, "source": src}


def prog(date, pct, what=None, src=SES):
    return {"date": date, "percent": pct, "source": src, **({"what": L(what)} if what else {})}


FISH = {"Sanctioned and contracted; the survey of 2024-25 names begun preparatory works only at Budagatlapalem and Pudimadaka.": "మంజూరై, కాంట్రాక్టు ఇచ్చారు; సన్నాహక పనులు మొదలైనట్లు 2024-25 సర్వే బుడగట్లపాలెం, పూడిమడకలకు మాత్రమే చెబుతోంది.",
        "Preparatory works for breakwater and roads have begun (November 2024).": "బ్రేక్‌వాటర్, రోడ్ల సన్నాహక పనులు మొదలయ్యాయి (నవంబర్ 2024)."}
PORT_FUTURE = "The maritime board also proposes a second phase of this port by 2047."
OWN = [
    P("ramayapatnam-port", "Ramayapatnam port", "రామాయపట్నం పోర్టు", "port", "Prakasam", "Ramayapatnam@Prakasam", "approximate", "construction", "2024-11",
      promoter="Ramayapatnam Port Development Corporation (state)",
      money=[money(4929.39, "sanctioned", "2024-11")],
      timeline=[line("2020-02", "approved", "State allows a company for the port"), line("2021-07-30", "started", "Construction contract signed (₹2,634.65 crore)", "నిర్మాణ ఒప్పందం కుదిరింది (₹2,634.65 కోట్లు)")],
      today=L("Four berths being built. By part: breakwaters 82.18%, dredging 56.80%, berths 39.15%, buildings on shore 20.84% (November 2024). The survey prints an overall 30.09%, the same figure as for Mulapeta.",
              "నాలుగు బెర్తుల నిర్మాణం జరుగుతోంది. భాగాల వారీగా: బ్రేక్‌వాటర్లు 82.18%, డ్రెడ్జింగ్ 56.80%, బెర్తులు 39.15%, తీరంలోని భవనాలు 20.84% (నవంబర్ 2024). సర్వేలో మొత్తం 30.09% అని ఉంది (మూలపేటకూ అదే సంఖ్య)."),
      future={**L("Phase 1: 34.04 million tonnes a year. " + PORT_FUTURE, "మొదటి దశ: ఏడాదికి 3.404 కోట్ల టన్నులు. ఈ పోర్టుకు 2047 నాటికి రెండో దశను కూడా మారిటైమ్ బోర్డు ప్రతిపాదిస్తోంది."), "source": SES}),
    P("machilipatnam-port", "Machilipatnam port", "మచిలీపట్నం పోర్టు", "port", "Krishna", [81.2329, 16.2186], "exact", "construction", "2024-11",
      promoter="Machilipatnam port company of the state maritime board", progress=[prog("2024-11", 28.09)], money=[money(5155.73, "sanctioned", "2024-11")],
      timeline=[line("2022-08-26", "approved", "Construction contract signed (₹3,668.83 crore, 36 months)", "నిర్మాణ ఒప్పందం కుదిరింది (₹3,668.83 కోట్లు, 36 నెలలు)"), line("2023-02-28", "approved", "Environmental clearance", "పర్యావరణ అనుమతి"),
                line("2023-04-21", "started", "Work began", "పనులు మొదలయ్యాయి")],
      today=L("Four berths being built. By part: breakwaters 56.69%, berths 40.38%, dredging 19.60%, buildings on shore 19.60% (November 2024).",
              "నాలుగు బెర్తుల నిర్మాణం జరుగుతోంది. భాగాల వారీగా: బ్రేక్‌వాటర్లు 56.69%, బెర్తులు 40.38%, డ్రెడ్జింగ్ 19.60%, తీరంలోని భవనాలు 19.60% (నవంబర్ 2024)."),
      future={**L("Phase 1: 35 million tonnes a year. " + PORT_FUTURE, "మొదటి దశ: ఏడాదికి 3.5 కోట్ల టన్నులు. ఈ పోర్టుకు 2047 నాటికి రెండో దశను కూడా మారిటైమ్ బోర్డు ప్రతిపాదిస్తోంది."), "source": SES}),
    P("mulapeta-port", "Mulapeta port (formerly Bhavanapadu)", "మూలపేట పోర్టు (పాత పేరు భావనపాడు)", "port", "Srikakulam", None, "district", "construction", "2024-11",
      promoter="State maritime board", money=[money(4361.91, "sanctioned", "2024-11")],
      timeline=[line("2022-08-02", "approved", "Construction contract signed (₹2,949.70 crore, 30 months)", "నిర్మాణ ఒప్పందం కుదిరింది (₹2,949.70 కోట్లు, 30 నెలలు)"), line("2023-05-31", "approved", "Environmental clearance", "పర్యావరణ అనుమతి")],
      today=L("Four berths being built. By part: breakwaters 41.38%, dredging 41.93%, berths 31.73% (November 2024). The survey prints an overall 30.09%, the same figure as for Ramayapatnam. Land purchase was still going on.",
              "నాలుగు బెర్తుల నిర్మాణం జరుగుతోంది. భాగాల వారీగా: బ్రేక్‌వాటర్లు 41.38%, డ్రెడ్జింగ్ 41.93%, బెర్తులు 31.73% (నవంబర్ 2024). సర్వేలో మొత్తం 30.09% అని ఉంది (రామాయపట్నానికీ అదే సంఖ్య). భూసేకరణ ఇంకా కొనసాగుతోంది."),
      future={**L("Phase 1: 23.5 million tonnes a year. " + PORT_FUTURE, "మొదటి దశ: ఏడాదికి 2.35 కోట్ల టన్నులు. ఈ పోర్టుకు 2047 నాటికి రెండో దశను కూడా మారిటైమ్ బోర్డు ప్రతిపాదిస్తోంది."), "source": SES}),
    P("kakinada-gateway-port", "Kakinada Gateway port", "కాకినాడ గేట్‌వే పోర్టు", "port", "Kakinada", None, "district", "construction", "2024-11",
      promoter="Kakinada Gateway Port Limited", progress=[prog("2024-11", 22.57)], money=[money(2123, "estimate", "2024-11")],
      timeline=[line("2018", "approved", "Concession agreement signed"), line("2022", "started", "Work began", "పనులు మొదలయ్యాయి")],
      today=L("Three berths being built, one for coal and two for general cargo: 22.57% in November 2024.", "మూడు బెర్తుల నిర్మాణం జరుగుతోంది, ఒకటి బొగ్గుకు, రెండు సాధారణ సరుకుకు: 2024 నవంబర్ నాటికి 22.57%."),
      future={**L("16 million tonnes a year when complete. " + PORT_FUTURE, "పూర్తయితే ఏడాదికి 1.6 కోట్ల టన్నులు. ఈ పోర్టుకు 2047 నాటికి రెండో దశను కూడా మారిటైమ్ బోర్డు ప్రతిపాదిస్తోంది."), "source": SES}),
    P("krishnapatnam-port-phase-2", "Krishnapatnam port, phase 2", "కృష్ణపట్నం పోర్టు, రెండో దశ", "port", "Sri Potti Sri Ramulu Nellore", [80.1428, 14.2428], "exact", "partly_operating", "2024-11",
      money=[money(6000, "estimate", "2024-11")], timeline=[line("2004-09-17", "approved", "Concession agreement signed"), line("2009-03-20", "completed", "Commercial operations begin", "వాణిజ్య కార్యకలాపాలు మొదలయ్యాయి")],
      today=L("11 berths working, 37.8 million tonnes handled from April to November 2024. More berths are being built.", "11 బెర్తులు పనిచేస్తున్నాయి; 2024 ఏప్రిల్ నుంచి నవంబర్ వరకు 3.78 కోట్ల టన్నుల సరుకు రవాణా అయింది. మరిన్ని బెర్తులు నిర్మాణంలో ఉన్నాయి.")),
    P("juvvaladinne-fishing-harbour", "Juvvaladinne fishing harbour", "జువ్వలదిన్నె ఫిషింగ్ హార్బర్", "port", "Sri Potti Sri Ramulu Nellore", "Juvvaladinne@Sri Potti", "approximate", "construction", "2024-11", progress=[prog("2024-11", 86.35)],
      timeline=[line("2021-03-18", "started", "Contract for four harbours signed (₹1,204.56 crore, 24 months)")], target=dict(date="2023-03", first_target="2023-03", source=SES)),
    P("nizampatnam-fishing-harbour", "Nizampatnam fishing harbour", "నిజాంపట్నం ఫిషింగ్ హార్బర్", "port", "Bapatla", "Nizampatnam@Bapatla", "approximate", "construction", "2024-11", progress=[prog("2024-11", 62.84)],
      timeline=[line("2021-03-18", "started", "Contract for four harbours signed (₹1,204.56 crore, 24 months)")], target=dict(date="2023-03", first_target="2023-03", source=SES)),
    P("machilipatnam-fishing-harbour", "Machilipatnam fishing harbour", "మచిలీపట్నం ఫిషింగ్ హార్బర్", "port", "Krishna", "Machilipatnam@Krishna", "approximate", "construction", "2024-11", progress=[prog("2024-11", 60.60)],
      timeline=[line("2021-03-18", "started", "Contract for four harbours signed (₹1,204.56 crore, 24 months)")], target=dict(date="2023-03", first_target="2023-03", source=SES)),
    P("uppada-fishing-harbour", "Uppada fishing harbour", "ఉప్పాడ ఫిషింగ్ హార్బర్", "port", "Kakinada", "Uppada@Kakinada", "approximate", "construction", "2024-11", progress=[prog("2024-11", 64.99)],
      timeline=[line("2021-03-18", "started", "Contract for four harbours signed (₹1,204.56 crore, 24 months)")], target=dict(date="2023-03", first_target="2023-03", source=SES)),
] + [
    P(f"{s}-fishing-harbour", f"{en} fishing harbour", f"{te} ఫిషింగ్ హార్బర్", "port", d, at, "approximate", st, "2024-11",
      timeline=[line("2022-10-20", "approved", "Contract for five harbours signed (₹1,495.35 crore, 18 months)")], target=dict(date="2024-04", first_target="2024-04", source=SES), today=L(t, FISH[t]))
    for s, en, te, d, at, st, t in (
        ("biyyaputhippa", "Biyyaputhippa", "బియ్యపుతిప్ప", "West Godavari", "Biyaputippa@West", "preparation", "Sanctioned and contracted; the survey of 2024-25 names begun preparatory works only at Budagatlapalem and Pudimadaka."),
        ("kothapatnam", "Kothapatnam", "కొత్తపట్నం", "Prakasam", "Kothapatnam@Prakasam", "preparation", "Sanctioned and contracted; the survey of 2024-25 names begun preparatory works only at Budagatlapalem and Pudimadaka."),
        ("pudimadaka", "Pudimadaka", "పూడిమడక", "Anakapalli", "Pudimadaka@Anakapalli", "construction", "Preparatory works for breakwater and roads have begun (November 2024)."),
        ("budagatlapalem", "Budagatlapalem", "బుడగట్లపాలెం", "Srikakulam", "Bodagutlapalem@Srikakulam", "construction", "Preparatory works for breakwater and roads have begun (November 2024)."),
        ("vodarevu", "Vodarevu", "వాడరేవు", "Bapatla", "Vadarevu@Bapatla", "preparation", "Sanctioned and contracted; the survey of 2024-25 names begun preparatory works only at Budagatlapalem and Pudimadaka."))
] + [
    P("dagadarthi-airport", "Dagadarthi airport", "దగదర్తి విమానాశ్రయం", "airport", "Sri Potti Sri Ramulu Nellore", "Dagadarti@Sri Potti", "approximate", "preparation", "2024-12",
      money=[money(1499.17, "estimate", "2024-12"), money(116.88, "spent", "2024-12")],
      today=L("635 of 1,380 acres bought; 481 acres of forest land still to be obtained; the call for a developer is being prepared (December 2024).", "1,380 ఎకరాల్లో 635 ఎకరాలు కొన్నారు; 481 ఎకరాల అటవీ భూమి ఇంకా రావాలి; అభివృద్ధి సంస్థను (డెవలపర్) ఎంచుకునే ప్రకటన సిద్ధమవుతోంది (డిసెంబర్ 2024).")),
    P("kurnool-airport-city", "Kurnool airport: airport city", "కర్నూలు విమానాశ్రయం: ఎయిర్‌పోర్ట్ సిటీ", "airport", "Kurnool", [78.1652, 15.7157], "exact", "partly_operating", "2024-12",
      money=[money(180, "spent", "2024-12")], timeline=[line("2021-03-25", "completed", "Airport in operation", "విమానాశ్రయం వాడుకలోకి వచ్చింది")],
      today=L("The airport works. Development of 541.22 acres of land beside it is under way (December 2024).", "విమానాశ్రయం పనిచేస్తోంది; పక్కన 541.22 ఎకరాల అభివృద్ధి జరుగుతోంది (2024 డిసెంబర్).")),
    P("prakasam-barrage-seaplane", "Water aerodrome at Prakasam Barrage", "ప్రకాశం బ్యారేజీ సీప్లేన్ కేంద్రం", "airport", "NTR", [80.6053, 16.5063], "exact", "preparation", "2024-12",
      money=[money(20, "estimate", "2024-12")], timeline=[line("2024-11-09", "milestone", "Demonstration flight", "సీప్లేన్ డెమో ప్రయాణం")], today=L("Bids received for flights to Hyderabad; open questions about obstacles and cost (December 2024).", "హైదరాబాద్‌కు సీప్లేన్ సర్వీసులకు బిడ్లు వచ్చాయి; అడ్డంకులు, వ్యయంపై ప్రశ్నలు మిగిలి ఉన్నాయి (డిసెంబర్ 2024).")),
] + [
    P(s, f"{en} airport (proposed)", f"{te} విమానాశ్రయం (ప్రతిపాదన)", "airport", d, None, "district", "announced", "2024-12", today=L("One of the airports the state company proposes to develop (December 2024).", "రాష్ట్ర సంస్థ అభివృద్ధి చేయాలని ప్రతిపాదించిన విమానాశ్రయాల్లో ఇది ఒకటి (డిసెంబర్ 2024)."))
    for s, en, te, d in (("srikakulam-airport", "Srikakulam", "శ్రీకాకుళం", "Srikakulam"), ("tuni-annavaram-airport", "Tuni–Annavaram", "తుని–అన్నవరం", "Kakinada"), ("nagarjunasagar-airport", "Nagarjunasagar", "నాగార్జునసాగర్", "Palnadu"),
                         ("tadepalligudem-airport", "Tadepalligudem", "తాడేపల్లిగూడెం", "West Godavari"), ("kuppam-airport", "Kuppam", "కుప్పం", "Chittoor"), ("ongole-airport", "Ongole", "ఒంగోలు", "Prakasam"))
] + [
    P("bulk-drug-park", "Bulk drug park", "బల్క్ డ్రగ్ పార్కు", "industry", "Anakapalli", None, "district", "construction", "2024-12",
      today=L("A park of 2,002 acres in the Visakhapatnam node of the industrial corridor, helped by the central Department of Pharmaceuticals. The survey gives no progress for the park (December 2024).", "విశాఖపట్నం పారిశ్రామిక నోడ్‌లో 2,002 ఎకరాల పార్క్; కేంద్ర ఫార్మాస్యూటికల్స్ శాఖ ఆర్థిక సాయం ఉంది. పార్క్ పురోగతిని సర్వే చెప్పలేదు (డిసెంబర్ 2024).")),
    P("mallavalli-food-park", "Mallavalli mega food park", "మల్లవల్లి మెగా ఫుడ్ పార్కు", "industry", "Krishna", None, "district", "construction", "2024-12", money=[money(112.97, "estimate", "2024-12")],
      today=L("Works at the central processing centre are complete; trial run pending (December 2024).", "సెంట్రల్ ప్రాసెసింగ్ కేంద్రం పనులు పూర్తయ్యాయి; ట్రయల్ రన్ ఇంకా జరగాలి (డిసెంబర్ 2024).")),
    P("polavaram-hydro", "Polavaram hydropower plant, 960 MW", "పోలవరం జలవిద్యుత్ కేంద్రం, 960 మెగావాట్లు", "energy", "Polavaram", [81.6736, 17.2832], "exact", "construction", "2024-12",
      today=L("Twelve units of 80 MW under construction; to be started in stages (December 2024).", "80 మెగావాట్ల 12 యూనిట్లు నిర్మాణంలో ఉన్నాయి; వాటిని దశలవారీగా ప్రారంభిస్తారు (డిసెంబర్ 2024).")),
    P("upper-sileru-psp", "Upper Sileru pumped storage, 1,350 MW", "ఎగువ సీలేరు పంప్డ్ స్టోరేజ్, 1,350 మెగావాట్లు", "energy", "Alluri Sitharama Raju", None, "district", "announced", "2024-12",
      target=dict(date="2029-03", first_target=None, source=SES), today=L("Planned: eight units in 2027-28 and one in 2028-29 (December 2024).", "ప్రణాళిక: 2027-28లో ఎనిమిది యూనిట్లు, 2028-29లో ఒకటి (డిసెంబర్ 2024).")),
] + [
    P(f"{s}-psp", f"{en} pumped storage, {mw:,} MW", f"{te} పంప్డ్ స్టోరేజ్, {mw:,} మెగావాట్లు", "energy", None, None, "district", "approved", "2024-12", today=L("One of six pumped storage projects approved by the state. The state's generation company and NHPC agreed in September 2024 on a joint venture for five new pumped storage projects; the survey does not say which.", "రాష్ట్రం ఆమోదించిన ఆరు పంప్డ్ స్టోరేజ్ ప్రాజెక్టుల్లో ఇది ఒకటి. ఐదు కొత్త పంప్డ్ స్టోరేజ్ ప్రాజెక్టుల కోసం రాష్ట్ర విద్యుత్ ఉత్పత్తి సంస్థ, ఎన్‌హెచ్‌పీసీ 2024 సెప్టెంబర్‌లో జాయింట్ వెంచర్ ఒప్పందం చేసుకున్నాయి; అవి ఏవో సర్వే చెప్పలేదు."))
    for s, en, te, mw in (("kamalapadu", "Kamalapadu", "కమలపాడు", 950), ("yaganti", "Yaganti", "యాగంటి", 1000), ("gadikota", "Gadikota", "గడికోట", 1200), ("aravetipalli", "Aravetipalli", "ఆరవేటిపల్లె", 1320),
                          ("deenepalli", "Deenepalli", "దీనేపల్లి", 750), ("rajupalem", "Rajupalem", "రాజుపాలెం", 800))
] + [
    P("amaravati-government-complex", "Amaravati government complex", "అమరావతి ప్రభుత్వ సముదాయం", "city", "Guntur", "=government", "exact", "preparation", "2026-12-23", promoter="Capital Region Development Authority (APCRDA)",
      today=L("The plan has 152 plots on 6.77 km² with a fixed floor-space index.",
              "ప్రణాళికలో 6.77 చ.కి.మీ.లో 152 ప్లాట్లు ఉన్నాయి; ఎఫ్‌ఎస్‌ఐ (FSI) ఎంతో ముందే నిర్ణయించారు."),
      future={**L("Plots for mixed use, culture, education, health, housing and special purposes with a floor-space index between 3 and 15. In the future view the plots show the possible volume by the rules, not a design.",
                  "మిశ్రమ వినియోగం, సంస్కృతి, విద్య, ఆరోగ్యం, గృహాలు, ప్రత్యేక అవసరాల కోసం ప్లాట్లు; ఎఫ్‌ఎస్‌ఐ (FSI) 3 నుంచి 15 వరకు. భవిష్యత్ దృశ్యంలో ఇవి నిబంధనల ప్రకారం సాధ్యమయ్యే పరిమాణాలు, డిజైన్ కాదు."), "source": GIS}),
    P("amaravati-seed-area", "Amaravati start-up (seed) area", "అమరావతి సీడ్ రాజధాని ప్రాంతం", "city", "Guntur", "=seed", "exact", "preparation", "2026-12-23", promoter="Capital Region Development Authority (APCRDA)",
      today=L("6.84 km² by the river, 51 plots in the plan.", "నది పక్కన 6.84 చ.కి.మీ.; ప్రణాళికలో 51 ప్లాట్లు."), future={**L("Business district, town centre, education and housing plots."), "source": GIS}),
    P("amaravati-capital-city", "Amaravati capital city", "అమరావతి రాజధాని నగరం", "city", "Guntur", "=capital", "exact", "preparation", "2026-12-23", promoter="Capital Region Development Authority (APCRDA)",
      today=L("Planned on 217 km² with a grid of 36 trunk road sections, 50 and 60 m wide.", "217 చ.కి.మీ.లో ప్రణాళిక; 50, 60 మీటర్ల వెడల్పుతో 36 ప్రధాన రహదారి భాగాల గ్రిడ్."),
      future={**L("Nine theme cities with 14.89 lakh planned jobs: finance 4.30 lakh, electronics 2.74, media 1.54, tourism 1.54, knowledge 1.20, health 1.05, sports 1.05, justice 0.90, government 0.59.",
                  "తొమ్మిది థీమ్ నగరాలు, 14.89 లక్షల ఉద్యోగాల ప్రణాళిక: ఆర్థిక రంగం 4.30 లక్షలు, ఎలక్ట్రానిక్స్ 2.74, మీడియా 1.54, పర్యాటకం 1.54, విజ్ఞానం 1.20, ఆరోగ్యం 1.05, క్రీడలు 1.05, న్యాయం 0.90, ప్రభుత్వం 0.59."), "source": GIS}),
    P("amaravati-outer-ring-road", "Amaravati outer ring road", "అమరావతి ఔటర్ రింగ్ రోడ్డు", "road", None, "=ring", "exact", "announced", "2026-12-23",
      today=L("A draft line of 188 km in the plan of the capital authority.", "రాజధాని ప్రాధికార సంస్థ ప్రణాళికలో 188 కి.మీ. ముసాయిదా మార్గం.")),
]

# Irrigation, annexures 7.2 to 7.6 of the survey (percent of work done, target year or remark). Joined with MoSPI: Polavaram, Thotapalli.
IRRIGATION = [
    ("vamsadhara-stage-2", "Vamsadhara phase II of stage II", "వంశధార రెండో స్టేజ్, రెండో దశ", "dam", "Srikakulam", 92, "2025", 17200),
    ("pushkara-lift", "Pushkara lift irrigation", "పుష్కర ఎత్తిపోతల", "canal", None, 98.72, None, 44152),
    ("tadipudi-lift", "Tadipudi lift irrigation", "తాడిపూడి ఎత్తిపోతల", "canal", None, 78, "2025", 47487),
    ("venkatanagaram-lift", "Venkatanagaram pumping scheme", "వెంకటనగరం ఎత్తిపోతల", "canal", None, 83.19, "closed", 34000),
    ("uttarandhra-sujala-sravanthi", "Uttarandhra Sujala Sravanthi", "ఉత్తరాంధ్ర సుజల స్రవంతి", "canal", None, 0.27, "2024", 800000),
    ("chintalapudi-lift", "Chintalapudi lift irrigation", "చింతలపూడి ఎత్తిపోతల", "canal", None, 66.43, "2026", 200000),
    ("gundlakamma-reservoir", "Gundlakamma reservoir", "గుండ్లకమ్మ జలాశయం", "dam", "Prakasam", 98, "rest", 8825),
    ("veligonda", "Veligonda project", "వెలిగొండ ప్రాజెక్టు", "dam", None, 75, "2026", 424100),
    ("somasila-project", "Somasila project", "సోమశిల ప్రాజెక్టు", "dam", None, 94.96, "2025", 38406),
    ("somasila-high-canal-1", "Somasila high level canal, phase I", "సోమశిల హైలెవల్ కాలువ, మొదటి దశ", "canal", None, 65, "2025", 43200),
    ("somasila-high-canal-2", "Somasila high level canal, phase II", "సోమశిల హైలెవల్ కాలువ, రెండో దశ", "canal", None, 35, "2025", 46453),
    ("somasila-swarnamukhi-link", "Somasila–Swarnamukhi link canal", "సోమశిల–స్వర్ణముఖి లింకు కాలువ", "canal", None, 94, None, 12000),
    ("handri-neeva-1", "Handri-Neeva (HNSS), phase I", "హంద్రీ-నీవా, మొదటి దశ", "canal", None, 94, "closed", 575996),
    ("handri-neeva-2", "Handri-Neeva (HNSS), phase II", "హంద్రీ-నీవా, రెండో దశ", "canal", None, 82, "closed", None),
    ("telugu-ganga", "Telugu Ganga project", "తెలుగు గంగ ప్రాజెక్టు", "canal", None, 89.76, None, 194107),
    ("galeru-nagari-1", "Galeru-Nagari (GNSS), phase I", "గాలేరు-నగరి, మొదటి దశ", "canal", None, 95, "2025", 256050),
    ("galeru-nagari-2", "Galeru-Nagari (GNSS), phase II", "గాలేరు-నగరి, రెండో దశ", "canal", None, 63.56, "2026", None),
    ("guru-raghavendra-lift", "GKLIS lift irrigation with micro irrigation", None, "canal", None, 96, None, 24700),
    ("cbr-right-canal", "CBR right canal", None, "canal", None, 94.76, "rest", 33400),
    ("pbc-modernisation", "Modernisation of the PBC canal system", None, "canal", None, 76, "rest", None),
    ("srbc-gorakallu", "SRBC with Gorakallu balancing reservoir", "ఎస్‌ఆర్‌బీసీ, గోరుకల్లు బ్యాలెన్సింగ్ జలాశయం", "canal", None, 91.5, "closed", 36064),
    ("pabr-stage-2", "PABR stage II", None, "canal", None, 96, "land", 42600),
    ("mahendratanaya-reservoir", "Off-shore reservoir on the Mahendratanaya", "మహేంద్రతనయ ఆఫ్‌షోర్ జలాశయం", "dam", None, 38, "2025", 24600),
    ("tarakarama-sagar", "Taraka Rama Theertha Sagar", "తారకరామ తీర్థ సాగర్", "dam", None, 58, "2025", 16538),
    ("madduvalasa-stage-2", "Madduvalasa reservoir, stage II", "మడ్డువలస జలాశయం, రెండో దశ", "dam", None, 80, "2025", 7300),
    ("janjhavathi-reservoir", "Janjhavathi reservoir", "జంఝావతి జలాశయం", "dam", None, 80.38, "2025", 4013),
    ("paleru-reservoir", "Paleru reservoir", "పాలేరు జలాశయం", "dam", None, 33, "closed", 9500),
    ("korisapadu-lift", "Korisapadu lift irrigation", "కొరిశపాడు ఎత్తిపోతల", "canal", None, 66, "2025", 18471),
    ("siddapuram-lift", "Siddapuram lift irrigation", "సిద్దాపురం ఎత్తిపోతల", "canal", None, 73.32, "closed", 9300),
    ("thotapalli-old-canal", "Modernisation of the old Thotapalli canals", "తోటపల్లి పాత కాలువల ఆధునికీకరణ", "canal", None, 23.38, "2025", None),
    ("yeleru-delta", "Modernisation of the Yeleru delta, phase I", "ఏలేరు డెల్టా ఆధునికీకరణ, మొదటి దశ", "canal", None, 69, "2026", None),
    ("godavari-delta", "Modernisation of the Godavari delta", "గోదావరి డెల్టా ఆధునికీకరణ", "canal", None, 55, "closed", None),
    ("krishna-delta", "Modernisation of the Krishna delta", "కృష్ణా డెల్టా ఆధునికీకరణ", "canal", None, 83.7, "closed", None),
    ("nellore-barrage", "Nellore barrage", "నెల్లూరు బ్యారేజీ", "dam", "Sri Potti Sri Ramulu Nellore", 97, "done", None),
    ("sangam-barrage", "Sangam barrage", "సంగం బ్యారేజీ", "dam", "Sri Potti Sri Ramulu Nellore", 98, "done", None),
    ("kanpur-canal", "Modernisation of the Kanpur canal", None, "canal", None, 72.37, "closed", None),
    ("pennar-delta", "Modernisation of the Pennar delta canals", "పెన్నా డెల్టా కాలువల ఆధునికీకరణ", "canal", None, 88.65, "closed", None),
    ("tungabhadra-high-canal", "Modernisation of the Tungabhadra high level canal", "తుంగభద్ర ఎగువ కాలువ ఆధునికీకరణ", "canal", None, 68, "closed", None),
    ("tungabhadra-low-canal", "Modernisation of the Tungabhadra low level canal", "తుంగభద్ర దిగువ కాలువ ఆధునికీకరణ", "canal", None, 96, "closed", None),
    ("vamsadhara-nagavali-banks", "Flood banks of the Vamsadhara and Nagavali", "వంశధార, నాగావళి వరద కట్టలు", "water", None, 22.84, "2025", None),
    ("kurnool-flood-banks", "Flood banks in Kurnool", "కర్నూలు వరద కట్టలు", "water", "Kurnool", 0.86, "closed", None),
    ("nandyal-flood-banks", "Flood banks in Nandyal", "నంద్యాల వరద కట్టలు", "water", "Nandyal", 20, "closed", None),
    ("rayalaseema-lift", "Rayalaseema lift scheme", "రాయలసీమ ఎత్తిపోతల", "canal", None, 18.42, "2025", 1512878),
    ("srbc-lining-1", "SRBC and GNSS canal lining up to Gorukallu", None, "canal", None, 25.6, "2025", 325000),
    ("srbc-lining-2", "SRBC and GNSS canal lining, Gorukallu to Owk", None, "canal", None, 78.24, "2025", 479750),
    ("joladarasi-reservoir", "Joladarasi reservoir on the Kundu", "కుందూపై జోలదరాశి జలాశయం", "dam", "Nandyal", 0, "going", None),
    ("rajoli-reservoir", "Rajoli reservoir on the Kundu", "కుందూపై రాజోలి జలాశయం", "dam", None, 0, "going", None),
    ("vedavathi-lift", "Vedavathi (Hagari) lift irrigation", "వేదవతి (హగరి) ఎత్తిపోతల", "canal", None, 7.19, "2025", 80000),
    ("rds-right-canal", "RDS right canal", None, "canal", None, 0.7, "2025", 40000),
    ("owk-gandikota-canal", "Wider GNSS flood canal, Owk to Gandikota", None, "canal", None, 75.43, "2025", None),
    ("gandikota-tunnel", "Additional Gandikota tunnel", "గండికోట అదనపు సొరంగం", "canal", None, 40.72, "2025", None),
    ("kundu-lift", "Kundu lift irrigation", "కుందూ ఎత్తిపోతల", "canal", None, 0.2, "going", 193000),
    ("chakrayapeta-lift", "GNSS to HNSS lift (Chakrayapeta)", "గాలేరు–నగరి నుంచి హంద్రీ–నీవాకు ఎత్తిపోతల (చక్రాయపేట)", "canal", None, 21.26, "2025", 150000),
    ("gnss-canal-56", "Improved GNSS canal, km 0 to 56", None, "canal", None, 69.5, "2024", 260000),
    ("alavalapadu-lift", "Alavalapadu lift irrigation", "అలవలపాడు ఎత్తిపోతల", "canal", None, 20.07, "2024", 13200),
    ("galivedu-lift", "Galivedu lift irrigation", "గాలివీడు ఎత్తిపోతల", "canal", None, 0.22, "going", 5000),
    ("palnadu-lift", "Palnadu lift irrigation, packages 1 and 2", "పల్నాడు ఎత్తిపోతల, ప్యాకేజీలు 1, 2", "canal", "Palnadu", 20.44, "2024", 961231),
    ("varikapudisela-lift-1", "Varikapudisela lift irrigation, phase 1", "వరికపూడిశెల ఎత్తిపోతల, మొదటి దశ", "canal", None, 0.4, "2026", 24900),
    ("varikapudisela-lift-2", "Varikapudisela lift irrigation, phase 2", "వరికపూడిశెల ఎత్తిపోతల, రెండో దశ", "canal", None, 0, "going", 48236),
    ("vedadri-lift", "Vedadri lift irrigation", "వేదాద్రి ఎత్తిపోతల", "canal", None, 8.71, "2025", 38627),
    ("guntur-channel", "Guntur channel extension", "గుంటూరు ఛానల్ పొడిగింపు", "canal", None, 0, "2025", 38400),
    ("yeleru-tandava-link", "Yeleru–Tandava link and lift", "ఏలేరు–తాండవ అనుసంధానం, ఎత్తిపోతల", "canal", None, 0, "2024", 51465),
    ("damuluru-barrage", "Road bridge and barrage across the Krishna at Damuluru", "దాములూరు వద్ద కృష్ణాపై రోడ్డు వంతెన, బ్యారేజీ", "dam", "NTR", 0, "closed", None),
    ("krishna-barrage-12", "New Krishna barrage 12 km below Prakasam Barrage", None, "dam", None, 0, "estimate", None),
    ("krishna-barrage-62", "New Krishna barrage 62 km below Prakasam Barrage", None, "dam", None, 0, "estimate", None),
]

# Rows of the state's list that carry only the name of a company, although our own text says what is built: id -> name of the work. The company's name in the paper stays findable (`official_name`, `also`).
NAMES = {
    "renew-photovoltaics": ("ReNew solar ingot and wafer factory, Anakapalli", "ReNew సోలార్ ఇంగాట్, వేఫర్ ఫ్యాక్టరీ, అనకాపల్లి"),
    "skicorp": ("SKICORP shoe industry park, Annamayya district", "SKICORP పాదరక్షల పారిశ్రామిక పార్కు, అన్నమయ్య జిల్లా"),
    "jakson-integrated-solar": ("Jakson solar cell factory, Orvakal", "Jakson సోలార్ సెల్ ఫ్యాక్టరీ, ఓర్వకల్లు"),
    "renaissance-solar-and-electronic-material": ("Renaissance solar and electronic material factory, Kurnool district", "Renaissance సౌర, ఎలక్ట్రానిక్ పదార్థాల ఫ్యాక్టరీ, కర్నూలు జిల్లా"),
    "jai-raj-ispat": ("Jai Raj Ispat steel plant, second phase, Orvakal", "Jai Raj Ispat ఉక్కు కర్మాగారం రెండో దశ, ఓర్వకల్లు"),
    "shyam-sel-power-sspl": ("Shyam Metalics steel projects, Nellore district", "Shyam Metalics ఉక్కు ప్రాజెక్టులు, నెల్లూరు జిల్లా"),
    "nan-silox-greenmet": ("NAN Silox GreenMet battery recycling plant, Naidupeta", "NAN Silox GreenMet బ్యాటరీ రీసైక్లింగ్ ప్లాంటు, నాయుడుపేట"),
    "nan-magnetech": ("NAN MagneTech magnet factory, Naidupeta", "NAN MagneTech అయస్కాంతాల ఫ్యాక్టరీ, నాయుడుపేట"),
    "berry-alloys": ("Berry Alloys manganese and steel material works, Bobbili", "Berry Alloys మాంగనీస్, ఉక్కు ముడిపదార్థాల కర్మాగారం, బొబ్బిలి"),
    "ravali-spinners": ("Ravali Spinners mill enlargement, West Godavari", "Ravali Spinners మిల్లు విస్తరణ, పశ్చిమ గోదావరి"),
    "carbon-cosmo-advanced": ("Carbon Cosmo battery material factory, Naidupeta", "Carbon Cosmo బ్యాటరీ పదార్థాల ఫ్యాక్టరీ, నాయుడుపేట"),
    "dixon-technologies-india": ("Dixon: a further factory, Tirupati", "Dixon: మరో ఫ్యాక్టరీ, తిరుపతి"),
    "renew-vyoman-power": ("ReNew Vyoman power project with batteries", "ReNew Vyoman బ్యాటరీలతో కూడిన విద్యుత్ ప్రాజెక్టు"),
    "aig-hospitals": ("AIG Hospitals campus, Visakhapatnam", "ఏఐజీ హాస్పిటల్స్ క్యాంపస్, విశాఖపట్నం"),
    "om-shree-bhavana-sai": ("Hyatt hotel, Amaravati (Om Shree Bhavana Sai)", "హయత్ హోటల్, అమరావతి (Om Shree Bhavana Sai)"),
    "gv-estates": ("GV Estates hotel, Amaravati", "GV Estates హోటల్, అమరావతి"),
    "malaxmi-infra-ventures-india": ("Malaxmi Infra Ventures hotel, Amaravati", "Malaxmi Infra Ventures హోటల్, అమరావతి"),
    "rainbow-children-hospital": ("Rainbow Children's hospital, Amaravati", "రెయిన్‌బో పిల్లల ఆసుపత్రి, అమరావతి"),
    "manjeera-hotels": ("Manjeera hotel, Amaravati", "మంజీరా హోటల్, అమరావతి"),
    "amaravati-educational-cultural-academy-dav-schoo": ("DAV School, Amaravati", "డీఏవీ పాఠశాల, అమరావతి"),
    "punjab-national-bank": ("Punjab National Bank: office and housing, Amaravati", "పంజాబ్ నేషనల్ బ్యాంక్: కార్యాలయం, గృహాలు, అమరావతి"),
    "southern-globe-hotels-resorts": ("Courtyard by Marriott, Amaravati", "కోర్ట్‌యార్డ్ బై మారియట్ హోటల్, అమరావతి"),
    "dasapalla-amaravati-hotels": ("Daspalla hotel, Amaravati", "దసపల్లా హోటల్, అమరావతి"),
    "green-park-hotels-and-resorts": ("Green Park hotel, Amaravati", "గ్రీన్ పార్క్ హోటల్, అమరావతి"),
    "reliance-industries-2": ("Reliance: 500 biogas plants", "రిలయన్స్: 500 బయోగ్యాస్ ప్లాంట్లు"),
    "reliance-industries-3": ("Reliance Industries: renewable energy", "రిలయన్స్ ఇండస్ట్రీస్: పునరుత్పాదక ఇంధనం"),  # the paper gives only the department
    "am-green-metals-and-materials": ("AM Green aluminium complex, Kakinada", "AM Green అల్యూమినియం సముదాయం, కాకినాడ"),
    "waaree-energy-storage-systems-wesspl": ("Waaree battery cell factory, Rambilli", "Waaree బ్యాటరీ సెల్ ఫ్యాక్టరీ, రాంబిల్లి"),
    "balaji-action-buildwell-action-tesa": ("Action TESA fibre board factory, Rambilli", "Action TESA ఫైబర్ బోర్డు ఫ్యాక్టరీ, రాంబిల్లి"),
    "silverspark-apparel-raymond-group": ("Raymond clothing park, Raptadu", "Raymond దుస్తుల పార్కు, రాప్తాడు"),
    "averon-panels": ("Averon Panels fibre board factory, Kuppam", "Averon Panels ఫైబర్ బోర్డు ఫ్యాక్టరీ, కుప్పం"),
    "hwaseung-enterprise": ("Hwaseung shoe factory, Kuppam", "Hwaseung బూట్ల ఫ్యాక్టరీ, కుప్పం"),
    "chettinad-cement-corporation-expansion": ("Chettinad Cement expansion, Palnadu", "Chettinad సిమెంటు ప్లాంటు విస్తరణ, పల్నాడు"),
    "raymond-jk-maini-precision-technology-ltd": ("Raymond car parts factory, Gudipalli", "Raymond కార్ల విడిభాగాల ఫ్యాక్టరీ, గుడిపల్లి"),
    "royal-enfield": ("Royal Enfield motorcycle factory, Satyavedu", "Royal Enfield మోటార్‌సైకిల్ ఫ్యాక్టరీ, సత్యవేడు"),
    "lulu-group": ("Lulu mall, Visakhapatnam", "Lulu మాల్, విశాఖపట్నం"),
    "steel-exchange-india": ("Steel Exchange India special steel plant, Malliveedu", "Steel Exchange India ప్రత్యేక ఉక్కు ప్లాంటు, మల్లివీడు"),
    "dalmia-cement-bharat-expansion-2": ("Dalmia Bharat second cement unit, Kadapa", "Dalmia Bharat రెండో సిమెంటు యూనిట్, కడప"),
    "shree-cement": ("Shree Cement plant, S. Uppalapadu", "Shree Cement ప్లాంటు, ఎస్.ఉప్పలపాడు"),
    "ctrls-datacenters": ("CtrlS data centre, Rambilli", "CtrlS డేటా సెంటర్, రాంబిల్లి"),
    "epack-data-center-solutions": ("Epack factory for data centre modules, Rambilli", "Epack డేటా సెంటర్ మాడ్యూళ్ల ఫ్యాక్టరీ, రాంబిల్లి"),
    "npspl-advanced-materials": ("Atha Group battery material factory, Kuppam", "Atha గ్రూప్ బ్యాటరీ పదార్థాల ఫ్యాక్టరీ, కుప్పం"),
    "syrma-sgs-technology": ("Syrma SGS circuit board factory, Naidupeta", "Syrma SGS సర్క్యూట్ బోర్డుల ఫ్యాక్టరీ, నాయుడుపేట"),
    "carrier-air-conditioning-and-refrigeration": ("Carrier factory, Sri City", "Carrier ఫ్యాక్టరీ, శ్రీసిటీ"),
    "am-ai-factory": ("AM green AI data centre, Amanam", "AM గ్రీన్ ఏఐ డేటా సెంటర్, అమనం"),
    "advanced-system-in-package-technologies": ("ASIP chip packaging plant, Tarluvada", "ASIP చిప్ ప్యాకేజింగ్ ప్లాంటు, తర్లువాడ"),
    "cognizant-technology-solutions-india": ("Cognizant campus, Kapuluppada", "కాగ్నిజెంట్ క్యాంపస్, కాపులుప్పాడ"),
    "infosys": ("Infosys campus, Yendada", "ఇన్ఫోసిస్ క్యాంపస్, ఎండాడ"),
    "infinx-technology-solutions": ("Infinx campus, Kapuluppada", "Infinx క్యాంపస్, కాపులుప్పాడ"),
    "eclat-health-solutions": ("Eclat Health Solutions campus, Rushikonda", "Eclat Health Solutions క్యాంపస్, రుషికొండ"),
    "ail-dixon-technologies": ("AIL Dixon security camera factory, Kopparthi", "AIL Dixon సెక్యూరిటీ కెమెరాల ఫ్యాక్టరీ, కొప్పర్తి"),
    "reliance-consumer-products-2": ("Reliance drinks factory, Orvakal", "రిలయన్స్ పానీయాల ఫ్యాక్టరీ, ఓర్వకల్లు"),
    "maf-clothing": ("MAF Clothing garment factory, Kuppam", "MAF Clothing దుస్తుల ఫ్యాక్టరీ, కుప్పం"),
    "am-green-ammonia-india": ("AM Green ammonia complex, Kakinada", "AM Green అమ్మోనియా సముదాయం, కాకినాడ"),
    "adani-hydro-energy-eleven": ("Gandikota-2 pumped storage project", "గండికోట-2 పంప్డ్ స్టోరేజ్ ప్రాజెక్టు"),
    "tillman": ("Tillman data centre, Visakhapatnam", "Tillman డేటా సెంటర్, విశాఖపట్నం"),
}

# Texts of opened pages that need more words to be understood: id -> {English: (English, Telugu)}; `today` and `future` get the pair added at the end.
CLEARER = {
    "chintalapudi-lift": {
        "Work already done: Nearly 70 percent, according to a farmers' canal committee.": ("A farmers' canal committee says nearly 70 percent of the scheme's works are done (July 2026).", "పథకం పనుల్లో దాదాపు 70 శాతం పూర్తయ్యాయని రైతుల కాలువ కమిటీ చెబుతోంది (2026 జూలై)."),
        "Work already done: About 60 percent.": ("A report says about 60 percent of the scheme's works were done before the stop (November 2026).", "పనులు ఆగే ముందు పథకంలో సుమారు 60 శాతం పూర్తయిందని ఒక నివేదిక చెబుతోంది (2026 నవంబర్)."),
    },
}


def rename(items):
    for e in items:
        new = NAMES.get(e["id"][2:])
        if new and e["name"]["en"] != new[0]:
            old = e["name"]["en"]
            e["name"] = L(*new)
            e["also"] = [x for x in dict.fromkeys([*(e.get("also") or []), old]) if x != new[0]]


def clearer(items):
    for e in items:
        if e.get("pin"):  # a file of ours means nothing to a visitor
            e["pin"]["en"] = e["pin"]["en"].replace(" in out/units/towns.json", "")
        for t in e.get("timeline") or []:
            new = CLEARER.get(e["id"][2:], {}).get(t["text"]["en"])
            if new:
                t["text"] = L(*new)
