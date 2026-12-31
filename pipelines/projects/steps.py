"""What papers plan for a coming year, for the time bar of the app: out/projects/steps.json.

python pipelines/projects/steps.py [AS_OF, for example 2026-12-31]

A row = one dated plan: {id, at, pos, kind, by, state, text, source, shape?, height_m?, design?}
  by      year or month or day by which the paper wants it (a year alone = its end)
  state   what is to be there: open (it works), phase (a part of it), finished (the works are complete)
  at      place of the pin, null if only the district is known: such a row stands in lists, never on the map
  pos     exact | approximate (the place the paper names, not the site) | district
  shape   only an outline or alignment that a paper gives; design = source of a design, height_m = height in that design. Without shape and design and height no body is drawn.
Sources of the rows: the field `steps` of the items, the target date of the items, and the later stages named in the text `future` (table OWN, read one by one).
A date that has passed is no plan, stopped and cancelled projects have none, and a lapsed date is never moved on to a later year.
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

from shapely.geometry import mapping, shape

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
import rules  # noqa: E402
from pipelines.common.no_label import NoLabel  # noqa: E402

OUT = HERE.parents[1] / "out/projects"
YEARS = [2027, 2030, 2035, 2047]
STATES = {"open", "phase", "finished"}
MONTHS = "January February March April May June July August September October November December".split()
MONTHS_TE = "జనవరి ఫిబ్రవరి మార్చి ఏప్రిల్ మే జూన్ జూలై ఆగస్టు సెప్టెంబర్ అక్టోబర్ నవంబర్ డిసెంబర్".split()

# Meaning of the target date, and later stages, as the texts `future` and `today` of the items say it. {id: [(by, state, English, Telugu), ...]}; the source is that of the target or of `future`.
COLLEGE = [("2027", "open", "First students in the 2027-28 academic year, by the cabinet plan of September 2025.", "2025 సెప్టెంబర్ క్యాబినెట్ ప్రణాళిక ప్రకారం 2027-28 విద్యా సంవత్సరంలో తొలి ప్రవేశాలు.")]
OWN = {
    **{f"{x}-medical-college": COLLEGE for x in ("adoni", "amalapuram", "bapatla", "madanapalle", "markapuram", "narsipatnam", "palakollu", "parvathipuram", "penukonda", "pulivendula")},
    "am-green-ammonia-india": [("2030", "finished", "Full output.", "పూర్తి స్థాయి ఉత్పత్తి.")],
    "amaravati-assembly": [("2028-08", "finished", "The Assembly building is to be finished.", "అసెంబ్లీ భవనం పూర్తి కావాలి.")],
    "amaravati-capital-city": [("2028-08", "phase", "All buildings and infrastructure under way are to be finished.", "ఇప్పుడు జరుగుతున్న భవనాలు, మౌలిక వసతుల పనులన్నీ పూర్తి కావాలి.")],
    "amaravati-high-court": [("2028-08", "finished", "The High Court building is to be finished.", "హైకోర్టు భవనం పూర్తి కావాలి.")],
    "amaravati-legislators-officers-towers": [("2026-12-31", "finished", "The towers are to be finished.", "టవర్లు పూర్తి కావాలి.")],
    "amaravati-ministers-judges-bungalows": [("2027-03", "phase", "The bungalows of ministers and judges are to be finished.", "మంత్రులు, న్యాయమూర్తుల బంగ్లాలు పూర్తి కావాలి.")],
    "amaravati-secretariat-towers": [("2028-08", "finished", "The towers are to be finished.", "టవర్లు పూర్తి కావాలి.")],
    "ap-tidco-houses": [("2027-03-31", "finished", "All flats are to be finished and handed over.", "అన్ని ఫ్లాట్లు పూర్తిచేసి అప్పగించాలి.")],
    "arcelormittal-nippon-steel-plant": [("2029-03", "phase", "First stage: steelmaking is to start.", "తొలి దశ: ఉక్కు తయారీ మొదలు కావాలి.")],
    "bulk-drug-park": [("2027-03", "open", "The park is to start working.", "పార్కు పని మొదలుపెట్టాలి.")],
    "burripalem-3d-printed-houses": [("2027-04", "finished", "The houses are to be ready.", "ఇళ్లు సిద్ధం కావాలి.")],
    "cognizant-technology-solutions-india": [("2029", "phase", "First phase with 3,000 seats.", "3,000 సీట్లతో తొలి దశ."), ("2033", "finished", "All phases.", "అన్ని దశలు.")],
    "dalmia-cement-bharat-expansion-2": [("2027-12", "open", "The new unit is to start.", "కొత్త యూనిట్ మొదలు కావాలి.")],
    "data-centre-holdings-india": [("2036", "finished", "The last of five phases.", "ఐదు దశల్లో చివరిది.")],
    "digital-connexion-visakhapatnam": [("2030", "phase", "The company planned to invest until this year; no opening date is given.", "ఈ ఏడాది వరకు పెట్టుబడి ప్రణాళిక; ప్రారంభ తేదీ చెప్పలేదు.")],
    "edt-india-sri-city": [("2027-01", "open", "Commercial production is to begin.", "వాణిజ్య ఉత్పత్తి మొదలు కావాలి."), ("2027-07", "phase", "Mass production is to begin.", "భారీ స్థాయి ఉత్పత్తి మొదలు కావాలి.")],
    "evren-hybrid-kurnool-anantapur": [("2028-03", "phase", "The solar part is to start, about this month.", "సుమారు ఈ నెలలో సౌర విద్యుత్ భాగం మొదలు కావాలి.")],
    "handri-neeva-2": [("2027-07", "phase", "The remaining works of the second phase are to be finished.", "రెండో దశలో మిగిలిన పనులు పూర్తి కావాలి.")],
    "ibm-quantum-computer-amaravati": [("2027-02-03", "open", "The machine is to be opened.", "కంప్యూటర్‌ను ప్రారంభించాలి.")],
    "iit-tirupati": [("2029", "phase", "Second phase: 2,685 students by 2028-29.", "రెండో దశ: 2028-29 నాటికి 2,685 మంది విద్యార్థులు.")],
    "jal-jeevan-mission-2-ap": [("2028-10", "finished", "Every rural home is to have a tap with safe water.", "ప్రతి గ్రామీణ ఇంటికీ సురక్షిత నీటి కుళాయి ఉండాలి.")],
    "jsw-steel-plant": [("2028-03", "open", "Commercial production is to start, first phase.", "తొలి దశ: వాణిజ్య ఉత్పత్తి మొదలు కావాలి.")],
    "kakinada-gateway-port": [("2028-09", "finished", "To be finished and working. The Chief Minister named September 2027.", "పూర్తయి పనిచేయాలి. ముఖ్యమంత్రి చెప్పిన గడువు సెప్టెంబర్ 2027.")],
    "kia-second-plant": [("2030", "open", "Production is to begin early in the year.", "ఏడాది ఆరంభంలో ఉత్పత్తి మొదలు కావాలి.")],
    "kondaveeti-vagu-flood-works": [("2028-02", "phase", "The second pumping station is to start.", "రెండో పంపింగ్ స్టేషన్ మొదలు కావాలి.")],
    "lg-electronics-plant": [("2026-12", "open", "First production is to begin.", "తొలి ఉత్పత్తి మొదలు కావాలి."), ("2030-03", "finished", "The whole site is to be finished in the financial year 2029-30.", "2029-30 ఆర్థిక సంవత్సరంలో మొత్తం ప్లాంటు పూర్తి కావాలి.")],
    "machilipatnam-port": [("2027-10", "finished", "The port is to be finished.", "పోర్టు పూర్తి కావాలి.")],
    "mulapeta-port": [("2027-08", "finished", "The port is to be finished.", "పోర్టు పూర్తి కావాలి.")],
    "ntpc-green-hydrogen-hub-pudimadaka": [("2032", "finished", "The whole hub is to be finished.", "మొత్తం హబ్ పూర్తి కావాలి.")],
    "polavaram-left-main-canal": [("2027-03", "finished", "The canal is to be finished.", "కాలువ పూర్తి కావాలి.")],
    "premier-energies-naidupeta": [("2027-12", "phase", "First half of the plant for ingots and wafers.", "ఇంగాట్లు, వేఫర్ల ప్లాంటులో మొదటి సగం."), ("2028", "phase", "Second half of that plant.", "ఆ ప్లాంటులో రెండో సగం.")],
    "quantum-valley-towers-amaravati": [("2028-09", "finished", "The two towers are to be finished.", "రెండు టవర్లు పూర్తి కావాలి.")],
    "raiden-infotech-india": [("2028-07", "phase", "First computing clusters and a sea-cable station.", "తొలి కంప్యూటింగ్ క్లస్టర్లు, సముద్ర కేబుల్ కేంద్రం.")],
    "ramayapatnam-port": [("2027-04", "finished", "The works are to be finished.", "పనులు పూర్తి కావాలి."), ("2029-03", "open", "Commercial working expected in the financial year 2028-29.", "2028-29 ఆర్థిక సంవత్సరంలో వాణిజ్య కార్యకలాపాలు మొదలవుతాయని అంచనా.")],
    "reliance-industries": [("2028-10", "phase", "The first 500 MW.", "తొలి 500 మెగావాట్లు."), ("2030", "phase", "The second large phase.", "రెండో పెద్ద దశ.")],
    "royal-enfield": [("2029", "phase", "First phase.", "తొలి దశ."), ("2032", "phase", "Second phase.", "రెండో దశ.")],
    "shree-cement": [("2030-04", "phase", "First phase.", "తొలి దశ."), ("2033-04", "phase", "Second phase.", "రెండో దశ.")],
    "sri-city": [("2029", "phase", "The operator aims for 500 companies and 1,50,000 direct jobs.", "500 కంపెనీలు, 1.5 లక్షల ప్రత్యక్ష ఉద్యోగాలు నిర్వాహకుల లక్ష్యం.")],
    "steel-exchange-india": [("2028-03", "phase", "First stage of production.", "ఉత్పత్తి తొలి దశ."), ("2029-03", "phase", "Second stage of production.", "ఉత్పత్తి రెండో దశ."), ("2031-03", "phase", "Third stage of production.", "ఉత్పత్తి మూడో దశ.")],
    "syrma-sgs-technology": [("2027-04", "open", "Commercial production is to begin.", "వాణిజ్య ఉత్పత్తి మొదలు కావాలి.")],
    "tata-consultancy-services-2": [("2027-12", "open", "The permanent campus is to be fully in use.", "శాశ్వత ప్రాంగణం పూర్తిగా వినియోగంలోకి రావాలి.")],
    "vamsadhara-stage-2": [("2027-07", "phase", "This phase is to be finished.", "ఈ దశ పూర్తి కావాలి.")],
    "vedavathi-lift": [("2028-06", "finished", "The lift scheme is to be finished.", "ఎత్తిపోతల పథకం పూర్తి కావాలి.")],
    "veligonda": [("2027-07", "phase", "The remaining works of the first phase are to be finished.", "మొదటి దశలో మిగిలిన పనులు పూర్తి కావాలి."), ("2028", "phase", "The second phase is to be finished.", "రెండో దశ పూర్తి కావాలి.")],
    "visakhapatnam-railway-station": [("2028", "finished", "The station with 14 platforms is to be finished.", "14 ప్లాట్‌ఫారాలతో స్టేషన్ పూర్తి కావాలి.")],
    "websol-naidupeta-solar-factory": [("2027-07", "phase", "First phase of production.", "ఉత్పత్తి తొలి దశ."), ("2028-07", "phase", "Second phase of production.", "ఉత్పత్తి రెండో దశ.")],
    "adani-titanium-srikakulam": [("2032", "finished", "The complex is to be complete.", "సముదాయం పూర్తి కావాలి.")],
    "advanced-system-in-package-technologies": [("2027-12", "open", "Volume production is to begin.", "భారీ ఉత్పత్తి మొదలు కావాలి.")],
    "aig-hospitals": [("2028-10", "phase", "The first 650 beds are to open.", "తొలి 650 పడకలు ప్రారంభం కావాలి.")],
    "amaravati-flood-reservoirs": [("2027-03", "phase", "The Neerukonda reservoir is to be finished.", "నీరుకొండ జలాశయం పూర్తి కావాలి.")],
    "amaravati-ngo-towers": [("2028-08", "finished", "The towers are to be finished; the date is the one for all capital buildings.", "టవర్లు పూర్తి కావాలి; ఇది రాజధాని భవనాలన్నిటికీ చెప్పిన గడువు.")],
    "amaravati-trunk-roads-layouts": [("2028-08", "finished", "Trunk roads and layouts are to be finished.", "ప్రధాన రహదారులు, లేఅవుట్లు పూర్తి కావాలి.")],
    "atc-tires-atchutapuram": [("2029-03", "open", "The new production is to begin.", "కొత్త ఉత్పత్తి మొదలు కావాలి.")],
    "basavatarakam-cancer-hospital-amaravati": [("2028", "phase", "The first phase of the hospital is to be ready.", "ఆసుపత్రి మొదటి దశ సిద్ధం కావాలి.")],
    "bits-pilani-amaravati": [("2027", "phase", "The first students are to be admitted.", "తొలి విద్యార్థుల ప్రవేశాలు జరగాలి.")],
    "carbon-cosmo-advanced": [("2028-06", "open", "First production is to begin.", "తొలి ఉత్పత్తి మొదలు కావాలి."), ("2031", "finished", "Full operation.", "పూర్తి స్థాయి ఉత్పత్తి.")],
    "carrier-air-conditioning-and-refrigeration": [("2027-12", "open", "Production is to begin.", "ఉత్పత్తి మొదలు కావాలి.")],
    "chintalapudi-lift": [("2027-07", "finished", "The scheme is to be finished.", "పథకం పూర్తి కావాలి.")],
    "chitravathi-pumped-storage-adani": [("2027-02", "open", "The plant is to start working.", "ప్లాంటు పని మొదలుపెట్టాలి.")],
    "eastman-exports-tenebanda": [("2027-04", "phase", "The first phase is to be ready.", "మొదటి దశ సిద్ధం కావాలి.")],
    "farm-solar-plants-markapuram-kusum": [("2027-02", "finished", "The other 16 solar plants are to be ready.", "మిగిలిన 16 సోలార్ ప్లాంట్లు సిద్ధం కావాలి.")],
    "gandikota-pumped-storage-adani-1000mw": [("2029-03", "open", "The plant is to start working.", "ప్లాంటు పని మొదలుపెట్టాలి.")],
    "godavari-pushkaralu-2027": [("2027-03", "finished", "The works for the river festival are to be finished.", "పుష్కరాల పనులు పూర్తి కావాలి.")],
    "green-energy-corridor-3-andhra-pradesh": [("2030-03", "phase", "The first part of the lines is expected in the financial year 2029-30.", "2029-30 ఆర్థిక సంవత్సరంలో లైన్లలో మొదటి భాగం సిద్ధమవుతుందని అంచనా.")],
    "gummidipundi-gudur-third-fourth-line": [("2031-03", "finished", "The third and fourth lines are to be finished in the financial year 2030-31.", "2030-31 ఆర్థిక సంవత్సరంలో మూడో, నాలుగో లైన్లు పూర్తి కావాలి.")],
    "mdk-sustech-naidupeta": [("2028-12", "phase", "The first phase is to start.", "మొదటి దశ మొదలు కావాలి."), ("2030-04", "phase", "The second phase is to start.", "రెండో దశ మొదలు కావాలి.")],
    "nan-magnetech": [("2028-03", "open", "Production is to begin.", "ఉత్పత్తి మొదలు కావాలి.")],
    "nan-silox-greenmet": [("2027", "open", "The recycling units are to start.", "రీసైక్లింగ్ యూనిట్లు మొదలు కావాలి.")],
    "nidadavolu-duvvada-third-fourth-line": [("2031-03", "finished", "The third and fourth lines are to be finished in the financial year 2030-31.", "2030-31 ఆర్థిక సంవత్సరంలో మూడో, నాలుగో లైన్లు పూర్తి కావాలి.")],
    "polavaram-hydro": [("2027-06", "phase", "Six of the twelve units are to be ready before the river festival.", "పుష్కరాలకు ముందే పన్నెండులో ఆరు యూనిట్లు సిద్ధం కావాలి."), ("2028-01", "finished", "The whole power station is to be ready.", "మొత్తం విద్యుత్ కేంద్రం సిద్ధం కావాలి.")],
    "rajamahendravaram-pushkaralu-city-works": [("2027-03-31", "finished", "The city works are to be finished.", "నగరంలో పనులు పూర్తి కావాలి.")],
    "renew-photovoltaics": [("2028-04", "open", "The factory is to be ready, 24 months after the foundation stone.", "శంకుస్థాపన జరిగిన 24 నెలలకు ఫ్యాక్టరీ సిద్ధం కావాలి.")],
    "rs-museum-rajamahendravaram": [("2027-06-26", "open", "The renewed museum is to open before the river festival.", "పుష్కరాలకు ముందే ఆధునికీకరించిన మ్యూజియం ప్రారంభం కావాలి.")],
    "saint-gobain-glass-atchutapuram": [("2029-10", "open", "Production is to begin.", "ఉత్పత్తి మొదలు కావాలి.")],
    "shyam-sel-power-sspl": [("2030-03", "phase", "The rolling mill is to run in the financial year 2029-30.", "2029-30 ఆర్థిక సంవత్సరంలో రోలింగ్ మిల్లు పనిచేయాలి.")],
    "srikakulam-airport": [("2030", "phase", "The first phase of the airport is to be finished.", "విమానాశ్రయం మొదటి దశ పూర్తి కావాలి.")],
    "upper-sileru-psp": [("2029-02", "open", "The plant is to start working.", "ప్లాంటు పని మొదలుపెట్టాలి.")],
}
# Alignments and outlines that an official layer gives: {id: (file in out/projects/capital, English name of the feature, tolerance)}
SHAPES = {"amaravati-railway": ("lines", "Railway line to Amaravati, planned line", 0.0004)}
DONE = re.compile(r"^(to be finished|the (works|whole|[a-z]+( [a-z]+)?) (is|are) to (end|be finished|be ready|be complete))", re.I)
OPEN = re.compile(r"\b(open|opens|opened|start|begin|begins|production|admission|commercial operation|in use)\b", re.I)
PART = re.compile(r"\b(phase|stage|first part|together|another|second)\b", re.I)
NAMED = re.compile(r"(?<!report of )\b(" + "|".join(MONTHS) + r") (20\d\d)\b")


def last_month(by: str) -> str:
    return by[:7] if len(by) > 4 else f"{by}-12"


def due_words(source: str) -> dict:
    """For a date that is only a figure in a list of works. The month is named where the source is a monthly report."""
    if not source.startswith("src:mospi-20"):
        return {"en": "The works are to be finished, by the paper named here.", "te": "ఇక్కడ చెప్పిన పత్రం ప్రకారం పనులు పూర్తి కావాలి."}
    y, m = source[10:14], int(source[15:17])
    return {"en": f"The works are to be finished, by the central report of {MONTHS[m - 1]} {y}.", "te": f"{MONTHS_TE[m - 1]} {y} కేంద్ర నివేదిక ప్రకారం పనులు పూర్తి కావాలి."}


def guess(text: str) -> str:
    """What the sentence promises. In doubt only a part: a whole that nobody promised must not appear."""
    return "phase" if PART.search(text) else "finished" if DONE.search(text) else "open" if OPEN.search(text) else "phase"


def sharp(by: str, text: str) -> str:
    """A reader may give only the year of the time bar (2030) while the sentence names the month (October 2028): the month counts."""
    named = [f"{y}-{MONTHS.index(m) + 1:02d}" for m, y in NAMED.findall(text)]
    named = [d for d in named if d[:4] <= by]
    return max(named) if len(by) == 4 and named else by


def plans(item: dict, today: str) -> list[dict]:
    """The dated plans of one item, earliest first. Later papers (`steps`) win over the older table and the target of the same date."""
    if item["status"] in ("stalled", "cancelled") or item.get("completed"):
        return []
    rows: dict[str, dict] = {}
    target, slug = item.get("target"), item["id"][2:]
    future_source = (item.get("future") or {}).get("source")
    if target and item["status"] != "operating":
        rows[target["date"]] = {"by": target["date"], "state": "finished", "text": due_words(target["source"]), "source": target["source"]}
    for by, state, en, te in OWN.get(slug, []):
        if target and target["date"] == by:
            rows[by] = {"by": by, "state": state, "text": {"en": en, "te": te}, "source": target["source"]}
        elif future_source and (by[:4] in item["future"]["en"] or f"{int(by[:4]) - 1}-{by[2:4]}" in item["future"]["en"]):      # the text may have been renewed since: then the table no longer speaks
            rows[by] = {"by": by, "state": state, "text": {"en": en, "te": te}, "source": future_source}
    for s in item.get("steps") or []:
        if s.get("kind", "planned") != "planned" or not s.get("source") or not s.get("by"):
            continue
        by = sharp(str(s["by"]), s["text"]["en"])
        rows[by] = {"by": by, "state": s["state"] if s.get("state") in STATES else guess(s["text"]["en"]), "text": {k: v for k, v in s["text"].items() if v}, "source": s["source"]}
    return sorted((r for r in rows.values() if last_month(r["by"]) >= today[:7]), key=lambda r: last_month(r["by"]))


def outline(slug: str) -> dict | None:
    if slug not in SHAPES:
        return None
    name, en, tol = SHAPES[slug]
    found = next(f for f in json.loads((OUT / f"capital/{name}.geojson").read_text("utf-8"))["features"] if f["properties"]["en"] == en)
    m = json.loads(json.dumps(mapping(shape(found["geometry"]).simplify(tol))))
    cut = lambda c: [cut(x) for x in c] if isinstance(c[0], list) else [round(c[0], 5), round(c[1], 5)]  # noqa: E731
    return {"type": m["type"], "coordinates": cut(m["coordinates"])}


def main(today: str) -> None:
    names, rows = NoLabel(), []
    listed = {r["id"] for r in json.loads((OUT / "index.json").read_text("utf-8"))}
    for p in sorted((OUT / "item").glob("*.json")):
        item = json.loads(p.read_text("utf-8"))
        if item["id"] not in listed:
            continue
        form = outline(item["id"][2:])
        for plan in plans(item, today):
            if not all(rules.ok(t) and names.name_ok(t) for t in plan["text"].values()):
                continue
            rows.append({"id": item["id"], "at": item.get("at"), "pos": item["position"], "kind": item["kind"], **plan, **({"shape": form} if form else {})})
            form = None      # once is enough
    body = {"as_of": today, "years": YEARS, "rows": rows}
    (OUT / "steps.json").write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":")), "utf-8")
    bodies = sum(1 for r in rows if r.get("shape") and r.get("design") and r.get("height_m"))
    print(len(rows), "dated plans of", len({r["id"] for r in rows}), "projects;", {y: sum(int(r["by"][:4]) <= y for r in rows) for y in YEARS}, "bodies with a design:", bodies, (OUT / "steps.json").stat().st_size, "bytes")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat())
