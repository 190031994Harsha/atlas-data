"""Newer figures of the whole state for the card of Andhra Pradesh: out/stats/state_facts.json

python pipelines/stats/state_facts.py
Every number is taken from pipelines/projects/data/opened_2026-12-23.json (pages opened and read by two readers) by slug and place in the list, never typed here. Figures the second reader could not confirm are not used.
"""
import csv, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
E = {e["slug"]: e for e in json.loads((ROOT / "pipelines/projects/data/opened_2026-12-23.json").read_text("utf-8"))["entries"]}
SRC = {  # address -> id, title, publisher
    "prsindia.org/budgets/states/andhra-pradesh": ("prs-ap-budget-2026-27", "Andhra Pradesh Budget Analysis 2026-27", "PRS Legislative Research"),
    "telanganatoday.com/andhra-pradesh-presents": ("telanganatoday-ap-budget-2026", "Report on the state budget 2026-27", "Telangana Today"),
    "deccanchronicle.com/southern-states/andhra-pradesh/ap-stands-fourth": ("dc-ap-income-debt-2026", "Report on income and debt in the handbook of the Reserve Bank", "Deccan Chronicle"),
    "deccanchronicle.com/southern-states/andhra-pradesh/ap-records-98": ("dc-ap-gsdp-new-series-2026", "Report on the state income in the new series", "Deccan Chronicle"),
    "deccanchronicle.com/amp/southern-states/andhra-pradesh/ap-cm-clears": ("dc-sipb-24-2026", "Report on the 24th meeting of the investment board", "Deccan Chronicle"),
    "deccanchronicle.com/amp/southern-states/andhra-pradesh/ap-sipb-clears": ("dc-sipb-25-2026", "Report on the 25th meeting of the investment board", "Deccan Chronicle"),
    "dailypioneer.com/news/cm-naidu-sets-2029": ("pioneer-ap-homes-2026", "Report on the housing programme of the state", "The Pioneer"),
    "devdiscourse.com/article/headlines/3918440": ("devdiscourse-ap-power-2026", "Report on the record of electricity use", "Devdiscourse"),
    "deccanchronicle.com/southern-states/andhra-pradesh/ap-ranks-fourth-in-pm": ("dc-ap-rooftop-solar-2026", "Report on solar power on homes", "Deccan Chronicle"),
    "thehansindia.com/news/cities/amaravati/aps-fdi": ("hans-ap-fdi-2026", "Report on foreign investment in the state", "The Hans India"),
}
used = {}


def indian(v):
    if v != int(v):
        return str(v)
    s = str(int(v)); h, t = s[:-3], s[-3:]
    return re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", h) + "," + t if h else t


def line(slug, places, en, te, kind="reported"):
    facts = [E[slug]["facts"][i] for i in places]; ids = []
    for f in facts:
        url = re.sub(r"^https?://(www\.)?", "", f["source_url"])
        sid, title, who = next(v for k, v in SRC.items() if url.startswith(k))
        used[sid] = (title, who, f["source_url"])
        ids += [f"src:{sid}"] if f"src:{sid}" not in ids else []
    nums = [indian(f["value"]) for f in facts]
    return {"text": {"en": en.replace("₹ ", "₹\u00a0").format(*nums), "te": te.replace("₹ ", "₹\u00a0").format(*nums)}, "values": [{"value": f["value"], "unit": f["unit"], "as_of": f["as_of"]} for f in facts], "as_of": max(f["as_of"] for f in facts), "kind": kind, "sources": ids}


LINES = [
    line("state-budget-2026-27", (0, 2), "Budget of the state for 2026-27: **₹ {0} crore**, repayment of debt included. Planned for lasting assets: ₹ {1} crore.",
         "2026-27 రాష్ట్ర బడ్జెట్: **₹ {0} కోట్లు** (అప్పుల తిరిగి చెల్లింపుతో కలిపి). ఇందులో శాశ్వత ఆస్తుల కోసం ₹ {1} కోట్లు ఖర్చు చేయాలని ప్రణాళిక.", "planned"),
    line("state-budget-2026-27", (5,), "Planned gap between spending and income without loans: **₹ {0} crore**.", "అప్పులు కాకుండా వచ్చే ఆదాయానికీ ఖర్చుకూ మధ్య అంచనా తేడా: **₹ {0} కోట్లు**.", "planned"),
    line("state-debt", (1, 0), "Debt of the state in 2025-26: **₹ {0} crore** in the state budget, **₹ {1} crore** in the handbook of the Reserve Bank.",
         "2025-26లో రాష్ట్ర అప్పు: రాష్ట్ర బడ్జెట్ ప్రకారం **₹ {0} కోట్లు**, రిజర్వ్ బ్యాంక్ హ్యాండ్‌బుక్ ప్రకారం **₹ {1} కోట్లు**."),
    line("state-income-2025-26", (0, 3), "Size of the economy in 2025-26 in a new series (base year 2022-23): **₹ {0} crore**; income per person ₹ {1}. Do not compare it with the figures above, which have the base year 2011-12.",
         "కొత్త లెక్క (ఆధార సంవత్సరం 2022-23) ప్రకారం 2025-26లో ఆర్థిక వ్యవస్థ పరిమాణం: **₹ {0} కోట్లు**; తలసరి ఆదాయం ₹ {1}. పై అంకెల ఆధార సంవత్సరం 2011-12; వాటితో పోల్చవద్దు."),
    line("investment-board-approvals", (0, 1, 3, 4), "The investment board of the state approved **{0} projects** for ₹ {1} crore up to 24 November 2026 and {2} more for ₹ {3} crore on 18 December. An approval does not say that anything is being built.",
         "రాష్ట్ర పెట్టుబడుల బోర్డు 2026 నవంబర్ 24 వరకు ₹ {1} కోట్ల **{0} ప్రాజెక్టులను**, డిసెంబర్ 18న ₹ {3} కోట్ల మరో {2} ప్రాజెక్టులను ఆమోదించింది. ఆమోదం అంటే నిర్మాణం జరుగుతోందని కాదు."),
    line("foreign-investment", (0, 1), "Foreign direct investment in 2025-26: **{0} million US dollars**, the year before {1} million.", "2025-26లో విదేశీ ప్రత్యక్ష పెట్టుబడి: **{0} మిలియన్ అమెరికా డాలర్లు**; అంతకు ముందు ఏడాది {1} మిలియన్లు."),
    line("ap-housing-programme", (1, 0), "Homes finished under state and central schemes: **{0}** of {1} sanctioned.", "రాష్ట్ర, కేంద్ర పథకాల కింద పూర్తయిన ఇళ్లు: మంజూరైన {1} ఇళ్లలో **{0}**."),
    line("peak-power-demand-andhra-pradesh-2026", (0,), "Highest demand for electricity so far: **{0} MW** on 21 May 2026.", "ఇప్పటివరకు అత్యధిక విద్యుత్ డిమాండ్: 2026 మే 21న **{0} మెగావాట్లు**."),
    line("rooftop-solar-andhra-pradesh", (0,), "Homes with solar power on the roof under the national scheme: **{0}**.", "జాతీయ పథకం కింద పైకప్పుపై సౌర విద్యుత్ ఉన్న ఇళ్లు: **{0}**."),
]

if __name__ == "__main__":
    (ROOT / "out/stats/state_facts.json").write_text(json.dumps({"unit": "s:28", "lines": LINES}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    p = ROOT / "sources.csv"; known = {r["id"] for r in csv.DictReader(p.open(encoding="utf-8", newline=""))}
    with p.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\r\n" if b"\r\n" in p.read_bytes()[:2000] else "\n")
        for k, (title, who, url) in used.items():
            if f"src:{k}" not in known:
                w.writerow([f"src:{k}", title, who, url, "all rights reserved", "Single figures with a link only", "2026-12-23", "figures"])
    for x in LINES:
        print(x["as_of"], x["text"]["en"])
