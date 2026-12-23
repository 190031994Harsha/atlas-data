"""Mandal figures from the District Handbooks 2024.

python handbook.py HB_JSON_OR_PARTS_FOLDER CENSUS_JSON OUT.json
For every wanted figure the reader finds the table by its title and the column by its heading, reads the mandal rows of all pages
and compares them with the printed district total. If the sum differs by more than 0.1 per cent (and more than 1), or a cell cannot be
read, or a mandal is missing, the figure of that volume is dropped and the reason is reported.
"""
import collections, json, pickle, re, sys
from pathlib import Path
from rapidfuzz import fuzz

V2D = {"AlluriSitaRamaraju": [745, 791, 748], "Anakapalli": [744, 520], "Ananthapuramu": [502, 754], "Annamayya": [753, 504, 752, 503],
       "Bapatla": [750, 517, 506], "Chittoor": [503, 753, 752], "DRBRAmbedkarKonaseema": [747, 505, 746], "EastGodavari": [505, 746, 747, 748],
       "Eluru": [748, 791, 510, 749, 505], "Guntur": [506, 750], "Kakinada": [746, 505, 791], "Krishna": [510, 749, 748], "Kurnool": [511, 755],
       "NTRDistrict": [749, 510, 748], "Nandyal": [755, 511], "Palnadu": [751, 506], "ParvathipuramManyam": [743, 519, 521],
       "Prakasam": [517, 790, 515], "SPSNellore": [515, 752, 517, 790], "SriSatyaSai": [754, 502, 753], "Srikakulam": [519, 521],
       "Tirupati": [752, 515, 503], "Visakhapatnam": [520, 744], "Vizianagaram": [521, 743, 519], "WestGodavari": [523, 748],
       "YSRDistrict": [504, 753]}
# other names for the same mandal; each was confirmed by its 2011 population (equal to the census sum of today's villages)
ALIAS = {k: v for v, ks in {
    "Yetapaka": ["Nellipaka"], "Cherukupalli": ["Cherukupalle H/O Arumbaka", "Cherukupalli H/O Arumbaka"],
    "J.Pangulur": ["Janakavarampanguluru", "Janakavarampangulur"], "Beerongi Kothakota": ["B.Kothakota"], "Gangadhara Nellore": ["GD Nellore"],
    "Valmikipuram": ["Vayalpad"], "K.Gangavaram": ["Pamarru"], "Unguturu": ["Ungutur"], "Gudem Kotha Veedhi": ["G.K.Veedhi"], "Gudupalle": ["Gudi Palle"],
    "Peddathippasamudram": ["PTM", "P.T.M"], "Srirangarajapuram": ["SR Puram"], "Venkatagirikota": ["V.Kota"], "Bukkarayasamudram": ["B.K.Samudram"],
    "Velairpadu": ["Vilerpadu"], "Atlapragada Konduru": ["A.Konduru"], "Gaddamanugu Konduru": ["G.Konduru"], "Velugodu": ["Velgode", "Velgodu"],
    "Gummalakshmipuram": ["GL Puram", "G.L.Puram"], "T.Narasapuram": ["T,N.S. Puram"], "Kanaganipalli": ["Kanaganapalle", "Kanaganapalli"], "Kumara Venkata Bhupala Puram": ["K.V.B.Puram", "KVB Puram"], "Brahmamgarimattam": ["B.Mattam"], "Sri Avadhutha Kasinayana": ["SAKN"],
    "Chinthakommadinne": ["C.K.Dinne"], "Veerapunayunipalle": ["V.N.Palli"], "Jammalamadugu": ["J.madugu"], "Ganguvarisigadam": ["G.Sigadam", "G.Singadam"],
    "Laxminarasupeta": ["L.N.Peta"], "Tadepalligudem": ["T.P. Gudem"], "Visakhapatnam (Rural)": ["Visakha Rural"], "Regidi Amadalavalasa": ["R.Amadalavalasa", "Regidi", "R. Amadalavalasa", "R.Amudalavalasa"], "U.Kothapalli": ["Kothapalle", "Kothapalli"]}.items() for k in ks}
SCANS = {"Prakasam"}
ALIAS_IN = {"R.Amadalavalasa": "Vizianagaram", "Pamarru": "DRBRAmbedkarKonaseema", "Kothapalle": "Kakinada", "Kothapalli": "Kakinada", "Ungutur": "Eluru"}
# key, usual table numbers, title, column heading, heading must not contain, how to combine (titles and headings are compared without spaces)
SPECS = [
    ("hb_pop2011", "1.3", r"ruralandurbanpop", r"total$", r"percent|urban|rural", "sum"),
    ("hospitals", "2.3", r"medicalfacilities\(allo", r"hospitals$", r"", "sum"),
    ("health_centres", "2.3", r"medicalfacilities\(allo", r"p\.?h\.?c", r"uphc|others", "sum"),
    ("hospital_beds", "2.3", r"medicalfacilities\(allo", r"beds$", r"", "sum"),
    ("anganwadis", "3.2", r"anganwadicent", r"angan?wa?dic", r"benef", "sum"),
    ("rain_actual", "4.4", r"rainfall", r"^total(annual)?actual(rainfall)?$|^annual.*actual|^actual(rainfall)?(total)?$", r"", "rain"),
    ("rain_normal", "4.4", r"rainfall", r"^total(annual)?normal(rainfall)?$|^annual.*normal|^normal(rainfall)?(total)?$", r"", "rain"),
    ("groundwater_nov", "4.5 4.6", r"groundwaterlevel", r"^nov.*groundwater", r"", "avg"),
    ("land_total", "5.2", r"landutili", r"geographicalarea", r"%|percent", "sum"),
    ("land_forest", "5.2", r"landutili", r"^forestarea", r"%|percent", "sum"),
    ("land_sown", "5.2", r"landutili", r"netareasown|netsown", r"%|percent", "sum"),
    ("land_cropped", "5.2", r"landutili", r"totalcropped", r"%|percent", "sum"),
    ("irrigated_net", "6.4", r"netareairrigated", r"total$", r"", "sum"),
    ("irrigated_gross", "6.4", r"netareairrigated", r"^grossarea", r"", "sum"),
    ("bank_branches", "14.3", r"bankbranches", r"total(banks)?$", r"population", "sum"),
    ("schools_primary", "17.2", r"wiseprimaryschools", r"(wise.*|^)total$", r"staff|students", "sum"),
    ("schools_upper_primary", "17.3", r"upperprimaryschools", r"(wise.*|^)total$", r"staff|students", "sum"),
    ("schools_high", "17.4", r"highschools(?!attach)", r"(wise.*|^)total$", r"staff|students", "sum"),
    ("colleges_junior", "17.7", r"wisejuniorcolleges", r"(wise.*|^)total$", r"staff|students", "sum"),
    ("police_stations", "19.1", r"policestations", r"^policestations$", r"", "sum"),
    ("crimes", "19.2", r"cognizablecrimes", r"^total$", r"", "sum"),
    ("ration_cards", "20.8", r"publicdistribution", r"rationcards.*total$|^total$", r"", "sum"),
    ("pensions", "20.14", r"sanctionofpensions", r"^total(pensions)?$", r"", "sum"),
    ("paddy_area", "5.4", r"areaundermajorprincipalcrops", r"^(paddy|rice).*total$", r"irrigated", "sum"),
    ("roads_km", "12.6 13.1", r"lengthofroads", r"total$|totallength", r"", "sum"),
]


def simple(s):
    s = s.lower().replace("&", "and").replace("(u)", "urban").replace("(r)", "rural")
    s = re.sub(r"\(.*?\)", lambda m: m[0][1:-1] if re.search("urban|rural|east|west|north|south|central", m[0]) else " ", s)
    s = re.sub(r"\b(mandal|h/o|mdl|m)\b", "", s)
    s = re.sub(r"[^a-z0-9]", "", s)
    s = s.replace("h", "").replace("w", "v").replace("z", "j").replace("oo", "u").replace("ee", "i").replace("ou", "u").replace("y", "i").replace("c", "k")
    return re.sub(r"(.)\1+", r"\1", s)


def same_place(a, b):
    a, b = (re.sub(r"urban|rural|municipality|town", "", re.sub(r"[^a-z]", "", x.lower().replace("(u)", "").replace("(r)", ""))) for x in (a, b))
    return fuzz.ratio(a, b) >= 88


def number(c):
    if c is None:
        return None
    c = c.strip().replace(",", "").replace(" ", "")
    if c in ("-", "--", "---", "Nil", "NIL", "nil", "–"):
        return 0.0
    return float(c) if re.fullmatch(r"-?\d+(\.\d+)?|-?\.\d+", c) else None


def load(src):
    src = Path(src); vols = collections.defaultdict(list); source = {}
    for f in sorted(src.glob("*.pkl"), key=lambda f: (f.name.rsplit("-", 1)[0], int(f.stem.rsplit("-", 1)[1]))):
        path, rows = pickle.loads(f.read_bytes())
        vols[Path(path).stem.replace("-2024", "")] += rows
        source[Path(path).stem.replace("-2024", "")] = path
    for vol, rows in vols.items():  # one volume prints its titles without "Table 1.3": take the first line that says what the table is
        if sum(bool(r["heads"]) for r in rows) < 20 and sum(bool(r["tables"]) for r in rows) > 50:
            import pymupdf
            doc = pymupdf.open(source[vol])
            for r in rows:
                lines = [" ".join(x.split()) for x in doc[r["page"] - 1].get_text().split("\n")]
                t = next((x for x in lines if re.search(r"(?i)wise.*(20\d\d|census|facilit|crimes|pension)|land util|rainfall|ground ?water", x) and len(x) > 20), "")
                if t:
                    r["heads"] = [(0, "", t)]
    return vols


def main(src, census, out):
    subs = json.load(open(census))["subs"]
    result, report, unknown = {}, [], collections.Counter()
    for vol, pages in load(src).items():
        cand = {m: simple(re.split(r" H/O", s["name"])[0]) for m, s in subs.items() if int(s["d"]) in V2D[vol]}
        exact = collections.defaultdict(list)
        for m, n in cand.items():
            exact[n].append(m)
        cache = {}
        alias = {}
        for a, b in ALIAS.items():
            if ALIAS_IN.get(a, vol) == vol:
                t = max(sorted(cand.items(), key=lambda kv: V2D[vol].index(int(subs[kv[0]]["d"]))), key=lambda kv: fuzz.ratio(simple(b), kv[1]))
                if fuzz.ratio(simple(b), t[1]) >= 80:
                    alias[simple(a)] = t[0]

        def who(cell):
            """mandal code, 'city:NAME' for a town mandal that was divided later, 'total', 'sub' or None"""
            if cell in cache:
                return cache[cell]
            t = re.sub(r"[^a-z]", "", cell.lower()); r = None
            if re.search(r"^(grand|district|dist)?total$|^totaldistrict$|^districtaverage$|^average$", t):
                r = "total"
            elif re.search(r"total|average|division|source|district|sector", t):
                r = "sub"
            elif len(t) > 2:
                n = simple(cell)
                bare = re.sub(r"(urban|rural)$", "", re.sub(r"[^a-z]", "", cell.lower().replace("(u)", "urban").replace("(r)", "rural")))
                if n in alias:
                    r = alias[n]
                elif n in exact:
                    r = sorted(exact[n], key=lambda m: V2D[vol].index(int(subs[m]["d"])))[0]
                else:
                    sc = sorted(((fuzz.ratio(n, x), m) for m, x in cand.items()), reverse=True)
                    if sc and sc[0][0] >= 84 and (len(sc) < 2 or sc[0][0] - sc[1][0] >= 4):
                        r = sc[0][1]
                    elif simple(bare) != n and simple(bare) in exact:  # "Tuni Urban": the town inside the mandal Tuni
                        r = exact[simple(bare)][0]
                    elif len([x for x in cand.values() if x.startswith(n) and re.search("urban|rural|east|vest|nort|sut|kentral|2", x[len(n):])]) >= 1 and len(n) > 4:
                        r = "city:" + n
            cache[cell] = r
            return r

        # table fragments with their number, title, headings
        frags, title, no = [], "", ""
        for p in pages:
            heads = sorted(p["heads"])
            for y, rows in p["tables"]:
                before = [h for h in heads if h[0] <= y + 40] or heads
                if before:
                    title, no = before[-1][2] or title, before[-1][1]
                rows = [[None if c is None else " ".join(c.split()) for c in r] for r in rows]
                hits = collections.Counter()
                for r in rows:
                    for j, c in enumerate(r[:7]):
                        if c and number(c) is None:
                            w = who(c)
                            if w and w not in ("total", "sub"):
                                hits[j] += 1
                if not hits:
                    continue
                # the mandal column has the most different names
                col = max(hits, key=lambda j: len({r[j] for r in rows if r[j] and who(r[j]) not in (None, "total", "sub")}))
                first = next((i for i, r in enumerate(rows) if r[col] and who(r[col]) not in (None, "total", "sub") and any(number(c) is not None for c in r[col + 1:])), None)
                if first is None:
                    continue
                top = [r for r in rows[:first] if sum(bool(c and re.fullmatch(r"\(?\d+\)?(\([A-Za-z]\))?", c)) for c in r) < 2
                       and not re.search(r"division|- ?\d+$", (r[0] or "") + (r[1] or "" if len(r) > 1 else ""), re.I)]
                head = []
                for j in range(len(rows[0])):
                    parts = []
                    for i, r in enumerate(top):
                        c = r[j]
                        if c is None and any(q[j] for q in top[i + 1:]) and not any(q[j] for q in top[:i]):
                            k = j
                            while k > 0 and r[k] is None:
                                k -= 1
                            c = r[k] if k > col else None
                        if c:
                            parts.append(c)
                    head.append(re.sub(r"\s+", " ", " ".join(parts)).lower().replace("- ", "").strip())
                frags.append((p["page"], no, re.sub(r"\s", "", title.lower()), [re.sub(r"\s", "", h) for h in head], rows[first:], col))

        got = result.setdefault(vol, {})
        # The recogniser misses many single zeros. In a scanned volume an empty cell counts as zero, and then only an exact sum is accepted.
        scan = vol in SCANS
        for key, nos, tpat, hpat, neg, how in SPECS:
            other = [t for k, n, t, *_ in SPECS if t != tpat]
            vals, city, total, seen, bad = {}, {}, None, [], None
            block, proven, refuted, rows_of = {}, set(), [], collections.Counter()

            def fits(numbers, printed):
                if not numbers:
                    return False
                if how == "sum":
                    return abs(sum(numbers) - printed) <= (1 if scan else max(1, 0.001 * printed)) and (sum(numbers) > 0 or not scan)
                mean = sum(numbers) / len(numbers)
                return abs(mean - printed) <= 0.03 * abs(mean) + 0.05 or abs(sum(numbers) - printed) <= 0.01 * abs(printed)
            for page, no, ti, head, rows, col in frags:
                if not (re.search(tpat, ti) or (no in nos.split() and not any(re.search(t, ti) for t in other))):
                    continue
                js = [j for j in range(col + 1, len(head)) if re.search(hpat, head[j]) and not (neg and re.search(neg, head[j]))]
                if how == "rain":  # only the page with the whole year
                    if any(re.search(r"jan|feb|mar\b|mar-|mar\.|mar'|apr|may|jun|jul|aug|sep|oct|nov|dec\b|dec-|dec'|dec\.", h) for h in head) or re.search(r"monsoon|winter|hot", ti):
                        continue
                if not js:
                    continue
                if len(js) > 1:
                    js = js[:1] if how != "sum" or key in ("hb_pop2011", "land_total", "hospitals", "irrigated_net", "schools_primary", "schools_upper_primary", "schools_high", "colleges_junior") else js
                    if len(js) > 1:
                        bad = f"several columns fit on page {page}"; continue
                j = js[0]; seen.append(page); here, last, label_of = set(), None, {}
                for r in rows:
                    lab = next((w for c in r[:col + 1] if c and number(c) is None and (w := who(c)) in ("total", "sub")), None)
                    w = lab or (who(r[col]) if r[col] else None)
                    v = number(r[j]) if j < len(r) else None
                    if scan and v is None and not (r[j] or "") and w not in ("total", "sub", None) and how == "sum":
                        v = 0.0
                    if w == "total":
                        total = v if v is not None else total
                    elif w == "sub" and v is not None and block:
                        if fits(list(block.values()), v):
                            proven |= set(block)
                        else:
                            refuted.append(f"{sum(block.values()):.0f}/{v:.0f}")
                        block = {}
                    elif w is None and v is not None and r[col]:
                        unknown[vol, r[col]] += 1
                    elif w and w != "sub":
                        if v is None and r[j] is None and last:  # one cell for two mandals: the figure belongs to both together
                            joined = vals.pop(last, None)
                            if joined is not None:
                                city["city:" + last + "+" + w] = joined
                            continue
                        if v is None:
                            if (r[j] or "") == "" and key == "groundwater_nov":
                                continue
                            bad = f"page {page}: cell not readable"; continue
                        if w.startswith("city:"):
                            city[w + "|" + r[col]] = city.get(w + "|" + r[col], 0) + v
                        elif w in here:  # town and country part of the same mandal
                            if not same_place(label_of[w], r[col]):
                                bad = f"page {page}: two names for one mandal: {label_of[w]} / {r[col]}"
                            vals[w] += v
                        elif w in vals and vals[w] != v:
                            bad = f"page {page}: a mandal twice"
                        else:
                            vals[w] = v
                        rows_of[w, page] += 1
                        here.add(w); last = w; label_of[w] = r[col]
                        block[w] = block.get(w, 0) + v
            # a column of constituencies looks like a column of mandals: then the same name stands in many rows, or most mandals are missing
            listed = len(got.get("hb_pop2011", {}).get("mandals", {}))
            if not bad and seen and key != "hb_pop2011" and listed and len(vals) + (5 if city else 0) < 0.85 * listed:
                partial = len(vals)
                bad = f"only {partial} of {listed} mandals"
            if not bad and max(rows_of.values(), default=0) > 2:
                bad = "one name stands in many rows"
            if not seen:
                report.append((vol, key, "not found", 0)); continue
            n = len(vals) + len(city)
            allv = list(vals.values()) + list(city.values())
            whole = False
            if not bad:
                if total is not None and fits(allv, total):
                    whole = True
                elif proven:  # no district total, or a wrong one: keep the mandals whose division total is right
                    kept = {m: v for m, v in vals.items() if m in proven}
                    whole = len(kept) == len(vals) and not city and not refuted
                    if not whole:
                        report.append((vol, key, f"kept {len(kept)} of {n} mandals, division totals wrong {refuted}", n))
                    vals = kept if not whole else vals
                    if not whole:
                        got[key] = {"pages": seen, "total": None, "mandals": vals, "city": {}, "whole": False}
                        continue
                elif total is None:
                    bad = "no printed total"
                else:
                    bad = f"sum {sum(allv):.0f}, mean {sum(allv) / max(1, len(allv)):.1f}, printed {total:.1f}"
            report.append((vol, key, bad or "ok", n))
            if not bad:
                got[key] = {"pages": seen, "total": total, "mandals": vals, "city": city, "whole": True}
    json.dump(result, open(out, "w"), indent=0)
    by = collections.defaultdict(dict)
    for vol, key, r, n in report:
        by[key][vol] = "ok" if r == "ok" else r
    for key, d in by.items():
        print(f"{key}: ok in {sum(v == 'ok' for v in d.values())} of {len(d)};", "; ".join(f"{k[:9]}: {v}" for k, v in d.items() if v != "ok"))
    print("counts", {v: len(result[v].get("hb_pop2011", {}).get("mandals", {})) for v in result})
    print("unknown", [(v, c, n) for (v, c), n in unknown.most_common(80) if n >= 1][:80])


if __name__ == "__main__":
    main(*sys.argv[1:4])
