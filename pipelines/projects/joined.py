"""Our decisions about the entries read in India on 31 December 2026 (data/opened_2026-12-31.json, plots_2026-12-31.json). opened.py uses them.

JOIN: the page speaks of a work we have under another name. "all" = it renews that entry, "part" = only its figures and dates are added (a piece of a larger work).
Kept apart on purpose: the tyre factory's enlargement of November 2026 (1,047 crore) and the older row of the same company in the state's list (1,779 crore); highway 65 east of Vijayawada and the
six lanes to Hyderabad; the first Gandikota plant (1,000 MW) and Gandikota-2; the Tata Power project at Kanekallu and Pattikonda and three rows of the state's list, because no page says which of them it is.
"""
import re

JOIN = {
    "nandyal-gazulapalli-double-line": ("guntakal-guntur-doubling", "part"),  # 15 of the 401 km
    "vizag-tidco-atchannaidu-lova": ("ap-tidco-houses", "part"),  # one of the sites
    "amaravati-quantum-valley": ("quantum-valley-towers-amaravati", "part"),  # the entry is the two towers, the page speaks of the whole valley
    "high-speed-rail-hyderabad-chennai-bengaluru": ("hyderabad-amaravati-chennai-high-speed-rail hyderabad-bengaluru-high-speed-rail", "all"),
    "reliance-beverage-orvakal": ("reliance-consumer-products-2", "all"),  # the drinks factory opened on 21 November 2026
    "dixon-tirupati-further-factory": ("dixon-technologies-india", "all"),  # 700 crore, Tirupati
    "skicorp-footwear-annamayya": ("skicorp", "all"),
    "shyam-metalics-nellore": ("shyam-sel-power-sspl", "all"),  # 3,678 crore, Nellore: a company of the same group
    "renew-ingot-wafer-factory-anakapalli": ("renew-photovoltaics", "all"),  # the group's solar factory in Anakapalli
}
LEFT_OUT = {  # festivals are no works: a "stage" and a "finishing date" would be wrong; and a device shown at an event, told in the Quantum Valley entry
    "araku-utsav-2027", "atreyapuram-boat-festival-2027", "flamingo-festival-2027", "gandikota-utsav-2027", "visakha-utsav-2027", "srishti-10-qubit-processor-amaravati"}
KEEP = {  # what the second reader doubted, or what would replace a fuller finding of ours by the silence of another page
    "amaravati-legislators-officers-towers": {"status"}, "chintalapudi-lift": {"status"}, "jai-raj-ispat-orvakal": {"status"}, "kotipalli-narsapur-railway-line": {"status"},
    "kadapa-airport-terminal": {"status"}, "rajahmundry-airport-terminal": {"status"}, "vijayawada-airport-terminal": {"status"},
    "amaravati-central-government-buildings": {"status", "today", "future"},  # tender papers were being prepared in June 2026; the page of December only repeats the approval
    "rushikonda-palace": {"target"},  # the day by which an operator is chosen, not the end of works
}
DISTRICTS_OF = {"ap-critical-care-blocks": [f"d:{c}" for c in (504, 515, 519, 520, 517, 744, 505, 511, 754, 749)], "dugarajapatnam-shipbuilding-cluster": ["d:752"]}

# The sum that stands for the whole work: (crore, what it is). Everything else stays a figure with its own words.
# Kuppam airport keeps the 734 crore of its first phase: 1,142.10 crore is both phases, not a higher price.
RAIL = [("arakkonam-renigunta-third-fourth-line", 1936), ("ballari-guntakal-third-fourth-line", 1264), ("gummidipundi-gudur-third-fourth-line", 2229)]
MONEY = {k: [(v, "sanctioned")] for k, v in RAIL} | {
    "srikakulam-airport-palasa": [(750.52, "estimate")], "amaravati-krishna-iconic-bridge": [(2500, "estimate")], "ntr-statue-neerukonda": [(1750, "estimate")],
    "renew-vyomam-hybrid-nandyal-anantapur": [(1076, "announced")], "action-tesa-rambilli": [(1234, "announced")], "kia-second-plant": [(19000, "announced")], "reliance-consumer-orvakal": [(2233.02, "announced")],
    "nan-silox-naidupeta": [(3200, "announced")], "amns-steel-rajayyapeta": [(147162, "announced")],
    "chintalapudi-lift": [(8051.88, "sanctioned")], "juvvaladinne-fishing-harbour": [(288.8, "estimate")], "farm-solar-plants-markapuram-kusum": [(284, "estimate")],
    "nielit-quantum-ai-campus-nidamarru": [(730.7, "sanctioned")], "green-energy-corridor-3-andhra-pradesh": [(27370, "estimate")], "reliance-beverage-orvakal": [(2606, "announced")],
    "renew-ingot-wafer-factory-anakapalli": [(4200, "announced")], "amc-biomedical-research-centre": [(20, "estimate")]}
NO_MONEY = {"visakhapatnam-port", "amaravati-trunk-roads-layouts", "amaravati-flood-reservoirs", "ap-critical-care-blocks", "amaravati-international-airport", "simhadri-floating-solar-ntpc"}  # a part, or money already spent
REPLACE = {("shree-cement-anakapalli", "cost"), ("kazipet-vijayawada-third-line", "cost"), ("bits-pilani-amaravati", "area")}  # the newer figure of the same thing

HSR = {"today_en": "The Union budget 2026-27 named this line. The railway ministry said on 30 December 2026 that updating of costs, fixing of the route and land surveys have begun; nothing is sanctioned yet."}
EDIT = {
    "godavari-pushkaralu-2027": {"kind": "tourism"}, "rs-museum-rajamahendravaram": {"kind": "tourism"}, "guntur-regional-library": {"kind": "education"},  # the contract has no kind for culture
    "gummidipundi-gudur-third-fourth-line": {"future_en": "The railway ministry's answer of 30 December 2026 gives no date; the approval of August 2026 was reported with 2030-31 for completion.",
        "target": {"date": "2031-03", "first_target": "2031-03", "source_url": "https://www.deccanchronicle.com/southern-states/andhra-pradesh/cabinet-approves-four-multitracking-projects-worth-rs-9450-cr-across-eight-districts-1980479"}},
    "high-speed-rail-hyderabad-chennai-bengaluru": HSR,
    "veligonda-project": {"today_en": "The first phase was opened on 31 August 2026, and Krishna water reached the Nallamala Sagar reservoir through the tunnels. In December 2026 some works of the first phase were still to be done.",
                          "future_en": "The Chief Minister's review of 8 December 2026 set July 2027 for the remaining works of the first phase. At the opening in August 2026 he said that the second phase will be finished by 2028."},
    "google-ai-hub-visakhapatnam": {"today_en": "Three data centre campuses are planned at Tarluvada, Adavivaram and Rambilli; ground was broken on 28 April 2026. On 21 December 2026 the High Court declined an urgent hearing of the petition against the project. The National Green Tribunal is looking at the environmental clearance of the campus at Adavivaram and Mudasarlova."},
    "ntpc-green-hydrogen-hub-pudimadaka": {"future_en": "The planned investment is 1.85 lakh crore rupees. An October 2026 report names 2032 for completing the whole hub; the minister gave no new date in December 2026."},
    "kia-second-plant": {"future_en": "The factory is to add 200,000 vehicles a year; with the existing one Kia could then build more than 600,000 a year. Production was announced for early 2030."},
    "rushikonda-palace": {"steps": [{"by": "2027-04", "text_en": "A private operator for the hotel project is to be chosen.", "source_url": "https://www.ap7am.com/en/142331/andhra-opens-rushikonda-palace-for-visitors-ahead-of-turning-it-into-hospitality-project"}]},
}

# Answers in Parliament: what they say about single projects of ours. Railway ministry, 30 December 2026: line in the answer -> entry.
LINES = {"Rajahmundry-Visakhapatnam": "nidadavolu-duvvada-third-fourth-line", "Vizianagaram-Titlagarh": "vizianagaram-titlagarh-third-line", "Vijayawada-Gudur": "vijayawada-gudur-third-line", "Guntakal-Guntur": "guntakal-guntur-doubling",
         "Mudkhed-Medchal": "akola-dhone-doubling", "Rayadurg-Tumkur": "rayadurg-tumakuru-line", "Malkangiri-Bhadrachalam": "malkangiri-pandurangapuram-line", "Kottavalasa-Koraput": "kottavalasa-koraput-doubling",
         "Guntur-Bibinagar": "guntur-bibinagar-doubling", "Kotipalli-Narsapur": "kotipalli-narsapur-line", "Errupalem-Amaravati": "amaravati-railway", "Motumari-Vishnupuram": "motumari-vishnupuram-doubling",
         "Tirupati-Katpadi": "tirupati-katpadi-doubling", "Gudur-Renigunta": "gudur-renigunta-third-line", "Malugur-Palasamudram": "malugur-palasamudram-doubling"}
OTHERS = {  # (answer, key, value) -> entry, words
    ("answer-visakhapatnam-economic-region-2026-12", "length", 77): ("visakhapatnam-metro", "Planned length of phases 1 and 2 together, in an answer in the Lok Sabha."),
    ("answer-urban-houses-andhra-2026-08", "count", 61084): ("pmay-urban-2-ap", "Houses sanctioned under the second scheme by August 2026; the ministry calls 43,947 of them grounded."),
    ("answer-urban-houses-andhra-2026-08", "count", 1980): ("pmay-urban-2-ap", "Houses finished or handed over under the second scheme by August 2026."),
}


def answers(x):
    """Rows for our entries out of one answer in Parliament."""
    if x.get("type") != "answer":
        return []
    out = []
    for f in x["facts"]:
        name = next((k for k in LINES if f["text"].startswith(k)), None) if x["slug"] == "answer-railways-andhra-2026-12" and f["key"] == "cost" else None
        other = OTHERS.get((x["slug"], f["key"], f["value"]))
        if name:
            km = re.search(r"([\d,]+) km", f["text"])[1]
            entry, fact = LINES[name], {**f, "text": f"Cost in the railway ministry's answer in the Lok Sabha of 30 December 2026, for {km} km."}
        elif other:
            entry, fact = other[0], {**f, "text": other[1]}
        else:
            continue
        row = {"id": "p:" + entry, "slug": "", "type": "project", "strict": True, "sources": [s for s in x["sources"] if s["url"] == f["source_url"]], "facts": [fact]}
        if entry == "nidadavolu-duvvada-third-fourth-line":  # no other paper of ours tells the cost of the whole
            row["money"] = [{"crore": f["value"], "what": "sanctioned", "as_of": f["as_of"], "source_url": f["source_url"]}]
        out.append(row)
    return out
