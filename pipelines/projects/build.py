"""Builds out/projects/ (index, items, India list, promise check, investments), out/search/projects.json, out/stats/extra/projects.json and the catalogue entries.

python pipelines/projects/build.py          then: python pipelines/projects/test_build.py
Order: entries from the sources, opened.apply, telugu.apply, lines.fill, then everything derived (derive.py) from what is in the entries, then writing.
"""
import csv, importlib, json, re, sys
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import derive, lines, own, rules, telugu  # noqa: E402
from derive import late, months, said  # noqa: E402,F401

OUT, TODAY = ROOT / "out/projects", "2026-12-23"
MO, ST, NH, SES = own.MO, own.ST, own.NH, own.SES
LAST = derive.LAST  # newest MoSPI report, from data/mospi_ap.json
with (ROOT / "sources.csv").open(encoding="utf-8", newline="") as f:
    READ = {r["id"]: r["retrieved_at"] for r in csv.DictReader(f)}
if MO not in READ:
    sys.exit(f"sources.csv has no row {MO}")

DISTRICT = {  # names in the sources -> code of the Local Government Directory (copy of 8 December 2026)
    745: "Alluri Sitharama Raju", 744: "Anakapalli", 502: "Anantapuramu|Anantapuram", 753: "Annamayya", 750: "Bapatla", 503: "Chittoor", 747: "Dr. B.R. Ambedkar Konaseema|Konaseema|Dr",
    505: "East Godavari", 748: "Eluru", 506: "Guntur", 746: "Kakinada", 510: "Krishna", 511: "Kurnool", 790: "Markapuram", 755: "Nandyal|Nandyala", 749: "NTR", 751: "Palnadu",
    743: "Parvathipuram Manyam", 791: "Polavaram", 517: "Prakasam", 519: "Srikakulam", 515: "Sri Potti Sri Ramulu Nellore|S.P.S.R. Nellore", 754: "Sri Sathya Sai|Sri Satya Sai", 752: "Tirupati",
    520: "Visakhapatnam", 521: "Vizianagaram", 523: "West Godavari", 504: "YSR Kadapa"}
CODE = {n: f"d:{c}" for c, names in DISTRICT.items() for n in names.split("|")}
STATE = {"Andaman & Nicobar": 35, "Dadra & Nagar Haveli and Daman & Diu": 38, "Andhra Pradesh": 28, "Arunachal Pradesh": 12, "Assam": 18, "Bihar": 10, "Chandigarh": 4, "Chhattisgarh": 22, "Delhi": 7, "Goa": 30, "Gujarat": 24, "Haryana": 6,
         "Himachal Pradesh": 2, "Jammu and Kashmir": 1, "Jharkhand": 20, "Karnataka": 29, "Kerala": 32, "Ladakh": 37, "Lakshadweep": 31, "Madhya Pradesh": 23, "Maharashtra": 27, "Manipur": 14, "Meghalaya": 17,
         "Mizoram": 15, "Nagaland": 13, "Odisha": 21, "Puducherry": 34, "Punjab": 3, "Rajasthan": 8, "Sikkim": 11, "Tamil Nadu": 33, "Telangana": 36, "Tripura": 16, "Uttar Pradesh": 9, "Uttarakhand": 5, "West Bengal": 19}
SECTOR = {"Railways": "rail", "Roads & Highways": "road", "Coal": "industry", "Oil & Gas": "energy", "Transmission & Distribution": "energy", "Electricity Generation": "energy", "Education": "education",
          "Urban Public Transport": "metro", "Steel": "industry", "Aviation & Aviation Infrastructure": "airport", "Healthcare": "health", "Waste & Water": "water", "Real Estate": "housing", "Metals & Mining": "industry",
          "Construction": "other", "Logistics Infrastructure": "industry", "Water Resources": "dam", "Telecom": "it", "Telecommunication": "it", "Ports": "port", "Shipping": "port", "Inland Waterways": "port", "Tourism": "tourism", "Tourism, Hospitality & Wellness": "tourism"}

data = lambda n: json.loads((HERE / "data" / n).read_text("utf-8"))  # noqa: E731
POS = data("positions.json")


def source(month):
    return "src:mospi-" + month


def place(entry, key):
    p = POS.get(key, {})
    entry["at"] = p.get("at")
    entry["position"] = p.get("position", "district") if p.get("at") else "district"
    d = p.get("district")
    entry["district"] = CODE[d] if d else None
    if p.get("place") and entry["position"] == "approximate":
        entry["pin"] = {"en": p["place"]}
        entry["pin_source"] = "src:osm"


def clean(t):
    return re.sub(r"\s+", " ", t).strip()


def filled(node, words):
    """Puts the figures of the newest report into the texts of own.ENRICH."""
    if isinstance(node, dict):
        return {k: re.sub(r"\{(\w+)\}", lambda m: words[k][m[1]], v) if k in words and isinstance(v, str) else filled(v, words) for k, v in node.items()}
    return [filled(v, words) for v in node] if isinstance(node, list) else node


items, ids = [], derive.Ids(HERE / "data/ids.json")


def add(e):
    """Appends an entry. A hand-written id stays; one that is taken gets a number."""
    e["id"] = ids.fixed(e)
    items.append(e)
    return e


# 1. Central projects in the state (MoSPI), with highway contracts joined ---------------------------------------------------------
NHAI = {r["n"]: r for r in data("nhai.json")}
JOIN = {11: 618525, 16: 618524, 25: 618718, 27: 618806, 29: 618803, 30: 618805, 32: 618807, 34: 618804, 36: 618719, 38: 619123, 39: 619124, 41: 619125, 42: 619126, 43: 618713, 44: 618721, 45: 618827,
        46: 618714, 47: 619140, 48: 619141, 49: 618920, 50: 619046, 53: 619102, 54: 618633, 59: 618769, 61: 618818, 62: 619143, 63: 619212}
CONTRACT = {str(c): NHAI[n] for n, c in JOIN.items()}
iso = lambda d: "-".join(reversed(d.split("-")))  # noqa: E731


def contract_facts(c):
    f = [{"key": "length", "value": c["km"], "unit": "km", "as_of": "2026-12-01", "kind": "official", "source": NH}]
    if c["crore"]:
        f.append({"key": "contract_value", "value": c["crore"], "unit": "crore rupees", "as_of": "2026-12-01", "kind": "official", "source": NH})
    return f


FIRST = data("first_dates.json")  # {MoSPI code: [{first, report, page, odd?}]}: every first date a report gives, oldest report of each date
COSTS = data("first_costs.json")  # {MoSPI code: {crore, report, page}}: original cost in the oldest report with the project
about = {}
for ln in (HERE / "data/central_ap.tsv").read_text("utf-8").splitlines():
    code, slug, title, kind, _ = ln.split("\t")
    about[code] = (slug, title, kind)
for r in data("mospi_ap.json"):
    last = r["series"][-1][0]  # a project that left the list without being completed keeps the month of its last report
    mo = source(last)
    if r["code"] not in about:
        sys.exit(f"MoSPI code {r['code']} has no line in data/central_ap.tsv (slug, title, kind, place)")
    slug, title, kind = about[r["code"]]
    if last != LAST:
        print("not in the newest report:", slug, last)
    if not rules.ok(title):
        continue
    dates = sorted(FIRST.get(r["code"], []) + ([{"first": r["doc"], "report": last, "page": r["page"]}] if r["doc"] and r["doc"] not in {x["first"] for x in FIRST.get(r["code"], [])} else []), key=lambda x: (x["first"], x["report"]))
    use = [x for x in dates if not x.get("odd")] or dates  # a date a few months after the approval looks like a slip: shown, not used
    first, first_src = (use[0]["first"], source(use[0]["report"])) if use else (None, None)
    target = r["doc_revised"] or r["doc"]
    pct, open_ = r["percent"], r["percent"] < 100
    e = {"id": f"p:{slug}", "name": {"en": title}, "official_name": clean(r["name"]), "kind": kind, "status": "construction" if pct > 0 else "preparation", "status_as_of": last,
         "progress": [{"date": m, "percent": p, "source": source(m)} for m, p, *_ in r["series"]], "money": [], "timeline": [], "promoter": clean(r["agency"]), "confidence": "high", "updated": READ[mo], "sec": "central", "page": [r["page"]]}
    place(e, slug)
    if r["cost"]:
        e["money"].append({"crore": r["cost"], "what": "sanctioned", "as_of": last, "source": mo})
    if r["cost_revised"] and r["cost_revised"] != r["cost"]:
        e["money"].append({"crore": r["cost_revised"], "what": "revised", "as_of": last, "source": mo})
    if r["spent"]:
        e["money"].append({"crore": r["spent"], "what": "spent", "as_of": last, "source": mo})
    if r["approved"]:
        e["timeline"].append({"date": r["approved"], "type": "approved", "text": {"en": "Approved", "te": "ఆమోదం"}, "source": mo})
    if r["start"]:
        e["timeline"].append({"date": r["start"], "type": "started", "text": {"en": "Start date in the report", "te": "నివేదికలో ఉన్న పని మొదలు తేదీ"}, "source": mo})
    if first:
        e["timeline"].append({"date": first, "type": "target", "text": {"en": "Original completion date in the reports", "te": "నివేదికల్లో ఉన్న అసలు గడువు"}, "source": first_src})
    before, changes = None, []
    for m, _, _, t, _ in r["series"]:
        if t and before and t != before:
            changes.append({"date": m, "from": before, "to": t, "kind": "earlier" if months(before, t) < 0 else "renewed" if months(before, m) >= 0 else "delayed", "source": source(m)})
        before = t or before
    e["date_changes"] = changes
    if target:
        e["target"] = {"date": target, "first_target": first, "source": mo, **({"first_source": first_src} if first and first_src != mo else {})}
        n = months(first, target) if first else 0
        if n > 0 or changes:
            head = (f"The date in the {said(last)[0]} report is {n} months later than the original date in the reports" if n > 0 else "The date is not later than the original date in the reports") if first else "Promised date"
            head_te = (f"{said(last)[1]} నివేదికలోని గడువు, నివేదికల్లోని అసలు గడువు కంటే {n} నెలలు ఆలస్యం" if n > 0 else "నివేదికల్లోని అసలు గడువు కంటే ఆలస్యం లేదు") if first else "చెప్పిన గడువు"
            k = len(changes)
            e["timeline"].append({"date": changes[-1]["date"] if k else last, "type": "delayed" if n > 0 else "other", "source": changes[-1]["source"] if k else mo,
                                  "text": {"en": head + (f"; changed {'once' if k == 1 else f'{k} times'} in the reports since July 2025" if k else ""), "te": head_te + (f"; 2025 జూలై నుంచి నివేదికల్లో {'ఒకసారి' if k == 1 else f'{k} సార్లు'} మారింది" if k else "")}})
    views = {x["first"]: x for x in reversed(dates)}  # the oldest report of each date
    if len(views) > 1:
        e["disagree"] = [{"topic": {"en": "Original completion date", "te": "మొదట చెప్పిన గడువు"}, "views": [
            {"text": {"en": f"MoSPI report of {said(v['report'])[0]}, page {v['page']}: {said(d)[0]}", "te": f"కేంద్ర గణాంక శాఖ (MoSPI) {said(v['report'])[1]} నివేదిక, పేజీ {v['page']}: {said(d)[1]}"}, "source": source(v["report"])} for d, v in sorted(views.items())]}]
    old = COSTS.get(r["code"])
    if old and r["cost"] and abs(old["crore"] - r["cost"]) > 0.05 * min(old["crore"], r["cost"]):
        e["disagree"] = e.get("disagree", []) + [{"topic": {"en": "Original cost", "te": "మొదట చెప్పిన అంచనా వ్యయం"}, "views": [
            {"text": {"en": f"MoSPI report of {said(m)[0]}, page {pg}: ₹{derive.grouped(v)} crore", "te": f"కేంద్ర గణాంక శాఖ (MoSPI) {said(m)[1]} నివేదిక, పేజీ {pg}: ₹{derive.grouped(v)} కోట్లు"}, "source": source(m)} for m, pg, v in ((old["report"], old["page"], old["crore"]), (last, r["page"], r["cost"]))]}]
    c = CONTRACT.get(r["code"])
    if c:
        e["facts"] = contract_facts(c)
        e["timeline"].append({"date": iso(c["awarded"]), "type": "milestone", "text": {"en": f"Contract awarded to {c['contractor']}"}, "source": NH})
    if not open_:
        e["today"] = {"en": "The report gives 100% physical progress and still lists the project as ongoing.", "te": "కట్టడం పని 100% పూర్తయినట్లు నివేదికలో ఉంది; అయినా అదే నివేదిక దీన్ని ఇంకా కొనసాగుతున్న ప్రాజెక్టుగానే చూపుతోంది."}
    here = {"percent": f"{pct:g}", "spent": derive.grouped(round(r["spent"] or 0))}
    x = filled(own.ENRICH.get(slug, {}), {k: here | {"month": said(last)[i], "first": said(first)[i] if first else ""} for i, k in enumerate(("en", "te"))})
    if not pct and "idle" in x:
        x["today"] = x["idle"]
    if x.get("name_te"):
        e["name"]["te"] = x["name_te"]
    for k in ("promoter", "today", "future", "problems"):
        if k in x:
            e[k] = x[k]
    e["disagree"] = x.get("disagree", []) + e.get("disagree", [])
    e["timeline"] += x.get("timeline", [])
    if slug in own.FLAG:
        e["flag"] = True
    if slug == "amaravati-railway":
        e["shape"] = "lines.geojson"
    add(e)

# 1b. Projects that a MoSPI report lists as completed ------------------------------------------------------------------------------
DONE = {ln.split("\t")[0]: ln.split("\t")[2:] for ln in (HERE / "data/done_ap.tsv").read_text("utf-8").splitlines()}
for r in data("mospi_done.json"):
    en, te, kind, d = (DONE[r["code"]] + [""])[:4]
    src, (men, mte) = source(r["report"]), said(r["report"])
    target = r["doc_revised"] or r["doc"]
    e = {"id": r["id"], "name": {"en": en, "te": te}, "official_name": clean(r["name"]), "kind": kind, "status": "operating", "status_as_of": r["report"], "completed": r["report"], "completed_on": r["completed_on"], "district": f"d:{d}" if d.strip() else None, "at": None, "position": "district",
         "money": [{"crore": r[k], "what": w, "as_of": r["report"], "source": src} for k, w in (("cost", "sanctioned"), ("cost_revised", "revised"), ("spent", "spent")) if r[k] and not (k == "cost_revised" and r[k] == r["cost"])],
         "timeline": [{"date": r[k], "type": t, "text": {"en": x, "te": y}, "source": src} for k, t, x, y in (("approved", "approved", "Approved", "ఆమోదం"), ("start", "started", "Start date in the report", "నివేదికలో ఉన్న పని మొదలు తేదీ"), ("doc", "target", "Original completion date in the report", "నివేదికలో మొదట చెప్పిన గడువు")) if r[k]],
         "target": {"date": target, "first_target": r["doc"], "source": src} if target else None, "promoter": clean(r["agency"]), "confidence": "high", "updated": TODAY, "sec": "central", "page": [r["page"]],
         "today": {"en": f"The ministry's report of {men} lists it as completed.", "te": f"{mte} నాటి కేంద్ర మంత్రిత్వ శాఖ నివేదికలో ఇది పూర్తయినట్లు ఉంది."}}
    e["timeline"].append({"date": r["completed_on"] or r["report"], "type": "completed", "source": src, "text": {"en": "Completed" if r["completed_on"] else f"Listed as completed in the report of {men}", "te": "పూర్తయింది" if r["completed_on"] else f"{mte} నివేదికలో పూర్తయినట్లు ఉంది"}})
    if r["id"][2:] in POS:  # a work we knew before it was finished keeps its pin
        place(e, r["id"][2:])
    if r["id"][2:] in own.FLAG:
        e["flag"] = True
    add(e)

# 2. Entries from the state's survey and the capital plan -------------------------------------------------------------------------
for o in own.OWN:
    e = dict(o)
    e["updated"], e["sec"] = TODAY, "state"
    if isinstance(o["at"], str):
        place(e, o["id"][2:])
    d = e["district"]
    e["district"] = CODE[d] if d and not d.startswith("d:") else d
    e.setdefault("timeline", [])
    add(e)

REMARK = {"closed": ("stalled", "Contract ended before the work was complete"), "land": ("stalled", "Contract ended before the work was complete, because of a land acquisition problem"), "done": ("operating", "The survey marks it as completed"),
          "rest": ("construction", "The contract was closed; the remaining work goes on under another programme"), "going": ("construction", "The survey says: work in progress"), "estimate": ("announced", "An estimate was submitted; no work yet")}
TE_REMARK = {"closed": "పనులు పూర్తికాకముందే కాంట్రాక్టు ముగిసింది", "land": "భూసేకరణ సమస్య వల్ల పనులు పూర్తికాకముందే కాంట్రాక్టు ముగిసింది", "done": "పూర్తయినట్లు సర్వేలో ఉంది", "going": "పనులు జరుగుతున్నట్లు సర్వేలో ఉంది", "rest": "కాంట్రాక్టు ముగించారు; మిగిలిన పని మరో పథకం కింద కొనసాగుతోంది", "estimate": "అంచనా సమర్పించారు; ఇంకా పనులు లేవు"}
for slug, en, te, kind, dist, pct, mark, acres in own.IRRIGATION:
    year = mark if mark and mark.isdigit() else None
    status, text = REMARK.get(mark, ("construction" if pct else "preparation", None))
    e = {"id": f"p:{slug}", "name": {"en": en, **({"te": te} if te else {})}, "kind": kind, "district": CODE[dist] if dist else None, "at": None, "position": "district", "status": status, "status_as_of": "2024-12",
         "progress": [{"date": "2024-12", "percent": pct, "source": SES}], "timeline": [], "promoter": "Water Resources Department, Andhra Pradesh", "confidence": "high", "updated": TODAY, "sec": "state"}
    if slug in ("veligonda", "handri-neeva-1", "handri-neeva-2"):
        e["flag"] = True
    if year:
        e["target"] = {"date": year, "first_target": None, "source": SES}
        e["timeline"].append({"date": year, "type": "target", "text": {"en": "Completion year in the state's survey of 2024-25", "te": "రాష్ట్ర 2024-25 సర్వేలో చెప్పిన పూర్తయ్యే సంవత్సరం"}, "source": SES})
    if text:
        early = status == "stalled"  # the survey says only that the contract was closed: the words shown to people say no more
        e["today"] = {"en": text + (" (survey, December 2024)" if early else " (December 2024)"), **({"te": TE_REMARK[mark] + (" (సర్వే, డిసెంబర్ 2024)" if early else " (డిసెంబర్ 2024)")} if mark in TE_REMARK else {})}
    both = (" (phases I and II together)", " (రెండు దశలు కలిపి)") if e["id"] in ("p:handri-neeva-1", "p:galeru-nagari-1") else ("", "")  # one cell of annexure 7.2 for both phases
    if acres:
        e["future"] = {"en": f"Planned: {derive.grouped(acres)} acres of new irrigation{both[0]}. Land whose water is to be made secure stands apart in the survey.", "te": f"ప్రణాళిక: {derive.grouped(acres)} ఎకరాలకు కొత్తగా సాగునీరు{both[1]}. ఇప్పటికే సాగునీరున్న భూముల స్థిరీకరణ లెక్క సర్వేలో వేరుగా ఉంది.", "source": SES}
    add(e)

# 3. Highway contracts that MoSPI does not list ------------------------------------------------------------------------------------
TITLE = {1: "NH-67: bridge repair near Kadirinayunipalle", 2: "NH-16: service road opposite Kaza", 3: "NH-565: underpass for the IISER campus", 4: "NH-565: new high-level bridge at km 466", 5: "NH-16: interchange for Bhogapuram airport",
         6: "NH-30: railway bridge near Ibrahimpatnam", 7: "NH-16: railway bridge at km 406, Chilakaluripet–Vijayawada", 8: "NH-16: railway bridge at km 431, Chilakaluripet–Vijayawada", 9: "NH-16: underpasses at Nagulauppalapadu and Rajupalem junction",
         10: "NH-16: underpasses at Rajupalem and Jonnathali crossroads", 12: "NH-565: road lighting at Venkatagiri", 13: "NH-44: interchange at Yerramanchi and Gudipalli", 14: "NH-16: underpass at Golagamudi and flyover at Nellore T junction",
         15: "NH-16 and NH-216A: solar lights at 18 places", 17: "NH-44: underpasses, km 376 to 438 (package 3)", 18: "NH-44: underpasses, km 212 to 326 (package 1)", 19: "NH-216A: safer junctions at Madiki, Choppella and Ravulapalem",
         20: "NH-4: road safety works, Tamil Nadu border to Nalagampalli", 21: "NH-216A: service roads at three flyovers", 22: "NH-16: five accident spots, km 1223 to 1255", 23: "NH-216A: flyovers at Jonnada, Undrajavaram and Tetali",
         24: "NH-44: underpasses, km 339 to 370 (package 2)", 26: "NH-16: eight accident spots, km 1272 to 1353", 28: "NH-67: road strengthening, Mydukur to Badvel", 31: "NH-516F: Achampeta junction port road, four lanes", 33: "NH-544D: strengthening of old road parts, Anantapur to Bugga",
         35: "NH-340C: strengthening of old road parts, Kurnool to Atmakur", 37: "NH-16 and NH-216A: solar lights at 104 places", 40: "NH-71: strengthening of old road parts, Renigunta to Naidupeta", 51: "NH-71: strengthening of old road parts, Madanapalle to Kalur",
         52: "NH-69: lighting and road safety, Nalagampalli to the Karnataka border", 55: "NH-44: road renewal, km 211 to 358", 56: "NH-16: safety works at accident spots, Chilakaluripet–Vijayawada", 57: "NH-67: strengthening, Chunchuluru to Nellore",
         58: "NH-716: strengthening, Renigunta to Kadapa", 60: "NH-65: accident spots and crossings, Hyderabad–Vijayawada"}
for n, r in NHAI.items():
    if n in JOIN:
        continue
    e = {"id": f"p:nhai-{n}-{re.sub('[^a-z0-9]+', '-', TITLE[n].lower()).strip('-')[:40].strip('-')}", "name": {"en": TITLE[n]}, "official_name": clean(r["name"]), "kind": "road", "status": "construction", "status_as_of": "2026-12-01",
         "money": [{"crore": r["crore"], "what": "sanctioned", "as_of": "2026-12-01", "source": NH}] if r["crore"] else [], "facts": contract_facts(r)[:1], "promoter": "National Highways Authority of India (NHAI)", "confidence": "high", "updated": TODAY, "sec": "road",
         "timeline": [{"date": iso(r["awarded"]), "type": "approved", "text": {"en": f"Contract awarded to {r['contractor']}", "te": "కాంట్రాక్టు ఇచ్చారు"}, "source": NH}, {"date": iso(r["start"]), "type": "started", "text": {"en": "Start date", "te": "పని మొదలు తేదీ"}, "source": NH}]}
    place(e, f"nhai:{n}")
    add(e)

# 4. The state's own list ----------------------------------------------------------------------------------------------------------
DEPT = {"Industries": "industry", "NREDCAP": "energy", "Tourism": "tourism", "IT & Electronics": "it", "Food Processing": "industry", "APCRDA": "city", "MAUD": "city", "Health, Medical & Family Welfare": "health", "Handlooms And Textiles": "industry",
        "EDB": "other", "Higher Education": "education", "Mines And Geology": "industry", "I&I - APMB": "port", "I&I - APADCL": "airport"}
WORD = {"grounded": ("The state's report counts this project as \"grounded\". In that report the word also covers projects that are only ready for works, so it does not say what has been built.",
                     "ప్రభుత్వ నివేదిక దీన్ని \"గ్రౌండెడ్\"గా లెక్కించింది. ఆ నివేదికలో పనులకు సిద్ధంగా మాత్రమే ఉన్న ప్రాజెక్టులను కూడా అలాగే అంటారు; అందుకే ఎంత నిర్మించారో ఈ మాట చెప్పదు."),
        "converted": ("The state's report counts this project as \"converted\", but not as \"grounded\". It does not explain the word further.", "ప్రభుత్వ నివేదిక దీన్ని \"కన్వర్టెడ్\"గా లెక్కించింది, కానీ \"గ్రౌండెడ్\"గా కాదు. ఆ మాటకు అంతకంటే వివరణ ఇవ్వలేదు."),
        "open": ("The state's report lists this as an investment intent that is still \"to be converted\".", 'ప్రభుత్వ నివేదిక దీన్ని ఇంకా "కన్వర్ట్ కావాల్సిన" పెట్టుబడి ఉద్దేశంగా చూపుతోంది.')}
STATE_FLAG = {"Arcelor Mittal Nippon Steel India Ltd.": "ArcelorMittal Nippon Steel plant", "Bharat Petroleum Corporation Ltd. (BPCL)": "BPCL refinery and petrochemicals", "JSW AP Steel Ltd.": "JSW steel plant", "Raiden Infotech India Pvt. Ltd.": None, "LG Electronics Pvt. Ltd": "LG Electronics plant",
              "Reliance Industries Ltd.": None, "Renew AP Green Data Center Pvt. Ltd.": "ReNew green data centre", "Data Centre Holdings India LLP": None, "Sify Infinit Spaces Ltd.": "Sify data centre", "Satyavedu Reserve Infracity Pvt. Ltd. (Sricity) Phase-2": "Sri City, phase 2", "Indosol Solar Pvt. Ltd. (ISPL)": "Indosol solar plant",
              "AM Green Metals and Materials Pvt. Ltd.": None, "GMR-VIAL Aviation Hub": "GMR aviation hub"}
listed = []
for r in data("state.json"):
    if r["name"].startswith("Adani Wilmar") and r["crore"] == 578.07:
        continue  # same investment as AWL Agri Business (578.0), the new name of that company
    name = clean(r["name"]).lstrip("*").strip()
    title = STATE_FLAG.get(name) or re.sub(r"^M/s\.? ", "", re.sub(r"[,.]?\s*(Pvt\. Ltd\.?|Pte\.? Ltd\.?|Ltd\.?|LLP)(?=$| \()", "", name)).strip(" ,.")
    kind = DEPT[r["dept"]]
    if kind == "it" and re.search(r"data ?cent(er|re)", name + " " + title, re.I):
        kind = "datacentre"
    if kind == "it" and r["district"] not in ("Visakhapatnam", "Guntur"):
        kind = "industry"
    d = CODE.get(r["district"])
    en, te = WORD[r["word"]]
    e = {"id": "p:" + re.sub("[^a-z0-9]+", "-", title.lower()).strip("-")[:48].strip("-"), "name": {"en": title}, "official_name": name, "kind": kind, "district": d, "at": None, "position": "district", "status": "announced", "status_as_of": "2026-11",
         "money": [{"crore": r["crore"], "what": "announced", "as_of": "2026-11", "source": ST}] if r["crore"] else [], "jobs": [{"value": r["jobs"], "what": "announced", "as_of": "2026-11", "source": ST}] if r["jobs"] else [], "timeline": [],
         "today": {"en": en, "te": te}, "facts": [{"key": "state_word", "value": r["word"] if r["word"] != "open" else "to be converted", "unit": "", "as_of": "2026-11", "kind": "official", "source": ST},
                                                 {"key": "department", "value": r["dept"], "unit": "", "as_of": "2026-11", "kind": "official", "source": ST}],
         "confidence": "medium", "updated": TODAY, "sec": "list", "word": r["word"], "page": r["page"]}
    if r["district"] == "Multi District":
        e["facts"].append({"key": "area", "value": "several districts", "unit": "", "as_of": "2026-11", "kind": "official", "source": ST})
    for k in POS:
        if k.startswith("state:") and k[6:] in name:
            place(e, k)
    if name in STATE_FLAG and (r["crore"] or 0) > 1000:
        e["flag"] = True
    listed.append(e)
ids.assign(listed)
items += listed

def plug(name, *args):
    """Other modules may update or append entries: opened.apply(items, api), telugu.apply(items). A missing module is fine, a broken one stops the build."""
    try:
        module = importlib.import_module(name)
    except ModuleNotFoundError as x:
        if x.name != name:
            raise
        return print("no", name + ".py")
    module.apply(items, *args)


def wrong_district(items, tolerance=0.015):
    """Exact pins more than about 1.5 km outside all districts that the entry names. The tolerance is for harbours in the sea and for works on the river that is the border."""
    from shapely.geometry import Point, shape
    area = {f["properties"]["id"]: shape(f["geometry"]) for f in json.loads((ROOT / "out/units/districts.geojson").read_text("utf-8"))["features"]}
    named = lambda e: [d for d in [e.get("district"), *(e.get("districts") or [])] if d in area]  # noqa: E731
    return [e["id"] for e in items if e.get("at") and e.get("position") == "exact" and named(e) and min(area[d].distance(Point(e["at"])) for d in named(e)) > tolerance]


if __name__ == "__main__":
    plug("opened", sys.modules[__name__])
    plug("sites")  # where each project stands (data/sites.json, data/line_marks.json)
    own.rename(items)
    plug("telugu")
    print("Telugu lines", lines.fill(items))
    ids.settle(items)
    derive.tell_apart(items)
    telugu.words(items)
    derive.run(items, importlib.import_module("opened").who)
    own.clearer(items)
    telugu.finish(items)
    # The middle of a town of several hundred square kilometres says nothing about the place of a work: then only the district is named.
    wide = {tuple(t["centre"]) for t in json.loads((ROOT / "out/units/towns.json").read_text("utf-8"))["units"] if t.get("centre") and (t.get("area_km2") or 0) > 300}
    for e in items:
        if e.get("at") and e.get("pin") and tuple(e["at"]) in wide:
            e.update(at=None, position="district", pin=None, pin_source=None)
    # Write ----------------------------------------------------------------------------------------------------------------------------
    outside = wrong_district(items)
    if outside:
        sys.exit("an exact pin lies in another district than the entry names: " + ", ".join(outside))
    bad = [1 for e in items if not rules.ok(" ".join([*e["name"].values(), e.get("official_name", ""), *e.get("also", [])]))]
    if bad:
        sys.exit(f"{len(bad)} names match the no-label rules")  # never print them
    lost = ids.missing(items)
    if lost:
        print("entries of an earlier build that are gone now:", lost)

    india, unknown = [], set()
    for r in data("mospi_india.json"):
        names = [x.strip() for x in re.sub(r"^Multi-States \(|\)$", "", r["state"]).split(",")]
        unknown |= {n for n in names if n not in STATE and n not in ("PAN India", "Offshore")}
        kind = SECTOR.get(r["sector"]) or "other"
        first, target, open_ = r["doc"], r["doc_revised"] or r["doc"], r["percent"] < 100
        name = clean(r["name"])
        row = {"id": f"p:in-{r['code']}", "name": {"en": name if len(name) < 150 else name[:147].rsplit(" ", 1)[0] + " …"}, "kind": kind, "status": "construction" if r["percent"] > 0 else "preparation", "at": None, "position": "district", "district": None,
               "states": [f"s:{STATE[n]}" for n in names if n in STATE], "percent": r["percent"], "crore": r["cost_revised"] or r["cost"], "target": target, "late_months": late(first, target, LAST, open_), "passed": derive.passed(target, open_, LAST) or None, "confidence": "high"}
        if rules.ok(name, r["sector"]):
            india.append({k: v for k, v in row.items() if v is not None or k in ("at", "district")})
    print("india", len(india), "| states not understood", unknown)
    derive.write(items, india, ROOT, CODE)
    ids.save()
