"""Small corrections of out/stats/unit after build.py. Run it after every build; a second run changes nothing.

python pipelines/stats/after_build.py          needs only the published files
1. A district figure that is our own sum of the mandals (source: handbooks) is `estimated` with a method, not `official`. The same for the schools of a mandal
   (three tables added together).
2. Where all mandals of a district have a figure and their sum differs by more than 2 per cent from the figure of the district (Statistical Abstract), the
   district fact says so. Both sides were read again in the books on 23 December 2026: neither was read wrongly, the two books of the same office differ.
   Primary health centres of Ananthapuramu: 45 in the abstract and in table 2.1 of the handbook, 54 in table 2.3; since 31 December 2026 the mandals have table 2.1.
3. The mandals in WRONG_SCHOOLS lose their school figures, in the unit file and in the matrix. The district keeps its figure.
4. The mandals in WRONG_LAND lose the shares of sown and irrigated land.
5. data/regrouped.json (made by regroup.py) fills what build.py left empty: mandals of ten handbooks, and the districts whose borders changed on 31 December 2025,
   added up from their mandals of today, only if every mandal is there. Length of roads and animals of 2012 become figures of the main table.
6. Every fact of a district gets `basis`: "today" (printed for, or valid on, the borders of today), "old" (borders before 31 December 2025), "mandals" (added up from the mandals of today).
"""
import json, re
from pathlib import Path
import handbook

OUT = Path(__file__).resolve().parents[2] / "out"
UNIT = OUT / "stats/unit"
HB = "src:des-handbooks-2024"
# Guntur volume: page 274 prints 68 high schools for Medikonduru and 90 for Phirangipuram, page 275 only 167 and 108 teachers in them. So the source looks wrong there.
WRONG_SCHOOLS = {"Medikonduru", "Phirangipuram"}
SCHOOL_KEYS = {"schools", "schools_high", "schools_rate", "schools_high_rate"}
# Parvathipuram Manyam volume: tables 5.2 and 5.4 swap the land of these two mandals, and the book does not say which is right.
WRONG_LAND = {"Kurupam", "Palakonda"}
LAND_KEYS = {"sown_share", "irrigated_share"}
COUNTS = ["bank_branches", "pensions", "schools", "colleges_junior", "health_centres", "ration_cards", "anganwadis"]
OLD_SUM = "The figures of all mandals of today's district, printed in the District Handbooks 2024, added together."
SUM = "Added up from the {} mandals that belong to the district today (borders of 31 December 2025): {}."
TABLE = {"bank_branches": "14.3", "schools": "17.2, 17.3 and 17.4", "schools_high": "17.4", "colleges_junior": "17.7", "anganwadis": "3.2", "health_centres": "2.3", "police_stations": "19.1", "ration_cards": "20.8",
         "pensions": "20.14", "paddy_area": "5.4", "hospital_beds": "2.1", "roads_length": "13", "livestock_2012": "7.2", "poultry_2012": "7.2"}
SCHOOLS = "Primary, upper primary and high schools, printed in three tables of the District Handbook 2024, added together."
EN = "Two tables of the state differ: the mandals in the District Handbook add up to {}."
TE = "రెండు ప్రభుత్వ పట్టికల్లో తేడా ఉంది: జిల్లా హ్యాండ్‌బుక్‌లోని మండలాలన్నీ కూడితే {}."  # the wording of the reader (pipelines/telugu/fixes.json), so that a second run finds its own note
TE_OLD = "రెండు ప్రభుత్వ పట్టికల్లో తేడా ఉంది: జిల్లా హ్యాండ్‌బుక్‌లోని మండలాలన్నీ కూడితే {}."


def indian(n):
    s = str(int(n)); h, t = s[:-3], s[-3:]
    return (re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", h) + "," + t) if h else t


def with_note(fact, extra):
    note = dict(fact.get("note") or {})
    for lang, form, x in (("en", EN, extra), ("te", TE, extra)):
        old = note.get(lang, "")
        for f in (form, TE_OLD):
            old = re.sub(r"\s*" + re.escape(f).replace(r"\{\}", r"[\d,]+"), "", old).strip()
        end = "" if not old or old[-1] in ".!?" else "."
        note[lang] = (old + end + " " if x and old else old) + (form.format(indian(x)) if x else "")
    note = {k: v for k, v in note.items() if v}
    fact.pop("note", None)
    if note:
        fact["note"] = note


T = lambda en, te: {"en": en, "te": te}  # noqa: E731
NEW = {  # figures that only this program puts into the main table
    "roads_length": {"label": T("Length of all roads", "రోడ్ల మొత్తం పొడవు"), "unit": "km", "group": "services", "as_of": "2024-03-31", "source": "src:des-abstract-2024", "better": "none", "format": "0", "kind": "official",
                     "period": T("31 March 2024", "31 మార్చి 2024"), "note": T("National, state and village roads together.", "జాతీయ, రాష్ట్ర, పంచాయతీ రోడ్లు కలిపి.")},
    "livestock_2012": {"label": T("Farm animals, 2012", "పశువులు, గొర్రెలు, మేకలు, 2012"), "unit": "animals", "group": "land", "as_of": "2012", "source": HB, "better": "none", "format": "0", "kind": "estimated",
                       "period": T("Livestock census 2012", "పశుగణన 2012"), "method": "Cattle, buffaloes, sheep, goats, horses, donkeys, camels and pigs of table 7.2 or 7.3 of the District Handbooks 2024, added together.",
                       "note": T("Old figures: the handbooks print the census of 2012 by mandal. No dogs, rabbits or poultry.", "పాత లెక్క: హ్యాండ్‌బుక్‌లలో మండలాల వారీగా 2012 పశుగణనే ఉంది. కుక్కలు, కుందేళ్లు, కోళ్లు లెక్కలో లేవు.")},
    "poultry_2012": {"label": T("Poultry, 2012", "కోళ్లు, ఇతర పెంపుడు పక్షులు, 2012"), "unit": "birds", "group": "land", "as_of": "2012", "source": HB, "better": "none", "format": "0", "kind": "official",
                     "period": T("Livestock census 2012", "పశుగణన 2012"), "note": T("Old figures: the handbooks print the census of 2012 by mandal.", "పాత లెక్క: హ్యాండ్‌బుక్‌లలో మండలాల వారీగా 2012 పశుగణనే ఉంది.")}}
INCOME = ("Net district domestic product divided by the projected population.",
          "Printed in annexure 4 of the state's income report (page 106), not worked out by us: net district product for each person of the projected population.")  # the older build wrote it as if it were our division
BETTER = {("health_centres", "Ananthapuramu")}  # this table replaces the one that build.py read, see regroup.py
RATES = {"health_centres": "health_centres_rate", "schools": "schools_rate", "schools_high": "schools_high_rate", "anganwadis": "anganwadis_rate"}
# as in build.py: figures per person of 2011 outside this range are not shown for the mandal (the book draws the line between town and country elsewhere); the district keeps them
BAND = {"schools": (.0004, .0045), "schools_high": (.00005, .0012), "anganwadis": (.0003, .0050)}
CUT = {"Gurthedu": "Y. Ramavaram", "Adoni-2": "Adoni"}  # made after the books were printed: the old mandal holds both
REGROUPED = T("Sum of today's mandals from the District Handbooks 2024", "జిల్లా హ్యాండ్‌బుక్‌లు 2024 నుండి నేటి మండలాల మొత్తం")
TWO = T("For the old {} district the state prints two totals: {} in the handbook, {} in the Statistical Abstract.", "పాత {} జిల్లాకు ప్రభుత్వ పుస్తకాల్లో రెండు వేర్వేరు మొత్తాలు: హ్యాండ్‌బుక్‌లో {}, స్టాటిస్టికల్ అబ్‌స్ట్రాక్ట్‌లో {}.")


def regroup(read, write):
    """step 5; gives the number of changed files and prints which district got what"""
    data = json.loads((Path(__file__).parent / "data/regrouped.json").read_text("utf-8")); books = data["books"]
    units = json.loads((OUT / "units/mandals.json").read_text("utf-8"))["units"]
    name = {u["id"][2:]: u["name"]["en"] for u in units}; kids = {}
    for u in units:
        kids.setdefault(u["parent"][2:], []).append(u["id"][2:])
    dist = {u["id"][2:]: u for u in json.loads((OUT / "units/districts.json").read_text("utf-8"))["units"]}
    metrics = {m["key"]: m for m in json.loads((OUT / "stats/metrics.json").read_text("utf-8"))}
    for k, x in NEW.items():
        metrics[k] = {"key": k, **x, "levels": ["state", "district"] if k == "roads_length" else ["district", "mandal"]}
    metrics["roads_length"]["sources_by_level"] = {"district": ["src:des-abstract-2024", HB]}
    mat = {lev: json.loads((OUT / f"stats/matrix/{lev}.json").read_text("utf-8")) for lev in ("district", "mandal", "state")}
    facts = {("mandal", c): read("mandal", c) for c in name} | {("district", d): read("district", d) for d in kids} | {("state", "28"): read("state", "28")}

    def put(lev, c, key, value, **more):
        fs = facts[lev, c]["facts"]; i = next((i for i, f in enumerate(fs) if f["key"] == key), None); m = metrics[key]
        f = {"key": key, "value": value, "unit": m["unit"], "as_of": m["as_of"], "kind": m["kind"], "source": m["source"], **{k: v for k, v in more.items() if v}}
        if i is None:
            fs.append(f)
        else:
            fs[i] = f

    def has(lev, c, key):
        return next((f for f in facts[lev, c]["facts"] if f["key"] == key), None)
    clash, gained, left = [], {}, []
    for key, vols in books.items():
        value, city, book_of = {}, {}, {}
        for vol, b in vols.items():
            for m, v in b["mandals"].items():
                if m[:5] == "city:":
                    n = m[5:].split("|")[0]; fit = [c for c in name if int(next(d for d in kids if c in kids[d])) in handbook.V2D[vol] and handbook.simple(name[c]).startswith(n)]
                    city[vol, n] = (v, fit)
                else:
                    value[m] = v; book_of[m] = vol
        divided = {c for c, n in name.items() if n in CUT.values()}
        for m, v in value.items():
            if key == "roads_length" or m in divided:
                continue  # by mandal the roads of two dates would stand side by side
            f = has("mandal", m, key); v = round(v); people = has("mandal", m, "population_2011")
            if not f and key in BAND and people and not BAND[key][0] <= v / people["value"] <= BAND[key][1]:
                left.append(f"{name[m]} {key} {v} for {people['value']:g} people"); continue
            if f and f["value"] != v and (key, book_of[m]) in BETTER:
                facts["mandal", m]["facts"] = [x for x in facts["mandal", m]["facts"] if x["key"] not in (key, RATES[key])]; f = None
            if f and f["value"] != v:
                clash.append(f"{name[m]} {key} {f['value']:g} / {v}"); continue
            if not f:
                put("mandal", m, key, v, source=HB, as_of=vols[book_of[m]]["as_of"], kind="estimated" if key in ("schools", "livestock_2012") else "official",
                    method=SCHOOLS if key == "schools" else metrics[key].get("method") if key == "livestock_2012" else None, note=metrics[key].get("note"))
        for d, ms in kids.items():
            f = has("district", d, key)
            if f and not f.get("method", "").startswith(SUM[:14]) and key != "roads_length":
                continue
            total, used, ok = 0, set(), True; done = set()
            for m in ms:
                if m in value:
                    total += value[m]; used.add(book_of[m]); continue
                hit = next((k for k, (_, fit) in city.items() if m in fit and all(c in ms for c in fit)), None)
                if hit:
                    if hit not in done:
                        done.add(hit); total += city[hit][0]; used.add(hit[0])
                    continue
                origin = CUT.get(name[m])
                if not origin or not any(name[c] == origin and c in value for c in ms):
                    ok = False; break
            if not ok or f and f["value"] == round(total):
                continue
            if f:  # another book of the same office already gives this district (sum of the older reader, or the abstract)
                if key != "roads_length":
                    clash.append(f"{dist[d]['name']['en']} {key} {f['value']:g} / {total:g}")
                    continue
            tables = sorted({vols[v]["table"] for v in used}); days = sorted({vols[v]["as_of"] for v in used})
            spell = lambda v: re.sub(r"(?<=[a-zR])(?=[A-Z][a-z])", " ", v)  # noqa: E731
            how = f"table {' and '.join(tables)} of the District Handbooks 2024 ({', '.join(spell(v) for v in sorted(used))})"
            if len(days) > 1:
                how += "; " + ", ".join(f"{spell(v)}: {vols[v]['as_of']}" for v in sorted(used))
            en, te = REGROUPED["en"] + ".", REGROUPED["te"] + "."
            for v in sorted(used):
                b = vols[v]; a = b["abstract"]
                if a and abs(b["total"] / a - 1) > .02:
                    o = dist[str(handbook.V2D[v][0])]["name"]; x = [indian(round(b["total"])), indian(round(a))]
                    en += " " + TWO["en"].format(o["en"], *x); te += " " + TWO["te"].format(o["te"], *x)
            own = metrics[key].get("note") if key in NEW else None
            note = {"en": ((own["en"] + " ") if own else "") + en, "te": ((own["te"] + " ") if own else "") + te}
            put("district", d, key, round(total), kind="estimated", source=HB, as_of=days[0], note=note, method=SUM.format(len(ms), how)); gained.setdefault(key, []).append(d)
    # roads: the 16 districts with unchanged borders and the state from the abstract; length per 100 km2 for the new ones with the area of the outline
    for d, ms in kids.items():
        f = has("district", d, "road_density")
        if f and f["source"] != HB:
            put("district", d, "roads_length", round(data["roads_abstract"][d]), note=NEW["roads_length"]["note"])
        elif (r := has("district", d, "roads_length")):
            put("district", d, "road_density", round(r["value"] / dist[d]["area_km2"] * 100), kind="estimated", source=HB, as_of=r["as_of"], note=T("Area measured from the outline of the map", "విస్తీర్ణం పటం సరిహద్దు నుండి"),
                method=f"Length of the roads of the {len(ms)} mandals of today (table 13 of the District Handbooks 2024) divided by the area inside the outline of today.")
        elif f:
            facts["district", d]["facts"].remove(f)
    put("state", "28", "roads_length", round(data["roads_abstract"]["state"]), note=NEW["roads_length"]["note"])
    metrics["road_density"]["sources_by_level"] = {"district": ["src:des-abstract-2024", HB]}
    for key, rate in RATES.items():
        for lev, c in list(facts):
            f, p, r = has(lev, c, key), has(lev, c, "population_2011"), has(lev, c, rate)
            if f and p and not r and lev != "state":
                m = metrics[rate]
                put(lev, c, rate, round(1e4 * f["value"] / p["value"], 1), kind="estimated", source=f["source"], note=f.get("note") if lev == "district" else None, method=m["method"])
    for key in books:
        ls = metrics[key].setdefault("levels", [])
        ls += [x for x in ("district", "mandal") if x not in ls and (x, key) != ("mandal", "roads_length")]
        if key in ("hospital_beds",):
            metrics[key]["sources_by_level"] = {"district": ["src:des-abstract-2024", HB], "mandal": [HB]}
    for lev in ("district", "mandal", "state"):
        t = mat[lev]; new = [k for k in [*books, *NEW] if k not in t["metrics"] and lev in metrics[k]["levels"]]
        new = list(dict.fromkeys(new)); t["metrics"] += new; t["values"] = [r + [None] * len(new) for r in t["values"]]
        for i, u in enumerate(t["units"]):
            if (lev, u[2:]) not in facts:
                continue
            have = {f["key"]: f["value"] for f in facts[lev, u[2:]]["facts"]}
            for j, k in enumerate(t["metrics"]):
                if k in books or k in NEW or k == "road_density" or k in RATES.values():
                    t["values"][i][j] = have.get(k)
    for x in [metrics["income_per_person"]] + [f for d in facts.values() for f in d["facts"] if f["key"] == "income_per_person"]:
        x["note"]["en"] = x["note"]["en"].replace(*INCOME)
    for (lev, _), d in facts.items():
        if lev == "district":
            for f in d["facts"]:
                f["basis"] = basis(f)
    changed = sum(write(lev, c, d) for (lev, c), d in facts.items())
    for p, x in [(OUT / "stats/metrics.json", list(metrics.values()))] + [(OUT / f"stats/matrix/{lev}.json", t) for lev, t in mat.items()]:
        s = json.dumps(x, ensure_ascii=False, separators=(",", ":"))
        if p.read_text("utf-8") != s:
            p.write_text(s, "utf-8"); changed += 1
    print("regrouped:", {k: len(v) for k, v in gained.items()}, "new districts;", {k: [int(d) for d in v] for k, v in gained.items()})
    print("left out by mandal:", left)
    print(len(clash), "figures that the older reader has differently (older one kept):", clash)
    return changed


def basis(f):
    if f["source"] == HB:
        return "mandals"
    return "old" if f["source"] == "src:nfhs-6" else "today"


OLD_TE = {"Srikakulam": "శ్రీకాకుళం", "Vizianagaram": "విజయనగరం", "Visakhapatnam": "విశాఖపట్నం", "East Godavari": "తూర్పు గోదావరి", "West Godavari": "పశ్చిమ గోదావరి", "Krishna": "కృష్ణా", "Guntur": "గుంటూరు", "Prakasam": "ప్రకాశం",
          "Sri Potti Sriramulu Nellore": "శ్రీ పొట్టి శ్రీరాములు నెల్లూరు", "Y.S.R.": "వైఎస్సార్ కడప", "Kurnool": "కర్నూలు", "Anantapur": "అనంతపురం", "Chittoor": "చిత్తూరు"}
INCOME_EN = "Printed in annexure 4 of the state's income report (page 106), not worked out by us: net district product for each person of the projected population. The base year 2011-12 is being replaced; new figures will differ."
INCOME_TE = "రాష్ట్ర ఆదాయ నివేదిక అనుబంధం 4 (పేజీ 106)లో ఉన్న సంఖ్య; మేము లెక్కించినది కాదు. జిల్లా నికర ఉత్పత్తిని అంచనా జనాభాతో భాగిస్తే వచ్చేది. ఆధార సంవత్సరం 2011-12ను మారుస్తున్నారు; కొత్త సంఖ్యలు వేరుగా ఉంటాయి."


def telugu(d):
    """Notes whose Telugu said less than the English."""
    for f in d["facts"]:
        note = f.get("note") or {}
        if m := re.match(r"Old district (.+?) \(borders of 2011\)(; small sample)?", note.get("en", "")):
            note["te"] = f"పాత {OLD_TE[m[1]]} జిల్లా సంఖ్య (2011 సరిహద్దులు)" + ("; సర్వేలో కొద్ది మందినే అడిగారు" if m[2] else "")
        if note.get("en", "").startswith(INCOME_EN) and not note.get("te", "").startswith(INCOME_TE):
            note["te"] = " ".join(x for x in (INCOME_TE, note.get("te")) if x)


def density(d, outline):
    """People per km2 of a district: always with the area inside the outline of today, the area that the card and the data page print."""
    people, f = (next((x for x in d["facts"] if x["key"] == k), None) for k in ("population", "density"))
    if people and f:
        f["value"], f["kind"] = float(round(people["value"] / outline)), "estimated"
        f["method"] = "Projected population divided by the area inside the outline of our map."
        if (f.get("note") or {}).get("en", "").startswith("Area measured"):
            f.pop("note")


def roads(d, outline):
    """Roads per 100 km2 of a district: as with the density, the area of the card and never a second one (the state's books still count some districts with older borders)."""
    length, f = (next((x for x in d["facts"] if x["key"] == k), None) for k in ("roads_length", "road_density"))
    if length and f and f["source"] != HB:  # those of the handbooks are worked out with the outline already, see `regroup`
        f["value"], f["kind"] = round(length["value"] / outline * 100), "estimated"
        f["method"] = "Length of national, state and Panchayat Raj roads divided by the area inside the outline of our map."


def main():
    outline = {u["id"][2:]: u["area_km2"] for u in json.loads((OUT / "units/districts.json").read_text("utf-8"))["units"]}
    read = lambda lev, c: json.loads((UNIT / lev / f"{c}.json").read_text("utf-8"))  # noqa: E731
    def write(lev, c, d):
        p = UNIT / lev / f"{c}.json"; s = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
        if p.read_text("utf-8") != s:
            p.write_text(s, "utf-8"); return 1
        return 0
    changed, kids, noted, out, land = regroup(read, write), {}, [], [], []
    for u in json.loads((OUT / "units/mandals.json").read_text("utf-8"))["units"]:
        c = u["id"][2:]; d = read("mandal", c)
        if u["name"]["en"] in WRONG_SCHOOLS and u["parent"] == "d:506":
            d["facts"] = [f for f in d["facts"] if f["key"] not in SCHOOL_KEYS]; out.append(u["id"])
        if u["name"]["en"] in WRONG_LAND and u["parent"] == "d:743":
            d["facts"] = [f for f in d["facts"] if f["key"] not in LAND_KEYS]; land.append(u["id"])
        for f in d["facts"]:
            if f["key"] == "schools" and f["source"] == HB:
                f["kind"], f["method"] = "estimated", SCHOOLS
        changed += write("mandal", c, d); kids.setdefault(u["parent"][2:], []).append({f["key"]: f["value"] for f in d["facts"]})
    for c, ms in kids.items():
        d = read("district", c)
        for f in d["facts"]:
            k = f["key"]
            if f["source"] == HB and (f["kind"] == "official" or f.get("method") == OLD_SUM or f.get("method", "").startswith(SUM[:14])):
                if not f.get("method", "").startswith(SUM[:14]):
                    f["kind"], f["method"] = "estimated", SUM.format(len(ms), f"table {TABLE[k]} of the District Handbooks 2024")
            elif k in COUNTS:  # mandals without a figure can only make the sum too small, so a larger sum is told in any case
                s = sum(m.get(k, 0) for m in ms); far = s > f["value"] * 1.02 or all(k in m for m in ms) and s < f["value"] * .98
                if far or "Two tables of the state" in (f.get("note") or {}).get("en", ""):
                    with_note(f, s if far else None)
                if far:
                    noted.append(f"{d['name']['en']} {k} {f['value']:g} / mandals {s:g}")
        density(d, outline[c]); roads(d, outline[c]); telugu(d)
        for f in d["facts"]:
            f["basis"] = basis(f)
        changed += write("district", c, d)
    assert len(out) == len(WRONG_SCHOOLS) and len(land) == len(WRONG_LAND), (out, land)
    p = OUT / "stats/matrix/district.json"; old = p.read_text("utf-8"); t = json.loads(old)
    for n, u in enumerate(t["units"]):
        have = {x["key"]: x["value"] for x in json.loads((OUT / f"stats/unit/district/{u[2:]}.json").read_text("utf-8"))["facts"]}
        for k in ("density", "road_density"):
            t["values"][n][t["metrics"].index(k)] = have.get(k)
    new = json.dumps(t, ensure_ascii=False, separators=(",", ":"))
    if new != old:
        p.write_text(new, "utf-8"); changed += 1
    p = OUT / "stats/matrix/mandal.json"; old = p.read_text("utf-8"); t = json.loads(old)
    for i, k in enumerate(t["metrics"]):
        if k in SCHOOL_KEYS or k in LAND_KEYS:
            for c in out if k in SCHOOL_KEYS else land:
                t["values"][t["units"].index(c)][i] = None
    new = json.dumps(t, ensure_ascii=False, separators=(",", ":"))
    if new != old:
        p.write_text(new, "utf-8"); changed += 1
    print(changed, "files changed;", len(noted), "notes:", "; ".join(noted))


if __name__ == "__main__":
    main()
