"""Newer figures of the whole state for the card of Andhra Pradesh: out/stats/state_facts.json

python pipelines/stats/state_facts.py
Every number is taken from pipelines/projects/data/opened_2026-12-23.json and opened_2026-12-31.json (pages opened and read by two readers) by slug and place in the list, never typed here.
Figures the second reader could not confirm are not used (DOUBT in pipelines/projects/problems.py). `kind`: official = the paper itself was opened; reported = from press pages; planned = a budget, a proposal or a forecast.
`group`: money, work, energy, transport, homes, health, learning; the lines stand in this order.
"""
import csv, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
E = {e["slug"]: e for e in json.loads((ROOT / "pipelines/projects/data/opened_2026-12-23.json").read_text("utf-8"))["entries"]}
sys.path.insert(0, str(ROOT / "pipelines/projects"))
import problems as later  # noqa: E402  reads opened_2026-12-31.json and knows the ids of its pages
SRC = {  # address -> id, title, publisher
    "prsindia.org/budgets/states/andhra-pradesh": ("prs-ap-budget-2026-27", "Andhra Pradesh Budget Analysis 2026-27", "PRS Legislative Research"),
    "telanganatoday.com/andhra-pradesh-presents": ("telanganatoday-ap-budget-2026", "Report on the state budget 2026-27", "Telangana Today"),
    "deccanchronicle.com/southern-states/andhra-pradesh/ap-stands-fourth": ("dc-ap-income-debt-2026", "Report on income and debt in the handbook of the Reserve Bank", "Deccan Chronicle"),
    "deccanchronicle.com/southern-states/andhra-pradesh/ap-records-98": ("dc-ap-gsdp-new-series-2026", "Report on the state income in the new series", "Deccan Chronicle"),
    "deccanchronicle.com/amp/southern-states/andhra-pradesh/ap-cm-clears": ("dc-sipb-24-2026", "Report on the 24th meeting of the investment board", "Deccan Chronicle"),
    "deccanchronicle.com/amp/southern-states/andhra-pradesh/ap-sipb-clears": ("dc-sipb-25-2026", "Report on the 25th meeting of the investment board", "Deccan Chronicle"),
    "dailypioneer.com/news/cm-naidu-sets-2029": ("pioneer-ap-homes-2026", "Report on the housing programme of the state", "The Pioneer"),
    "devdiscourse.com/article/headlines/3918440": ("devdiscourse-ap-power-2026", "Report on the record of electricity use", "Devdiscourse"),
    "thehansindia.com/news/cities/amaravati/aps-fdi": ("hans-ap-fdi-2026", "Report on foreign investment in the state", "The Hans India"),
}
used = {}


def indian(v):
    if v != int(v):
        return str(v)
    s = str(int(v)); h, t = s[:-3], s[-3:]
    return re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", h) + "," + t if h else t


def line(group, slug, places, en, te, kind="reported"):
    facts = [E[slug]["facts"][i] for i in places]; ids = []
    for f in facts:
        url = re.sub(r"^https?://(www\.)?", "", f["source_url"])
        sid, title, who = next(v for k, v in SRC.items() if url.startswith(k))
        used[sid] = (title, who, f["source_url"])
        ids += [f"src:{sid}"] if f"src:{sid}" not in ids else []
    return shape(group, facts, ids, en, te, kind)


def new(group, places, en, te, kind=None):
    """A line from the pages of 31 December 2026; `places` = [(slug, place in the list), ...]. `official` only if every page is a paper of an office."""
    facts, ids, office = [], [], True
    for slug, i in places:
        assert (slug, i) not in later.DOUBT, (slug, i)
        e = later.LATER[slug]; f = e["facts"][i]; facts.append(f)
        office &= next((s["type"] for s in e["sources"] if s["url"] == f["source_url"]), "press") == "official"
        ids += [x for x in [later.page(slug, f["source_url"])] if x not in ids]
    return shape(group, facts, ids, en, te, kind or ("official" if office else "reported"))


def shape(group, facts, ids, en, te, kind):
    nums = [indian(f["value"]) for f in facts]
    return {"group": group, "text": {"en": en.replace("₹ ", "₹\u00a0").format(*nums), "te": te.replace("₹ ", "₹\u00a0").format(*nums)}, "values": [{"value": f["value"], "unit": f["unit"], "as_of": f["as_of"]} for f in facts], "as_of": max(f["as_of"] for f in facts), "kind": kind, "sources": ids}


LINES = [
    line("money", "state-budget-2026-27", (0, 2), "Budget of the state for 2026-27: **₹ {0} crore**, repayment of debt included. Planned for lasting assets: ₹ {1} crore.",
         "2026-27 రాష్ట్ర బడ్జెట్: **₹{0} కోట్లు** (అప్పుల తిరిగి చెల్లింపుతో కలిపి). ఇందులో శాశ్వత ఆస్తుల కోసం ₹{1} కోట్లు ఖర్చు చేయాలని ప్రణాళిక.", "planned"),
    line("money", "state-budget-2026-27", (5,), "Planned gap between spending and income without loans: **₹ {0} crore**.", "అప్పులు కాకుండా వచ్చే ఆదాయానికీ ఖర్చుకూ మధ్య అంచనా తేడా: **₹ {0} కోట్లు**.", "planned"),
    line("money", "state-debt", (1, 0), "Debt of the state in 2025-26: **₹ {0} crore** in the state budget, **₹ {1} crore** in the handbook of the Reserve Bank.",
         "2025-26లో రాష్ట్ర అప్పు: రాష్ట్ర బడ్జెట్ ప్రకారం **₹ {0} కోట్లు**, రిజర్వ్ బ్యాంక్ హ్యాండ్‌బుక్ ప్రకారం **₹ {1} కోట్లు**."),
    line("money", "state-income-2025-26", (0, 3), "Size of the economy in 2025-26 in a new series (base year 2022-23): **₹ {0} crore**; income per person ₹ {1}. Do not compare it with the figures above, which have the base year 2011-12.",
         "కొత్త లెక్క (ఆధార సంవత్సరం 2022-23) ప్రకారం 2025-26లో ఆర్థిక వ్యవస్థ పరిమాణం: **₹ {0} కోట్లు**; తలసరి ఆదాయం ₹ {1}. పై లెక్కల ఆధార సంవత్సరం 2011-12; వాటితో పోల్చవద్దు."),
    line("money", "investment-board-approvals", (0, 1, 3, 4), "The investment board of the state approved **{0} projects** for ₹ {1} crore up to 24 November 2026 and {2} more for ₹ {3} crore on 18 December. An approval does not say that anything is being built.",
         "రాష్ట్ర పెట్టుబడుల బోర్డు 2026 నవంబర్ 24 వరకు ₹ {1} కోట్ల **{0} ప్రాజెక్టులను**, డిసెంబర్ 18న ₹ {3} కోట్ల మరో {2} ప్రాజెక్టులను ఆమోదించింది. ఆమోదం అంటే నిర్మాణం జరుగుతోందని కాదు."),
    line("money", "foreign-investment", (0, 1), "Foreign direct investment in 2025-26: **{0} million US dollars**, the year before {1} million.", "2025-26లో విదేశీ ప్రత్యక్ష పెట్టుబడి: **{0} మిలియన్ అమెరికా డాలర్లు**; అంతకు ముందు ఏడాది {1} మిలియన్లు."),
    new("money", [("ap-state-income-2025-26", 1), ("ap-state-income-2025-26", 5)], "Growth of the economy in 2025-26 without price rises: **{0}%**. Farming, livestock and fishing make up {1}% of it.",
        "2025-26లో ధరల పెరుగుదల లేకుండా ఆర్థిక వృద్ధి: **{0}%**. ఆర్థిక వ్యవస్థలో వ్యవసాయం, పశుపోషణ, మత్స్య రంగం వాటా {1}%."),
    new("money", [("ap-gst-2026-11", 0), ("ap-gst-2026-11", 1), ("ap-gst-2026-11", 3)], "Goods and services tax collected in November 2026: **₹ {0} crore**, {1}% more than a year before. After the settlement with the Centre the state's own share of the month is ₹ {2} crore.",
        "2026 నవంబర్‌లో వసూలైన జీఎస్టీ: **₹ {0} కోట్లు**, ఏడాది క్రితం కంటే {1}% ఎక్కువ; కేంద్రంతో సర్దుబాటు తర్వాత ఆ నెల రాష్ట్ర వాటా ₹ {2} కోట్లు."),
    new("money", [("ap-consumer-prices-2026-11", 0), ("ap-consumer-prices-2026-11", 5), ("ap-consumer-prices-2026-11", 3)], "Consumer prices in November 2026: **{0}%** higher than a year before (all India {1}%); food {2}% higher.",
        "2026 నవంబర్‌లో వినియోగదారుల ధరలు ఏడాది క్రితం కంటే **{0}%** ఎక్కువ (దేశం మొత్తం {1}%); ఆహార ధరలు {2}% ఎక్కువ."),
    new("money", [("ap-exports-2024-25", 0), ("ap-exports-2024-25", 2)], "Goods exported in 2024-25: **{0} million US dollars**, place {1} among the states.", "2024-25లో వస్తు ఎగుమతులు: **{0} మిలియన్ అమెరికా డాలర్లు**; రాష్ట్రాల్లో {1}వ స్థానం."),
    new("money", [("ap-bank-deposits-credit", 5), ("ap-bank-deposits-credit", 6), ("ap-bank-deposits-credit", 4)], "Bank loans in the state in June 2026: **₹ {0} crore**, of which ₹ {1} crore for farming. In March 2026 ₹ {2} were lent for every ₹ 100 of deposits.",
        "2026 జూన్‌లో రాష్ట్రంలో బ్యాంకు రుణాలు: **₹ {0} కోట్లు**; ఇందులో వ్యవసాయానికి ₹ {1} కోట్లు. 2026 మార్చిలో ప్రతి ₹ 100 డిపాజిట్‌కు ₹ {2} రుణం ఇచ్చారు."),
    new("money", [("amaravati-loans", 1), ("amaravati-loans", 0)], "Loans for building Amaravati: the World Bank had paid out **{0} million US dollars** of 800 million by November 2026; the Asian Infrastructure Investment Bank announced {1} million on 29 December.",
        "అమరావతి నిర్మాణానికి రుణాలు: ప్రపంచ బ్యాంకు 2026 నవంబర్ నాటికి 800 మిలియన్లలో **{0} మిలియన్ అమెరికా డాలర్లు** విడుదల చేసింది; ఏషియన్ ఇన్‌ఫ్రాస్ట్రక్చర్ ఇన్వెస్ట్‌మెంట్ బ్యాంక్ డిసెంబర్ 29న {1} మిలియన్ల రుణం ప్రకటించింది."),
    new("work", [("ap-labour-survey-2026-q3", 0), ("ap-labour-survey-2026-q3", 6), ("ap-labour-survey-2026-q3", 1), ("ap-labour-survey-2026-q3", 7)], "Without work, July to September 2026: **{0}%** of the labour force aged 15 and over (all India {1}%); aged 15 to 29: {2}% (all India {3}%).",
        "2026 జూలై నుంచి సెప్టెంబర్ వరకు నిరుద్యోగం: 15 ఏళ్లు, అంతకు పైబడిన శ్రామిక శక్తిలో **{0}%** (దేశం మొత్తం {1}%); 15 నుంచి 29 ఏళ్ల వారిలో {2}% (దేశం మొత్తం {3}%)."),
    new("work", [("ap-labour-survey-2026-q3", 3), ("ap-labour-survey-2026-q3", 4)], "People aged 15 and over who work or look for work: **{0}%**. Of all workers {1}% are in farming, livestock and fishing.",
        "15 ఏళ్లు, అంతకు పైబడిన వారిలో పనిచేస్తున్నవారు లేదా పని వెతుకుతున్నవారు: **{0}%**. పనిచేసేవారిలో {1}% మంది వ్యవసాయం, పశుపోషణ, మత్స్య రంగంలో ఉన్నారు."),
    new("work", [("ap-dsc-2026-teachers", 0)], "Teaching posts being filled in government schools: **{0}**; the tests were set for 20 to 26 December 2026.", "ప్రభుత్వ బడుల్లో భర్తీ చేస్తున్న ఉపాధ్యాయ పోస్టులు: **{0}**; పరీక్షల తేదీలు 2026 డిసెంబర్ 20 నుంచి 26 వరకు."),
    line("energy", "peak-power-demand-andhra-pradesh-2026", (0,), "Highest demand for electricity so far: **{0} MW** on 21 May 2026.", "ఇప్పటివరకు అత్యధిక విద్యుత్ డిమాండ్: 2026 మే 21న **{0} మెగావాట్లు**."),
    new("energy", [("power-demand-outlook-andhra-pradesh-2027", 0), ("power-demand-outlook-andhra-pradesh-2027", 1), ("ap-electricity-use", 4)], "Highest demand expected in March 2027: **{0} MW**, {1} MW more than available (Central Electricity Authority); the state expected {2} MW in November 2026.",
        "2027 మార్చికి అంచనా వేసిన గరిష్ఠ విద్యుత్ డిమాండ్: **{0} మెగావాట్లు**, అందుబాటులో ఉండే దానికంటే {1} మెగావాట్లు ఎక్కువ (కేంద్ర విద్యుత్ ప్రాధికార సంస్థ); 2026 నవంబర్‌లో రాష్ట్రం వేసిన అంచనా {2} మెగావాట్లు.", "planned"),
    new("energy", [("ap-electricity-use", 3)], "Electricity used from April to November 2026: **{0}%** more than in the same months of 2025.", "2026 ఏప్రిల్ నుంచి నవంబర్ వరకు విద్యుత్ వినియోగం: 2025లో ఇవే నెలల కంటే **{0}%** ఎక్కువ."),
    new("energy", [("rooftop-solar-andhra-pradesh", 0), ("rooftop-solar-andhra-pradesh", 1)], "Solar plants on the roofs of homes under the national scheme: **{0}** by 18 November 2026; the goal for the end of that month was {1}.",
        "జాతీయ పథకం కింద ఇళ్ల పైకప్పులపై సౌర విద్యుత్ ప్లాంట్లు: 2026 నవంబర్ 18 నాటికి **{0}**; ఆ నెల చివరికి లక్ష్యం {1}."),
    new("energy", [("electricity-prices-2027-28-andhra-pradesh", 4)], "Electricity prices proposed for 2027-28: the basic price for homes stays; for industry and shops the expensive time grows from 4 to **{0} hours a day**. Not decided yet.",
        "2027-28కి ప్రతిపాదించిన విద్యుత్ ధరలు: ఇళ్లకు ప్రాథమిక ధర మారదు; పరిశ్రమలు, దుకాణాలకు ఎక్కువ ధర ఉండే సమయం రోజుకు 4 నుంచి **{0} గంటలకు** పెరుగుతుంది. ఇంకా నిర్ణయం కాలేదు.", "planned"),
    new("transport", [("answer-national-highways-andhra-2026-12", 6), ("answer-national-highways-andhra-2026-12", 4), ("answer-national-highways-andhra-2026-12", 0), ("answer-national-highways-andhra-2026-12", 1)], "National highways built from April to November 2026: **{0} km**; {1} km in the whole year 2025-26. {2} projects of the highways authority for ₹ {3} crore are under construction.",
        "2026 ఏప్రిల్ నుంచి నవంబర్ వరకు నిర్మించిన జాతీయ రహదారులు: **{0} కి.మీ.**; 2025-26 ఏడాది మొత్తంలో {1} కి.మీ. జాతీయ రహదారుల సంస్థ చేపట్టిన ₹ {3} కోట్ల {2} ప్రాజెక్టులు నిర్మాణంలో ఉన్నాయి."),
    new("transport", [("answer-railways-andhra-2026-12", 3), ("answer-railways-andhra-2026-12", 1), ("answer-railways-andhra-2026-12", 0), ("answer-railways-andhra-2026-12", 5)], "New railway lines and further tracks in use by March 2026: **{0} km** of {1} km in {2} projects. Money for railways in the state in 2026-27: ₹ {3} crore.",
        "2026 మార్చి నాటికి వినియోగంలోకి వచ్చిన కొత్త, అదనపు రైలు మార్గాలు: {2} ప్రాజెక్టుల్లోని {1} కి.మీ.లో **{0} కి.మీ.** 2026-27లో రాష్ట్రంలో రైల్వేకు కేటాయింపు ₹ {3} కోట్లు."),
    new("transport", [("answer-amrit-bharat-stations-andhra-2026-12", 1), ("answer-amrit-bharat-stations-andhra-2026-12", 0)], "Railway stations finished under the Amrit Bharat programme: **{0}** of {1}.", "అమృత్ భారత్ పథకం కింద పూర్తయిన రైల్వే స్టేషన్లు: {1}లో **{0}**."),
    line("homes", "ap-housing-programme", (1, 0), "Homes finished under state and central schemes: **{0}** of {1} sanctioned.", "రాష్ట్ర, కేంద్ర పథకాల కింద పూర్తయిన ఇళ్లు: మంజూరైన {1} ఇళ్లలో **{0}**."),
    new("homes", [("answer-urban-houses-andhra-2026-08", 2), ("answer-urban-houses-andhra-2026-08", 0), ("answer-urban-houses-andhra-2026-08", 3)], "In towns alone, first urban scheme: **{0}** homes finished of {1} sanctioned; {2} are lived in.",
        "పట్టణాల్లో మాత్రమే, మొదటి పట్టణ పథకం కింద: మంజూరైన {1} ఇళ్లలో **{0}** పూర్తి; {2} ఇళ్లలో నివసిస్తున్నారు."),
    new("health", [("ap-infant-deaths-2024", 0), ("ap-infant-deaths-2024", 2)], "Children who die before their first birthday, sample survey 2024: **{0}** of every 1,000 born; in 2004 it was {1}.", "మొదటి పుట్టినరోజు లోపే మరణించే పిల్లలు, 2024 నమూనా సర్వే: ప్రతి 1,000 జననాలకు **{0}**; 2004లో {1}."),
    new("health", [("ap-life-expectancy-2019-23", 0), ("ap-life-expectancy-2019-23", 2)], "Life expectancy at birth, 2019 to 2023: **{0} years** (all India {1}).", "పుట్టినప్పటి ఆయుర్దాయం అంచనా, 2019 నుంచి 2023 వరకు: **{0} ఏళ్లు** (దేశం మొత్తం {1})."),
    new("health", [("ap-government-hospital-beds", 0), ("ap-government-hospital-beds", 1)], "Beds in government hospitals: **{0}** in {1} hospitals (table of December 2025, older count).", "ప్రభుత్వ ఆసుపత్రుల్లో పడకలు: {1} ఆసుపత్రుల్లో **{0}** (2025 డిసెంబర్ పట్టిక, పాత లెక్క)."),
    new("health", [("ap-births-registered-2024", 0), ("ap-births-registered-2024", 1)], "Births registered in 2024: **{0}**, with {1} girls for every 1,000 boys.", "2024లో నమోదైన జననాలు: **{0}**; ప్రతి 1,000 మంది బాలురకు {1} మంది బాలికలు."),
    new("learning", [("ap-literacy-2025", 0), ("ap-literacy-2025", 2)], "People aged 7 and over who can read and write: **{0}%** in the national labour survey of 2025; the state government gives {1}% for 2026.",
        "ఏడేళ్లు, అంతకు పైబడిన వారిలో చదవడం, రాయడం వచ్చినవారు: 2025 జాతీయ శ్రామిక సర్వేలో **{0}%**; రాష్ట్ర ప్రభుత్వం 2026కు చెప్పినది {1}%."),
    new("learning", [("ap-schools-2025-26", 0), ("ap-schools-2025-26", 1)], "Pupils who stay in school up to class 10 in 2025-26: **{0}%**; up to class 12: {1}%.", "2025-26లో పదో తరగతి వరకు బడిలో కొనసాగేవారు: **{0}%**; పన్నెండో తరగతి వరకు: {1}%."),
]

if __name__ == "__main__":
    (ROOT / "out/stats/state_facts.json").write_text(json.dumps({"unit": "s:28", "lines": LINES}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    p = ROOT / "sources.csv"; known = {r["id"] for r in csv.DictReader(p.open(encoding="utf-8", newline=""))}
    with p.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\r\n" if b"\r\n" in p.read_bytes()[:2000] else "\n")
        for k, (title, who, url) in used.items():
            if f"src:{k}" not in known:
                w.writerow([f"src:{k}", title, who, url, "all rights reserved", "Single figures with a link only", "2026-12-23", "figures"])
    later.register(p)
    for x in LINES:
        print(x["group"], x["as_of"], x["kind"], x["text"]["en"])
