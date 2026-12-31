"""Tables and outlines that everybody may take, made at the moment of publishing (see pages.yml).

    python pipelines/open/downloads.py --data out --out DIR [--now 2026-12-23T18:00:00Z]

Writes DIR/files/* and DIR/downloads.json (form: app/src/shell/pages/files.ts of the app).
A file is offered only if every source it is made from, also the ones in HIDDEN, has publish=data in sources.csv; otherwise it goes
into `refused` by itself. A row or cell with a source of its own is tested again.
"""
from __future__ import annotations
import argparse, csv, datetime, io, json, re, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import check_common as cc  # noqa: E402
from pipelines.common.no_label import CONTACT, NoLabel  # noqa: E402

ODBL = {"name": "ODbL 1.0", "url": "https://opendatacommons.org/licenses/odbl/1-0/", "share_alike": True}
CCBY = {"name": "CC BY 4.0", "url": "https://creativecommons.org/licenses/by/4.0/", "share_alike": False}
CC0 = {"name": "CC0 1.0", "url": "https://creativecommons.org/publicdomain/zero/1.0/", "share_alike": False}
# Telugu names of units come to a large part from OpenStreetMap (pipelines/base/units.py), so every file with them carries its licence too.
GODL_TE = {"name": "GODL-India (figures), ODbL 1.0 (Telugu names)", "url": "https://opendatacommons.org/licenses/odbl/1-0/", "share_alike": True}
CCBY_TE = {"name": "CC BY 4.0 (figures and areas), ODbL 1.0 (Telugu names)", "url": "https://opendatacommons.org/licenses/odbl/1-0/", "share_alike": True}
LGD_TE = {"name": "Government directory (codes, English names), ODbL 1.0 (Telugu names)", "url": "https://opendatacommons.org/licenses/odbl/1-0/", "share_alike": True}
C_LGD, C_OSM = "Local Government Directory, Ministry of Panchayati Raj", "© OpenStreetMap contributors"
C_CENSUS = "Census of India 2011, Registrar General of India"

# Inputs that the published file does not name as its source. Take an entry out only if the way the file is made has changed.
OUTLINES = "src:lgd-boundaries"
HIDDEN = {
    "population_by_year_districts.csv": [OUTLINES],       # pipelines/stats/people.py adds the cells up inside these outlines
    "population_by_year_mandals.csv": [OUTLINES],
    "buildings_by_year_districts.csv": [OUTLINES],        # pipelines/buildings/houses.py: the same
    "buildings_by_year_mandals.csv": [OUTLINES],
    "buildings_by_year_villages.csv": [OUTLINES],
    "distances_villages.csv": [OUTLINES],                 # pipelines/stats/near.py: many village centres are the middle of the outline
}
HIDDEN_METRICS = {"population_estimate": ["src:des-ddp-2025", OUTLINES]}      # WorldPop scaled to the projection of the state
# A district total with these words in its note holds mandals whose figure is only printed in the handbooks (pipelines/stats/build.py).
HIDDEN_NOTE = re.compile(r"^With the mandals")
WHY_OUTLINE = {"en": "Worked out with the outlines of mandals and villages. We show these outlines and name their source, but we have no permission for them yet. So we do not pass on what is made from them.",
               "te": "మండలాలు, గ్రామాల సరిహద్దులతో లెక్కించినది. ఈ సరిహద్దులను ఆధారం పేరుతో చూపిస్తున్నాం, కానీ వాటికి మాకు ఇంకా అనుమతి లేదు. అందుకే వాటితో తయారుచేసినదాన్ని ఇతరులకు ఇవ్వడం లేదు."}

NAMES = {"id": ("", "Code of the unit: letter and number of the Local Government Directory", "జిల్లా, మండలం, పట్టణం లేదా గ్రామం కోడ్: ఒక అక్షరం, Local Government Directory (LGD) సంఖ్య"),
         "name_en": ("", "Name in English", "ఇంగ్లీషు పేరు"), "name_te": ("", "Name in Telugu, empty if not known", "తెలుగు పేరు; తెలియకపోతే ఖాళీ"),
         "district_id": ("", "Code of the district", "జిల్లా కోడ్"), "district_en": ("", "District, in English", "జిల్లా (ఇంగ్లీషులో)"), "district_te": ("", "District, in Telugu", "జిల్లా (తెలుగులో)"),
         "mandal_id": ("", "Code of the mandal", "మండల కోడ్"), "mandal_en": ("", "Mandal, in English", "మండలం (ఇంగ్లీషులో)"), "mandal_te": ("", "Mandal, in Telugu", "మండలం (తెలుగులో)")}
END = {"kind": ("", "official, measured, reported, estimated (worked out by us) or planned. In tables of the census: counts are official, shares are worked out by us", "విలువ రకం: official = అధికారికం, measured = కొలిచినది, reported = తెలిపిన సమాచారం, estimated = మేము లెక్కించినది, planned = ప్రణాళిక. జనాభా లెక్కల పట్టికల్లో సంఖ్యలు అధికారికం, శాతాలు మేము లెక్కించినవి"), "as_of": ("", "Date of the data", "సమాచారం తేదీ"),
       "source": ("", "Source. te: the Telugu names", "ఆధారం. te: తెలుగు పేర్ల ఆధారం"), "licence": ("", "Licence. te: licence of the Telugu names", "లైసెన్స్. te: తెలుగు పేర్ల లైసెన్స్")}
CENSUS = {"population_2011": ("people", "People", "జనాభా"), "households_2011": ("households", "Households", "కుటుంబాలు"), "urban_2011": ("%", "People living in towns", "పట్టణాల్లో ఉండే ప్రజలు"),
          "sex_ratio_2011": ("women per 1,000 men", "Women per 1,000 men", "ప్రతి 1,000 మంది పురుషులకు స్త్రీలు"), "child_sex_ratio_2011": ("girls per 1,000 boys", "Girls per 1,000 boys, age 0 to 6", "0-6 ఏళ్ల వయసులో ప్రతి 1,000 మంది బాలురకు బాలికలు"),
          "sc_2011": ("%", "Scheduled Castes, share of all people", "మొత్తం ప్రజల్లో షెడ్యూల్డ్ కులాల వారి వాటా"), "st_2011": ("%", "Scheduled Tribes, share of all people", "మొత్తం ప్రజల్లో షెడ్యూల్డ్ తెగల వారి వాటా"),
          "literacy_2011": ("%", "People aged 7 and older who can read and write", "అక్షరాస్యత (7 ఏళ్లు నిండినవారిలో)"), "literacy_women_2011": ("%", "Women aged 7 and older who can read and write", "స్త్రీల అక్షరాస్యత (7 ఏళ్లు నిండినవారిలో)"),
          "workers_2011": ("%", "People who work, share of all people", "మొత్తం ప్రజల్లో పనిచేసేవారి వాటా"), "farm_workers_2011": ("%", "Farmers and farm labourers, share of all workers", "మొత్తం పనిచేసేవారిలో రైతులు, వ్యవసాయ కూలీల వాటా")}
def column(key: str) -> str:
    unit = CENSUS[key][0]
    return key + ("_percent" if unit == "%" else "")


class Data:
    def __init__(self, out: Path):
        self.out, self.src, self.rules, self.labels = out, cc.sources(out.parent), NoLabel(), cc.Labels()
        self.left_out: Counter = Counter()

    def json(self, name: str):
        return json.loads((self.out / name).read_text("utf-8"))

    def units(self, name: str) -> dict:
        d = self.json(f"units/{name}.json")
        return {u["id"]: u for u in d["units"]}

    def villages(self) -> dict:
        v = {}
        for p in sorted((self.out / "units/villages").glob("*.json")):
            v |= {u["id"]: u for u in json.loads(p.read_text("utf-8"))["units"]}
        return v

    def open(self, sources) -> bool:
        return all(self.src.get(s, {}).get("publish") == "data" for s in sources)

    def person(self, text: str) -> bool:
        return bool(CONTACT.search(text) or cc.personal(text) or cc.DOCTOR.search(text) or cc.HOME.search(text))

    def fine(self, file: str, names, **context: str) -> bool:
        """False if the row must stay away: a name that no table may hold. Counted by kind, never printed."""
        for n in filter(None, names):
            g = self.labels.hit(n)
            if (g and not cc.forgiven(g, "", {**context, "kind": context.get("place") or context.get("amenity") or context.get("railway") or ""})) or not self.rules.name_ok(n, **context):
                self.left_out[file, "name that may not be shown"] += 1; return False
            if cc.BORDER_NAMES.search(n):
                self.left_out[file, "name that contradicts the outline of India"] += 1; return False
            if self.person(n) and not context.get("place"):
                self.left_out[file, "personal data in a name"] += 1; return False
        return True


def pair(prefix: str, u: dict | None) -> list:
    return [u["name"]["en"], u["name"].get("te", "")] if u else ["", ""]


def key(u: str):
    return u[0], int(u[2:]) if u[2:].isdigit() else 0, u


# ---- tables: each returns columns {name: (unit, English, Telugu)}, rows, and the four closing cells per row -----------------------------
def unit_list(level: str):
    def make(D: Data):
        d, m = D.units("districts"), D.units("mandals")
        rows, cols = [], ["id", "name_en", "name_te"]
        if level == "villages": cols += ["mandal_id", "mandal_en", "mandal_te"]
        if level == "towns": cols += ["type_en", "type_te"]
        if level != "districts": cols += ["district_id", "district_en", "district_te"]
        all_ = {"districts": d, "mandals": m}.get(level) or (D.villages() if level == "villages" else D.units("towns"))
        for u in sorted(all_.values(), key=lambda u: key(u["id"])):
            r = [u["id"], *pair("", u)]; up = u.get("parent")
            if level == "villages": r += [up, *pair("", m.get(up))]; up = m[up]["parent"]
            if level == "towns": r += [u["type"]["en"], u["type"].get("te", "")]
            if level != "districts": r += [up, *pair("", d.get(up))]
            if D.fine(level, u["name"].values(), place="village"): rows.append(r)
        date = D.json("units/mandals.json")["as_of"]
        extra = {"type_en": ("", "Kind of municipal body", "పట్టణ పాలక సంస్థ రకం (ఇంగ్లీషులో)"), "type_te": ("", "Kind of municipal body, in Telugu", "పట్టణ పాలక సంస్థ రకం (తెలుగులో)")}
        return {c: (NAMES | extra)[c] for c in cols}, rows, ("official", date, "Local Government Directory; te: OpenStreetMap", "Government directory; te: ODbL 1.0")
    return make


def census(level: str):
    note = {"note": ("", "Remark on this row", "ఈ వరుస గురించి గమనిక")}

    def make(D: Data):
        d, m = D.units("districts"), D.units("mandals")
        used, rows = [k for k in CENSUS if not (level in ("town", "village") and k == "urban_2011") and not (level == "village" and k == "child_sex_ratio_2011")], []
        cols = ["id", "name_en", "name_te"] + (["mandal_id", "mandal_en", "mandal_te"] if level == "village" else []) + (["district_id", "district_en", "district_te"] if level != "district" else [])
        end = ("counts official, shares estimated" if level in ("town", "village") else "estimated", "2011-03-01", "Census of India 2011; te: OpenStreetMap", "GODL-India; te: ODbL 1.0")
        if level == "village":
            vill = D.villages(); val = {}
            for p in (D.out / "stats/unit/village").glob("*.json"):
                x = json.loads(p.read_text("utf-8")); at = [x["village_metrics"].index(k) if k in x["village_metrics"] else None for k in used]
                for c, v in x["villages"].items(): val[f"v:{c}"] = [None if i is None else v[i] for i in at]
            for i in sorted(vill, key=key):
                u = vill[i]; mm = m[u["parent"]]
                if val.get(i, [None])[0] is None or not D.fine("census villages", u["name"].values(), place="village"): continue
                rows.append([i, *pair("", u), mm["id"], *pair("", mm), mm["parent"], *pair("", d[mm["parent"]]), *val[i]])
        else:
            units = {"district": d, "mandal": m}.get(level) or D.units("towns")
            for i in sorted(units, key=key):
                p = D.out / f"stats/unit/{level}/{i[2:]}.json"
                if not p.exists(): continue
                f = {x["key"]: x for x in json.loads(p.read_text("utf-8"))["facts"] if x["key"] in used}; cells, notes = [], []
                for k in used:
                    x = f.get(k); n = ((x or {}).get("note") or {}).get("en") or ""
                    if x and (not D.open([x["source"], *x.get("sources", [])]) or HIDDEN_NOTE.match(n)):
                        x = None; notes.append("Some figures are left out: they are only printed in a book that may not be passed on.")
                    if x and n.startswith(("Without ", "Borders ")): notes.append(n)
                    cells.append(x["value"] if x else None)
                if all(c is None for c in cells) and not notes: continue
                u = units[i]; up = d.get(u.get("parent"))
                if D.fine(f"census {level}", u["name"].values(), place="village"):
                    rows.append([i, *pair("", u), *([u["parent"], *pair("", up)] if level != "district" else []), *cells, " ".join(dict.fromkeys(n.rstrip(".") + "." for n in notes))])
        return {c: NAMES[c] for c in cols} | {column(k): CENSUS[k] for k in used} | (note if level != "village" else {}), rows, end
    return make


def through_time(level: str):
    def make(D: Data):
        x = D.json(f"stats/years/{level}.json"); u = D.units(level + "s")
        cols = {c: NAMES[c] for c in ("id", "name_en", "name_te")} | {f"population_{y}": ("people", f"People {y}, from a model", f"{y} జనాభా, కంప్యూటర్ మోడల్ అంచనా") for y in x["years"]}
        return cols, [[i, *pair("", u[i]), *v] for i, v in sorted(zip(x["units"], x["values"]), key=lambda r: key(r[0]))], (x["kind"], f"{x['years'][0]}/{x['years'][-1]}", "GHS-POP R2023A, European Commission JRC", "CC BY 4.0")
    return make


def houses(level: str):
    def make(D: Data):
        u = D.villages() if level == "villages" else D.units(level); rows = []
        for p in sorted((D.out / "towns/houses").glob("villages-*.json")) if level == "villages" else [D.out / f"towns/houses/{level}.json"]:
            x = json.loads(p.read_text("utf-8")); c = {k: i for i, k in enumerate(x["columns"])}
            rows += [[r[0], *pair("", u.get(r[0])), *([None, None] if r[c["no_change"]] else [r[c["b2016"]], r[c["b2019"]]]), r[c["b2023"]], round(100 * r[c["share_no_year"]])] for r in x["rows"]]
        return {c: NAMES[c] for c in ("id", "name_en", "name_te")} | SEEN, sorted(rows, key=lambda r: key(r[0])), ("estimated", "2016/2023", "Google Open Buildings", "CC BY 4.0")
    return make


SEEN = {"buildings_seen_2016": ("buildings", "Buildings of 2023 already seen in pictures of 2016; empty if not trustworthy", "2023లో ఉన్న భవనాల్లో 2016 చిత్రాల్లోనే కనిపించినవి; నమ్మదగినది కాకపోతే ఖాళీ"),
        "buildings_seen_2019": ("buildings", "Buildings of 2023 already seen in pictures of 2019; empty if not trustworthy", "2023లో ఉన్న భవనాల్లో 2019 చిత్రాల్లోనే కనిపించినవి; నమ్మదగినది కాకపోతే ఖాళీ"),
        "buildings_2023": ("buildings", "Buildings in 2023", "2023లో భవనాలు"), "without_year_percent": ("%", "Buildings without a clear first year", "మొదట ఏ ఏడాది కనిపించాయో స్పష్టంగా లేని భవనాలు")}


def distances(D: Data):
    m = D.villages(); rows = []
    for p in (D.out / "stats/unit/village").glob("*.json"):
        x = json.loads(p.read_text("utf-8")); at = [x["village_metrics"].index(k) for k in ("km_station", "km_highway")]
        rows += [[f"v:{c}", *pair("", m.get(f"v:{c}")), *(v[i] for i in at)] for c, v in x["villages"].items() if v[at[0]] is not None]
    cols = {c: NAMES[c] for c in ("id", "name_en", "name_te")} | {"station_2026_km": ("km", "Straight line to the nearest railway station", "అన్నిటికంటే దగ్గరి రైల్వే స్టేషన్‌కు దూరం, నేరుగా కొలిస్తే"), "highway_2026_km": ("km", "Straight line to the nearest national highway", "అన్నిటికంటే దగ్గరి జాతీయ రహదారికి దూరం, నేరుగా కొలిస్తే")}
    return cols, sorted(rows, key=lambda r: key(r[0])), ("estimated", "2026-12-23", "OpenStreetMap", "ODbL 1.0")


def town_files(D: Data) -> list[dict]:
    return sorted((D.json(t["file"]) | {"buildings": t["buildings"]} for t in D.json("towns/index.json")), key=lambda t: key(t["id"]))


def town_buildings(D: Data):
    years = range(2017, 2024); rows = []
    for t in town_files(D):
        clear = any(f["key"] == "buildings_growth_since_2016" for f in t["facts"]); seen = t.get("first_seen") or {}
        if not D.fine("town buildings", t["name"].values(), place="town"): continue
        rows.append([t["id"], *pair("", t), t["area_kind"], t["area_km2"], t["buildings"], *([seen.get("2016")] + [seen.get(str(y)) for y in years] + [t["buildings"] - sum(seen.values())] if clear else [None] * 9)])
    cols = {c: NAMES[c] for c in ("id", "name_en", "name_te")} | {
        "area_kind": ("", "built-up: connected built-up area drawn by us, not the municipal limit; circle: 8 km around the centre", "built-up = భవనాలు ఆనుకుని ఉన్న ప్రాంతం; మేము గీసినది, మున్సిపల్ హద్దు కాదు. circle = పట్టణం మధ్య నుంచి చుట్టూ 8 కి.మీ."),
        "area_2023_km2": ("km2", "Size of that area", "ఆ ప్రాంతం విస్తీర్ణం"), "buildings_2023": ("buildings", "Buildings in 2023", "2023లో భవనాలు"),
        "already_seen_2016": ("buildings", "Of these, already seen in pictures of 2016. Empty: the first year is not trustworthy in this town", "వీటిలో 2016 చిత్రాల్లోనే కనిపించినవి. ఖాళీ అంటే: ఈ పట్టణంలో మొదటి సంవత్సరం నమ్మదగినది కాదు")} | {
        f"first_seen_{y}": ("buildings", f"First seen in pictures of {y}; not the same as built in {y}", f"{y} చిత్రాల్లో మొదటిసారి కనిపించినవి; ఆ ఏడాది కట్టినవి అని కాదు") for y in years} | {
        "no_clear_year": ("buildings", "Buildings without a clear first year", "మొదట ఏ ఏడాది కనిపించాయో స్పష్టంగా లేని భవనాలు")}
    return cols, rows, ("estimated", "2016/2023", "Google Open Buildings 2023 and 2.5D Temporal; te: OpenStreetMap", "CC BY 4.0; te: ODbL 1.0")


def clearances(D: Data):
    x, d = D.json("problems/clearances.json"), D.units("districts"); states = ["granted", "in progress", "refused", "withdrawn"]
    assert not {s for v in x["districts"].values() for s in v["states"]} - set(states), "a new state of a proposal"
    cols = {c: NAMES[c] for c in ("id", "name_en", "name_te")} | {"proposals_total": ("proposals", "Proposals for environmental, forest and coast clearances, all years, as listed in December 2026", "పర్యావరణ, అటవీ, తీర అనుమతుల కోసం వచ్చిన ప్రతిపాదనలు, అన్ని సంవత్సరాలవి; డిసెంబర్ 2026 జాబితా ప్రకారం")} | {
        s.replace(" ", "_") + "_total": ("proposals", f"Of these: {s}", t) for s, t in zip(states, ("ఆమోదించినవి", "పరిశీలనలో ఉన్నవి", "తిరస్కరించినవి", "వెనక్కి తీసుకున్నవి"))}
    return cols, [[i, *pair("", d[i]), v["n"], *(v["states"].get(s, 0) for s in states)] for i, v in sorted(x["districts"].items(), key=lambda r: key(r[0]))], ("estimated", x["as_of"], "PARIVESH, mirror by publicmap; counted by us; te: OpenStreetMap", "ODbL 1.0")


SPOT = {"type": ("", "Kind of place", "ప్రదేశం రకం"), "name_en": NAMES["name_en"], "name_te": NAMES["name_te"], "longitude": ("degrees", "Longitude, WGS84", "రేఖాంశం, WGS84"), "latitude": ("degrees", "Latitude, WGS84", "అక్షాంశం, WGS84")}
CONTEXT = {"fuel": {"amenity": "fuel"}, "station": {"railway": "station"}}


def along(D: Data):
    rows, date = [], ""
    for p in sorted((D.out / "travel/along").glob("*.json")):
        x = json.loads(p.read_text("utf-8")); k = x["kind"]; date = max(date, x["as_of"]); assert x["source"] == "src:osm", p.name
        for lon, lat, en, te, detail in x["items"]:
            if not D.fine(f"along {k}", (en, te, detail.split("h:")[0]), **CONTEXT.get(k, {})): continue
            part = detail.split(";") if detail else []; hours = detail[detail.index("h:") + 2:] if re.search(r"(?:^|;)h:", detail) else ""
            tell = [q for q in (detail[: detail.index("h:")] if hours else detail).split(";") if q]
            if CONTACT.search(hours) and cc.personal(hours): hours = ""; D.left_out[f"along {k}", "number in the opening hours (cell emptied)"] += 1
            rows.append([k, en, te, lon, lat, "; ".join(tell) if part else "", hours])
    cols = SPOT | {"details": ("", "Brand, plug types, veg, toilets, emergency: only where the map knows it", "బ్రాండ్, ప్లగ్ రకాలు, శాకాహారం, టాయిలెట్లు, అత్యవసర వైద్యం: మ్యాప్‌కు తెలిసిన చోట మాత్రమే"), "opening_hours": ("", "Opening hours in the notation of OpenStreetMap", "తెరిచి ఉండే వేళలు, OpenStreetMap రాసే పద్ధతిలో")}
    return cols, sorted(rows, key=lambda r: (r[0], r[3], r[4], r[1])), ("reported", date, "OpenStreetMap", "ODbL 1.0")


def sights(osm: bool):
    def make(D: Data):
        x = D.json("travel/sights.json"); rows = []
        for s in x["items"]:
            if ("src:osm" in s["sources"]) != osm or not D.fine("sights", s["name"].values()): continue
            rows.append([s["kind"], s["name"]["en"], s["name"].get("te", ""), *s["at"], s["links"].get("wikidata", "")])
        return SPOT | {"wikidata": ("", "Number in Wikidata", "Wikidata సంఖ్య")}, sorted(rows, key=lambda r: (r[0], r[1])), ("reported", x["as_of"], "OpenStreetMap; Wikidata (CC0)" if osm else "Wikidata", "ODbL 1.0" if osm else "CC0 1.0")
    return make


# ---- outlines ---------------------------------------------------------------------------------------------------------------------------
def district_lines(D: Data):
    x = D.json("units/districts.geojson"); u = D.units("districts")
    if {f["properties"].get("source") for f in x["features"]} != {"src:osm"}: raise ValueError("district outlines from another source")
    return {"id": NAMES["id"], "name_en": NAMES["name_en"], "name_te": NAMES["name_te"]}, [
        ([i, *pair("", u[i])], g) for i, g in sorted(((f["properties"]["id"], f["geometry"]) for f in x["features"]), key=lambda r: key(r[0]))], ("reported", "2026-12-23", "OpenStreetMap", "ODbL 1.0")


def town_areas(D: Data):
    x = D.json("towns/areas.geojson"); t = {i["id"]: i for i in town_files(D)}
    rows = [([i, *pair("", t[i]), t[i]["area_kind"], n], g) for i, n, g in sorted(((f["properties"]["id"], f["properties"]["buildings"], f["geometry"]) for f in x["features"]), key=lambda r: key(r[0]))]
    cols = {c: NAMES[c] for c in ("id", "name_en", "name_te")} | {"area_kind": ("", "built-up: connected built-up area drawn by us; circle: 8 km around the centre", "built-up = భవనాలు ఆనుకుని ఉన్న ప్రాంతం, మేము గీసినది; circle = పట్టణం మధ్య నుంచి చుట్టూ 8 కి.మీ."), "buildings_2023": ("buildings", "Buildings in 2023", "2023లో భవనాలు")}
    return cols, rows, ("estimated", "2023", "Google Open Buildings; te: OpenStreetMap", "CC BY 4.0; te: ODbL 1.0")


def T(en: str, te: str) -> dict:
    return {"en": en, "te": te}


LGD, OSM, CEN = "src:lgd", "src:osm", "src:census-2011"
GB = ["src:google-buildings-2023", "src:google-buildings-temporal"]
FILES = [  # file, group, title, what, sources, licence, credit, maker
    ("districts.csv", "map", T("List of districts", "జిల్లాల జాబితా"), T("All districts with their official codes and names.", "అన్ని జిల్లాల అధికారిక కోడ్‌లు, పేర్లు."), [LGD, OSM], LGD_TE, f"{C_LGD}; {C_OSM}", unit_list("districts")),
    ("mandals.csv", "map", T("List of mandals", "మండలాల జాబితా"), T("All mandals with their official codes, names and districts.", "అన్ని మండలాల అధికారిక కోడ్‌లు, పేర్లు, జిల్లాలు."), [LGD, OSM], LGD_TE, f"{C_LGD}; {C_OSM}", unit_list("mandals")),
    ("towns.csv", "map", T("List of towns", "పట్టణాల జాబితా"), T("All towns with a municipal body.", "పట్టణ పాలక సంస్థ ఉన్న అన్ని పట్టణాలు."), [LGD, OSM], LGD_TE, f"{C_LGD}; {C_OSM}", unit_list("towns")),
    ("villages.csv", "map", T("List of villages", "గ్రామాల జాబితా"), T("All villages with their official codes, names, mandals and districts.", "అన్ని గ్రామాల అధికారిక కోడ్‌లు, పేర్లు, మండలాలు, జిల్లాలు."), [LGD, OSM], LGD_TE, f"{C_LGD}; {C_OSM}", unit_list("villages")),
    ("district_outlines.geojson", "map", T("Outlines of the districts", "జిల్లాల సరిహద్దులు"), T("Simplified outlines for maps, not for land matters.", "మ్యాప్‌ల కోసం సరళం చేసిన సరిహద్దులు; భూమి వ్యవహారాలకు పనికిరావు."), [OSM, LGD], ODBL, C_OSM, district_lines),
    ("census_2011_districts.csv", "people", T("Census 2011 by district", "2011 జనాభా లెక్కలు: జిల్లాలు"), T("Sums of the villages and towns of 2011 in today's borders, worked out by us.", "2011 నాటి గ్రామాలు, పట్టణాల లెక్కలను నేటి జిల్లాల సరిహద్దుల ప్రకారం మేము కలిపి లెక్కించాం."), [CEN, LGD, OSM], GODL_TE, f"{C_CENSUS}; {C_OSM}", census("district")),
    ("census_2011_mandals.csv", "people", T("Census 2011 by mandal", "2011 జనాభా లెక్కలు: మండలాలు"), T("Sums of the villages and towns of 2011 in today's borders, worked out by us. Some mandals are missing.", "2011 నాటి గ్రామాలు, పట్టణాల లెక్కలను నేటి మండలాల సరిహద్దుల ప్రకారం మేము కలిపి లెక్కించాం. కొన్ని మండలాలు ఇందులో లేవు."), [CEN, LGD, OSM], GODL_TE, f"{C_CENSUS}; {C_OSM}", census("mandal")),
    ("census_2011_towns.csv", "people", T("Census 2011 by town", "2011 జనాభా లెక్కలు: పట్టణాలు"), T("Towns that had a municipal body in 2011, in the borders of 2011.", "2011లో పట్టణ పాలక సంస్థ ఉన్న పట్టణాలు, 2011 నాటి సరిహద్దులతో."), [CEN, LGD, OSM], GODL_TE, f"{C_CENSUS}; {C_OSM}", census("town")),
    ("census_2011_villages.csv", "people", T("Census 2011 by village", "2011 జనాభా లెక్కలు: గ్రామాలు"), T("Every village of today that has a row of its own in the census. Shares only from 100 people.", "2011 జనాభా లెక్కల్లో సొంత వరుస ఉన్న నేటి గ్రామాలన్నీ. 100 మంది కంటే తక్కువ ఉంటే శాతాలు ఇవ్వలేదు."), [CEN, LGD, OSM], GODL_TE, f"{C_CENSUS}; {C_OSM}", census("village")),
    ("population_by_year_districts.csv", "people", T("Population since 1975 by district (model)", "1975 నుంచి జనాభా: జిల్లాలు (కంప్యూటర్ మోడల్ అంచనా)"), T("Every fifth year.", "ఐదేళ్లకు ఒక లెక్క."), ["src:ghsl-pop", LGD, OSM], CCBY_TE, "GHSL, European Commission, Joint Research Centre", through_time("district")),
    ("population_by_year_mandals.csv", "people", T("Population since 1975 by mandal (model)", "1975 నుంచి జనాభా: మండలాలు (కంప్యూటర్ మోడల్ అంచనా)"), T("Every fifth year.", "ఐదేళ్లకు ఒక లెక్క."), ["src:ghsl-pop", LGD, OSM], CCBY_TE, "GHSL, European Commission, Joint Research Centre", through_time("mandal")),
    ("town_buildings_by_year.csv", "map", T("Buildings of the towns by the year first seen", "పట్టణాల భవనాలు: మొదట కనిపించిన సంవత్సరం ప్రకారం"), T("124 towns, the capital city area and Tirumala. Counted in the connected built-up area, not in the municipal limit. First seen in pictures does not mean built in that year.", "124 పట్టణాలు, రాజధాని ప్రాంతం, తిరుమల. మున్సిపల్ హద్దులో కాదు, భవనాలు ఆనుకుని ఉన్న ప్రాంతంలో లెక్కించాం. ఒక ఏడాది చిత్రాల్లో మొదటిసారి కనిపించడం అంటే ఆ ఏడాది కట్టారని కాదు."), [*GB, LGD, OSM], CCBY_TE, f"Google Open Buildings; {C_OSM}", town_buildings),
    ("town_built_up_areas.geojson", "map", T("Built-up areas of the towns", "పట్టణాల్లో భవనాలు ఉన్న ప్రాంతాలు"), T("Connected built-up areas drawn from building density, not municipal limits.", "భవనాలు ఎంత దగ్గరగా ఉన్నాయో చూసి మేము గీసిన, ఆనుకుని ఉన్న ప్రాంతాలు; మున్సిపల్ హద్దులు కావు."), [*GB, LGD, OSM], CCBY_TE, f"Google Open Buildings; {C_OSM}", town_areas),
    ("buildings_by_year_districts.csv", "map", T("Buildings by year and district", "సంవత్సరం వారీగా భవనాలు: జిల్లాలు"), T("2016, 2019, 2023.", "2016, 2019, 2023."), [*GB, LGD, OSM], CCBY_TE, "Google Open Buildings", houses("districts")),
    ("buildings_by_year_mandals.csv", "map", T("Buildings by year and mandal", "సంవత్సరం వారీగా భవనాలు: మండలాలు"), T("2016, 2019, 2023.", "2016, 2019, 2023."), [*GB, LGD, OSM], CCBY_TE, "Google Open Buildings", houses("mandals")),
    ("buildings_by_year_villages.csv", "map", T("Buildings by year and village", "సంవత్సరం వారీగా భవనాలు: గ్రామాలు"), T("2016, 2019, 2023.", "2016, 2019, 2023."), [*GB, LGD, OSM], CCBY_TE, "Google Open Buildings", houses("villages")),
    ("distances_villages.csv", "travel", T("Distance of the villages to station and highway", "గ్రామాల నుంచి రైల్వే స్టేషన్‌కు, జాతీయ రహదారికి దూరం"), T("Straight lines.", "నేరుగా కొలిచిన దూరాలు."), [OSM, LGD], ODBL, C_OSM, distances),
    ("places_along_roads.csv", "travel", T("Places along the roads", "రోడ్ల పక్కన ఉన్న ప్రదేశాలు"), T("Tolls, fuel, chargers, hospitals, police, food, rest places, railway and bus stations in and around the state. Far from complete.", "రాష్ట్రంలో, చుట్టుపక్కల ఉన్న టోల్ ప్లాజాలు, పెట్రోల్ బంకులు, ఛార్జింగ్ పాయింట్లు, ఆసుపత్రులు, పోలీస్ స్టేషన్లు, భోజనం, విశ్రాంతి చోట్లు, రైల్వే స్టేషన్లు, బస్టాండ్లు. ఇందులో లేనివి చాలా ఉన్నాయి."), [OSM], ODBL, C_OSM, along),
    ("sights_openstreetmap.csv", "travel", T("Sights, positions from OpenStreetMap", "చూడదగ్గ ప్రదేశాలు (OpenStreetMap)"), T("Names and places only, without our texts and pictures.", "పేర్లు, స్థానాలు మాత్రమే; మా వివరణలు, చిత్రాలు ఇందులో లేవు."), [OSM, "src:wikidata"], ODBL, f"{C_OSM}; Wikidata", sights(True)),
    ("sights_wikidata.csv", "travel", T("Sights, positions from Wikidata", "చూడదగ్గ ప్రదేశాలు (Wikidata)"), T("Names and places only, without our texts and pictures.", "పేర్లు, స్థానాలు మాత్రమే; మా వివరణలు, చిత్రాలు ఇందులో లేవు."), ["src:wikidata"], CC0, "Wikidata", sights(False)),
    ("clearances_by_district.csv", "projects", T("Proposals for environmental clearances by district", "పర్యావరణ అనుమతుల ప్రతిపాదనలు: జిల్లాలు"), T("How many proposals of all years and what became of them, counted by us from a copy of the list; that is why the kind says estimated. Most are quarries.", "అన్ని సంవత్సరాల ప్రతిపాదనలు ఎన్ని, వాటి ఫలితం ఏమిటి. జాబితా కాపీ నుంచి మేము లెక్కించాం; అందుకే విలువ రకం estimated అని ఉంది. ఎక్కువగా క్వారీలు."), ["src:parivesh", OSM, LGD], ODBL, f"PARIVESH, mirror by publicmap; {C_OSM}", clearances),
]
NO_TERMS = T("The publisher has not said that the whole table may be passed on, so we offer no table. Your browser loads the figures that the atlas shows; the rights stay with the publisher.", "మొత్తం పట్టికను ఇతరులకు ఇవ్వవచ్చని ప్రచురణకర్త చెప్పలేదు, అందుకే పట్టిక ఇవ్వడం లేదు. అట్లాస్ చూపించే సంఖ్యలను మీ బ్రౌజర్ లోడ్ చేసుకుంటుంది; హక్కులు ప్రచురణకర్తవే.")
REFUSED = [
    (T("Outline of India and of the states", "భారతదేశం, రాష్ట్రాల సరిహద్దులు"), T("The Survey of India gives it out itself, with terms of its own. Please take it there.", "సర్వే ఆఫ్ ఇండియా దీన్ని సొంత నిబంధనలతో తానే ఇస్తోంది. అక్కడి నుంచే తీసుకోండి."), ["src:soi-outline", "src:soi-states"]),
    (T("Outlines, centres and areas of mandals and villages", "మండలాలు, గ్రామాల సరిహద్దులు, కేంద్రాలు, విస్తీర్ణం"), T("The government office has not said that others may use them or pass them on. We offer no file; your browser loads them to draw the map.", "వీటిని ఇతరులు వాడవచ్చని గానీ, పంచవచ్చని గానీ ప్రభుత్వ కార్యాలయం చెప్పలేదు. ఫైలుగా ఇవ్వడం లేదు; మ్యాప్ గీయడానికి మీ బ్రౌజర్ లోడ్ చేసుకుంటుంది."), [OUTLINES]),
    (T("Income and output of the districts", "జిల్లాల ఆదాయం, ఉత్పత్తి"), NO_TERMS, ["src:des-ddp-2025"]),
    (T("Banks, schools, health centres, pensions, rain, farming, vehicles, power", "బ్యాంకులు, బడులు, ఆరోగ్య కేంద్రాలు, పింఛన్లు, వాన, వ్యవసాయం, వాహనాలు, కరెంటు"), NO_TERMS, ["src:des-handbooks-2024", "src:des-abstract-2024"]),
    (T("Population today (projection and our estimate)", "నేటి జనాభా (రాష్ట్ర అంచనా, మా అంచనా)"), T("The projection may not be copied as a table, and our own estimate is scaled to it.", "రాష్ట్రం వేసిన అంచనాను పట్టికగా కాపీ చేయకూడదు; మా సొంత అంచనాను దానికి సరిపడేలా లెక్కించాం."), ["src:des-ddp-2025", "src:projection-2036", OUTLINES]),
    (T("Tap water by village", "గ్రామాల్లో కుళాయి నీరు"), NO_TERMS, ["src:jjm"]),
    (T("Family health survey", "కుటుంబ ఆరోగ్య సర్వే"), NO_TERMS, ["src:nfhs-6"]),
    (T("All states: income, population to 2036", "అన్ని రాష్ట్రాలు: ఆదాయం, 2036 వరకు జనాభా"), NO_TERMS, ["src:rbi-economy-2026", "src:projection-2036"]),
    (T("Projects", "ప్రాజెక్టులు"), NO_TERMS, ["src:ap-projects-2026-11", "src:mospi-2026-10", "src:nhai-2026-12", "src:ap-ses-2024-25"]),
    (T("Plans of the capital city", "రాజధాని నగర ప్రణాళికలు"), NO_TERMS, ["src:apcrda-gis"]),
    (T("Official warnings", "అధికారిక హెచ్చరికలు"), T("Warnings must be read where they are issued. A copy would soon be out of date.", "హెచ్చరికలను జారీ చేసిన చోటే చదవాలి. ఇక్కడ కాపీ ఉంటే త్వరలోనే పాతదైపోతుంది."), ["src:sachet", "src:incois"]),
]


# ---- writing ----------------------------------------------------------------------------------------------------------------------------
def safe(x):
    """A text that a spreadsheet would run as a formula gets an apostrophe. Numbers stay numbers, None stays empty."""
    if x is None: return ""
    if isinstance(x, (int, float)): return x
    x = re.sub(r"[\r\n]+", " ", str(x))
    return "'" + x if x.startswith("\t") or x.lstrip().startswith(("=", "+", "-", "@")) else x


def csv_bytes(cols, rows, end) -> bytes:
    f = io.StringIO(newline=""); w = csv.writer(f, lineterminator="\r\n"); w.writerow([*cols, *END])
    for r in rows:
        assert len(r) == len(cols), "row does not fit its columns"
        w.writerow([safe(c) for c in (*r, *end)])
    return ("\ufeff" + f.getvalue()).encode("utf-8")


def geojson_bytes(D: Data, title, licence, credit, cols, rows, end) -> bytes:
    head = {"type": "FeatureCollection", "name": title["en"], "source": end[2], "date": end[1], "licence": f"{licence['name']}, {licence['url']}", "credit": credit}
    feats = [{"type": "Feature", "properties": dict(zip([*cols, *END], [*r, *end])), "geometry": g} for r, g in rows]
    return json.dumps(head | {"features": feats}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def make(out: Path, to: Path, now: str) -> dict:
    D = Data(out); (to / "files").mkdir(parents=True, exist_ok=True)
    for p in (to / "files").iterdir(): p.unlink()
    link = lambda ids: [{k: D.src[i][k] for k in ("id", "title", "url")} for i in ids if i in D.src]  # noqa: E731
    files, refused = [], [{"title": t, "why": w, "sources": link(s)} for t, w, s in REFUSED]
    for file, group, title, what, sources, licence, credit, maker in FILES:
        hidden = HIDDEN.get(file, [])
        if not D.open(sources + hidden):
            why = WHY_OUTLINE if hidden == [OUTLINES] and D.open(sources) else NO_TERMS
            refused.append({"title": title, "why": why, "sources": link([s for s in sources + hidden if s not in (LGD, OSM)])}); print("refused:", file); continue
        try:
            cols, rows, end = maker(D)
        except FileNotFoundError as e:
            print(f"::warning::{file} is not offered: {Path(e.filename).name} is missing"); continue
        body = csv_bytes(cols, rows, end) if file.endswith(".csv") else geojson_bytes(D, title, licence, credit, cols, rows, end)
        (to / "files" / file).write_bytes(body)
        files.append({"file": file, "group": group, "title": title, "what": what, "format": file.rsplit(".", 1)[1], "rows": len(rows), "bytes": len(body), "date": end[1], "licence": licence, "credit": credit,
                      "sources": link(sources), "columns": [{"name": k, "unit": u, "text": {"en": en, "te": te}} for k, (u, en, te) in (cols | END).items()]})
        print(f"{file}: {len(rows)} rows, {len(body) / 1e6:.2f} MB")
    (to / "downloads.json").write_text(json.dumps({"made_at": now, "files": files, "refused": refused}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    for (f, what), n in sorted(D.left_out.items()): print(f"left out in {f}: {what} ({n}x)")
    print(f"{len(files)} files, {sum(f['bytes'] for f in files) / 1e6:.1f} MB, {len(refused)} refused")
    return {"files": files, "refused": refused, "left_out": D.left_out}


def utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--data", type=Path, required=True); a.add_argument("--out", type=Path, required=True); a.add_argument("--now", default=utc()); o = a.parse_args()
    make(o.data.resolve(), o.out, o.now)
