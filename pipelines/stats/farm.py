"""Crops, fish ponds, rain by season, animals and roads for Numbers -> out/stats/extra/farm.json

python farm.py CROP_REPORT.pdf ABSTRACT.pdf [MANDALS.json]        MANDALS.json comes from farm_tables.py and farm_mandals.py

District, 2024-25: Season and Crop Report. The report has 26 districts. The map has 28 of December 2026, so a figure is given only for the 16 districts whose
mandals are the same (SAME, found by build.py from the lists of mandals in the handbooks). The other 12 have no figure.
The column "Total" of paddy is misprinted in the report (page 167): it repeats the five-year average of the rabi season. Its state row is right and equals
kharif plus rabi, so the total here is that sum. Checked against the percentages which the same report prints on page 217.
Mandals, 2023-24: handbooks. A volume is used for a crop only if its mandals add up to the printed total (handbook.py) and that total is within
LIMIT of the Statistical Abstract 2024 (tables 4.6, 4.10, 4.12; total cropped area 4.4).
"""
import json, sys
from pathlib import Path
from farm_books import column, pages, table
import farm_lines, handbook

OUT = Path(__file__).resolve().parents[2] / "out"
SAME = [502, 506, 510, 511, 519, 520, 521, 523, 743, 744, 746, 748, 749, 751, 754, 755]
LIMIT, SMALL = .05, 100  # five per cent, or 100 hectares where a crop is rare
CROP, ABS, HB = "src:des-crops-2025", "src:des-abstract-2024", "src:des-handbooks-2024"
T = lambda en, te: {"en": en, "te": te}  # noqa: E731


def m(key, en, te, unit, source, as_of, period, note, fmt="0", method=None, levels=("state", "district"), group="land"):
    r = {"key": key, "label": T(en, te), "unit": unit, "group": group, "levels": list(levels), "as_of": as_of, "source": source, "better": "none", "format": fmt,
         "kind": "estimated" if method else "official", "period": T(*period)}
    if note:
        r["note"] = T(*note)
    if method:
        r["method"] = method
    return r


NAMES = {"paddy": ("Paddy", "వరి"), "groundnut": ("Groundnut", "వేరుశనగ"), "cotton": ("Cotton", "పత్తి"), "chilli": ("Chilli", "మిర్చి"), "maize": ("Maize", "మొక్కజొన్న"),
         "mango": ("Mango", "మామిడి")}
Y25 = ("June 2024 to May 2025", "జూన్ 2024 నుంచి మే 2025 వరకు")
Y24 = ("2023-24", "2023-24")
TWICE = ("Out of every 100 hectares sown in the year. A field sown twice counts twice.", "ఏడాదిలో సాగైన ప్రతి 100 హెక్టార్లలో. రెండు పంటలు వేసిన పొలం రెండుసార్లు లెక్కలోకి వస్తుంది.")
OLD = (" The report uses the 26 old districts: 12 districts whose borders changed have no figure.", " నివేదికలో పాత 26 జిల్లాలే ఉన్నాయి: సరిహద్దులు మారిన 12 జిల్లాలకు లెక్కలు లేవు.")


def districts(rep, ab):
    p = lambda n: rep[n - 1]; a = lambda n: ab[n - 1]  # noqa: E731
    kharif, rabi = column(p(174), "Paddy", 6, 0), column(p(174), "Paddy", 6, 2)
    printed = table(p(174), "Paddy", 6)[0][4]
    assert abs(kharif[0] + rabi[0] - printed) <= 1
    ha = {"paddy": {c: kharif[c] + rabi[c] for c in kharif}, "groundnut": column(p(208), "Groundnut", 6, 4), "cotton": column(p(206), "Cotton", 7, 5),
          "chilli": column(p(204), "Chillies", 7, 1), "maize": column(p(178), "Maize", 6, 4), "mango": column(p(198), "Mango", 6, 2)}
    total = column(p(112), "Classification of geographical area", 8, 6); fish = column(p(112), "Classification of geographical area", 8, 2)
    area = column(p(110), "Classification of Geographical area", 9, 0)
    share = {k: {c: 100 * v[c] / total[c] for c in v} for k, v in ha.items()}
    for k, page, i in (("paddy", 224, 0), ("cotton", 227, 2), ("groundnut", 228, 2)):  # the report prints these percentages itself
        t = table(p(page), "Percentages of area under principal crops", 6)
        far = {c: (round(share[k][c], 2), t[c][i]) for c in t if abs(share[k][c] - t[c][i]) > .011}
        print(f"share of {k} against the printed percentage: {len(t) - len(far)} of {len(t)} agree", far)
        assert not {c for c in far if c in SAME or not c}, far
    rain, year = table(p(103), "Monsoon- wise Rainfall", 9), table(p(104), "District- wise Rainfall", 6)
    for c, r in rain.items():
        off = [abs(100 * (r[i] / r[i + 1] - 1) - r[i + 2]) for i in (0, 3)]
        parts = [abs(r[0] + r[3] + r[6] + year[c][0] - year[c][3]), abs(r[1] + r[4] + r[7] + year[c][1] - year[c][4])]
        if max(off) > .11 or max(parts) > .25:
            print("RAIN DOES NOT FIT", c, r, year[c], off, parts)
            assert c not in SAME and c
    print("rain: deviations and the sum of the four seasons compared with the printed year")
    animals, birds = column(a(252), "6.5", 5, 1), column(a(252), "6.5", 5, 4)
    column(a(346), "11.4", 5, 4)  # length of roads: only the check; the figures are in the main table (regroup.py)
    cols, metrics = {}, []

    def add(metric, get):
        metric["note"] = {l: (metric.get("note", {}).get(l, "") + OLD[i]).strip() for i, l in enumerate(("en", "te"))}
        metrics.append(metric); cols[metric["key"]] = get
    for k, (en, te) in NAMES.items():
        add(m(f"{k}_share", f"{en}: share of the sown land", f"సాగు భూమిలో {te} వాటా", "%", CROP, "2025-05-31", Y25, TWICE, "0.0",
              f"{en} area divided by the total cropped area, both from the Season and Crop Report 2024-25."), lambda c, k=k: round(share[k][c], 1))
    for k, (en, te) in NAMES.items():
        add(m(f"{k}_ha", f"{en}: area", f"{te} విస్తీర్ణం, 2024-25", "ha", CROP, "2025-05-31", Y25, None, "0",
              "Kharif and rabi area of the Season and Crop Report 2024-25 added together, because the printed total of the districts is a misprint." if k == "paddy" else None),
            lambda c, k=k: round(ha[k][c]))
    add(m("fish_share", "Fish and prawn ponds: share of all land", "మొత్తం భూమిలో చేపలు, రొయ్యల చెరువుల వాటా", "%", CROP, "2025-05-31", Y25, None, "0.0",
          "Area under fish and prawn culture divided by the geographical area, both from the land-use table of the Season and Crop Report 2024-25."),
        lambda c: round(100 * fish[c] / area[c], 1))
    add(m("fish_ha", "Fish and prawn ponds: area", "చేపలు, రొయ్యల చెరువుల విస్తీర్ణం", "ha", CROP, "2025-05-31", Y25, None), lambda c: round(fish[c]))
    for key, i, en, te, day, per in (("sw", 0, "South-west monsoon", "నైరుతి రుతుపవనాల", "2024-09-30", ("June to September 2024", "జూన్ నుంచి సెప్టెంబర్ 2024 వరకు")),
                                     ("ne", 3, "North-east monsoon", "ఈశాన్య రుతుపవనాల", "2024-12-31", ("October to December 2024", "అక్టోబర్ నుంచి డిసెంబర్ 2024 వరకు"))):
        add(m(f"rain_{key}", f"{en}: rain", f"{te} వర్షం", "mm", CROP, day, per, None), lambda c, i=i: round(rain[c][i], 1))
        add(m(f"rain_{key}_normal", f"{en}: normal rain", f"{te} సాధారణ వర్షం", "mm", CROP, day, per, ("The usual rain of these months, as the state prints it.", "ఈ నెలల్లో సాధారణంగా కురిసే వర్షం (ప్రభుత్వ లెక్క).")),
            lambda c, i=i: round(rain[c][i + 1], 1))
        add(m(f"rain_{key}_change", f"{en}: more or less rain than normal", f"{te} వర్షం: సాధారణం కంటే ఎక్కువ లేదా తక్కువ", "%", CROP, day, per,
              ("Minus means less rain than normal.", "మైనస్ అంటే సాధారణం కంటే తక్కువ వర్షం.")), lambda c, i=i: round(rain[c][i + 2], 1))
    add(m("livestock_2019", "Farm animals", "పశువులు, గొర్రెలు, మేకలు", "animals", ABS, "2019", ("Livestock census 2019", "పశుగణన 2019"),
          ("Cattle, buffaloes, sheep, goats and other farm animals; no dogs, rabbits or poultry.", "ఆవులు, గేదెలు, గొర్రెలు, మేకలు మొదలైనవి; కుక్కలు, కుందేళ్లు, కోళ్లు లెక్కలో లేవు.")),
        lambda c: round(animals[c]))
    add(m("poultry_2019", "Poultry", "కోళ్లు, ఇతర పెంపుడు పక్షులు", "birds", ABS, "2019", ("Livestock census 2019", "పశుగణన 2019"), None), lambda c: round(birds[c]))
    codes = sorted(int(u["id"][2:]) for u in json.loads((OUT / "units/districts.json").read_text("utf-8"))["units"])
    keys = list(cols)
    return metrics, {"state": {"metrics": keys, "units": ["s:28"], "values": [[cols[k](0) for k in keys]]},
                     "district": {"metrics": keys, "units": [f"d:{c}" for c in codes], "values": [[cols[k](c) if c in SAME else None for k in keys] for c in codes]}}


NOT_TRUSTED = set()  # the crop table of YSR is sound: food + other crops = gross area in every mandal (farm_lines.py), though other tables of the volume are not
OTHER_YEAR = {"Kakinada"}  # its crop table is the kharif season of 2024-25 (86,538 ha of paddy, the same as in the crop report), not the year 2023-24


# Manyam, table 5.4 (PDF page 88) does not come out of the reader; read by eye. It equals 5.2 (page 76) in 13 mandals, but Kurupam and Palakonda change places.
# 5.4 is right for the crops: food + non-food crops = 8,278 + 370 = 8,648 in Kurupam, 7,773 + 1,013 = 8,786 in Palakonda. (gross, net)
READ_BY_EYE = {"ParvathipuramManyam": {"4809": (8648, 6814), "4784": (8786, 8674)}}


def mandals(ab, path, metrics, matrix):
    a = lambda n: ab[n - 1]  # noqa: E731
    book = {"paddy": column(a(176), "AREA AND OUT", 8, 0), "maize": column(a(177), "4.6", 8, 0), "groundnut": column(a(182), "OIL SEEDS", 10, 0),
            "chilli": column(a(186), "Chillies", 6, 0), "cotton": column(a(187), "Cotton", 6, 0), "cropped": column(a(175), "FOOD AND NON", 3, 2)}
    units = json.loads((OUT / "units/mandals.json").read_text("utf-8"))["units"]
    name = {u["id"][2:]: u["name"]["en"] for u in units}; home = {u["id"][2:]: int(u["parent"][2:]) for u in units}
    got, city, joined, listed = {k: {} for k in book}, {k: {} for k in book}, {k: set() for k in book}, set()
    no_share, paddy_ok = set(), []
    size = lambda x: sum(x["mandals"].values()) + sum(x["city"].values())  # noqa: E731
    for vol, keys in json.loads(Path(path).read_text()).items():
        # Total cropped area: table 5.4 ("gross area sown") before table 5.2. Ananthapuramu prints the column of 5.2 against the wrong mandals and Manyam swaps
        # Kurupam and Palakonda there; the totals are the same, so no sum can show it. 5.4 is used if its total is that of 5.2 or of the abstract.
        old, g = keys.get("land_cropped"), keys.get("gross_54"); net, table_no = keys.get("land_net"), "5.2"
        if g and g["whole"] and (old and old["whole"] and abs(size(g) - size(old)) <= 1 or abs(size(g) - book["cropped"][handbook.V2D[vol][0]]) <= 1
                               or vol in farm_lines.FIXED and abs(size(g) / book["cropped"][handbook.V2D[vol][0]] - 1) <= LIMIT):
            differ = [f"{name[c]} {old['mandals'][c]:.0f} -> {v:.0f}" for c, v in g["mandals"].items() if old and old["whole"] and c in old["mandals"] and old["mandals"][c] != v]
            print(f"cropped area {vol}: table 5.4, different from 5.2 in {len(differ)} mandals", "; ".join(differ))
            keys["land_cropped"], net, table_no = g, keys.get("net_54") or net, "5.4"
        else:
            print(f"cropped area {vol}: table 5.2 ({'5.4 not read' if not g else f'total of 5.4 is {size(g):.0f}'})")
            if vol == "Ananthapuramu":
                keys.pop("land_cropped", None)
        if net and keys.get("land_cropped"):
            for c, (gross, sown) in READ_BY_EYE.get(vol, {}).items():
                print(f"cropped area {vol}: {name[c]} {keys['land_cropped']['mandals'][c]:.0f} -> {gross} (table 5.4)")
                keys["land_cropped"]["mandals"][c], net["mandals"][c] = gross, sown
            bad = [c for c, v in keys["land_cropped"]["mandals"].items() if v < net["mandals"].get(c, 0)]
            no_share |= set(bad)
            print(f"   {table_no}: compared with net sown in {len(net['mandals'])} mandals; smaller, so no shares:", [name[c] for c in bad])
        elif keys.get("land_cropped"):
            print(f"   {table_no}: net sown not read, not compared")
        d = handbook.V2D[vol][0]; listed |= set(keys.get("hb_pop2011", {}).get("mandals", {}))
        for k in book:
            x = keys.get("land_cropped" if k == "cropped" else k)
            if vol in OTHER_YEAR and k != "cropped":
                continue
            if vol in NOT_TRUSTED or not x:
                print(f"mandals {vol} {k}: {'volume not trusted' if vol in NOT_TRUSTED else 'not read, or the sums are wrong'}"); continue
            t = sum(x["mandals"].values()) + sum(x["city"].values())
            ok = x["whole"] and (abs(t / book[k][d] - 1) <= LIMIT if book[k][d] > SMALL / LIMIT else abs(t - book[k][d]) <= SMALL)
            if not ok or t != book[k][d]:
                print(f"mandals {vol} {k}: {len(x['mandals'])} mandals, sum {t:.0f}, abstract {book[k][d]:.0f}: {'used' if ok else 'NOT USED'}")
            if ok:
                paddy_ok += [vol] if k == "paddy" else []
                got[k].update(x["mandals"])
                for label, v in x["city"].items():
                    n = label[5:].split("|")[0]
                    fit = [c for c in name if home[c] in handbook.V2D[vol] and handbook.simple(name[c]).startswith(n)]
                    if len(fit) == 1 and "+" not in n:  # one mandal with a longer name today
                        got[k][fit[0]] = v; continue
                    city[k][d] = city[k].get(d, 0) + v  # a town that is two mandals today, or one printed figure for two mandals
                    joined[k] |= set(n.split("+")) if "+" in n else set()
    Path(path).with_name("paddy_books.json").write_text(json.dumps(paddy_ok))  # for regroup.py: books whose paddy table may be used
    split = {c for c, n in name.items() if n in ("Adoni", "Y. Ramavaram")}; assert len(split) == 2
    new = {c for c in name if c not in listed}

    def whole(k, d):
        """sum of today's mandals; None if one is missing. A mandal made after the books is inside another one: in `city`, or in the mandal it was cut from"""
        ms = [c for c in home if home[c] == d]; lack = [c for c in ms if c not in got[k] and c not in joined[k]]
        if any(c not in new for c in lack) or lack and d not in city[k] and not any(c in split for c in ms):
            return None
        return sum(got[k][c] for c in ms if c in got[k]) + city[k].get(d, 0)
    keys, get = [], {}
    crops = [k for k in book if k != "cropped"]
    for k in crops:
        en, te = NAMES[k]
        metrics.append(m(f"{k}_share_2023", f"{en}: share of the sown land, 2023-24", f"సాగు భూమిలో {te} వాటా, 2023-24", "%", HB, "2024-03-31", Y24, TWICE, "0.0",
                         f"{en} area divided by the total cropped area, both from the District Handbooks 2024. A district is the sum of its mandals.", ("district", "mandal")))
        get[metrics[-1]["key"]] = lambda f, k=k: None if f(k) is None or not f("cropped") or f("cropped") < 100 or f(k) > f("cropped") else round(100 * f(k) / f("cropped"), 1)
    for k in crops[1:]:  # paddy by mandal is in the main table already
        en, te = NAMES[k]
        metrics.append(m(f"{k}_ha_2023", f"{en}: area, 2023-24", f"{te} విస్తీర్ణం, 2023-24", "ha", HB, "2024-03-31", Y24, None, "0",
                         "Mandals: as printed in the District Handbooks 2024; districts: our sum of the mandals.", ("district", "mandal")))
        get[metrics[-1]["key"]] = lambda f, k=k: None if f(k) is None else round(f(k))
    keys = list(get)
    codes = [int(u[2:]) for u in matrix["district"]["units"]]
    for i, d in enumerate(codes):
        matrix["district"]["values"][i] += [get[k](lambda x, d=d: whole(x, d)) for k in keys]
    matrix["district"]["metrics"] = matrix["district"]["metrics"] + keys
    rows = {c: [None if c in no_share and "_share_" in k else get[k](lambda x, c=c: got[x].get(c)) for k in keys] for c in sorted(name, key=int) if c not in split}
    rows = {c: r for c, r in rows.items() if any(v is not None for v in r)}
    matrix["mandal"] = {"metrics": keys, "units": ["m:" + c for c in rows], "values": list(rows.values())}
    for k in crops:  # today's districts against the books, where the borders are the same
        for d in SAME:
            w = whole(k, d)
            assert w is None or abs(w - book[k][d]) <= max(SMALL, LIMIT * book[k][d]), (k, d, w, book[k][d])
    for j, k in enumerate(keys):
        have = [d for i, d in enumerate(codes) if matrix["district"]["values"][i][len(matrix["district"]["metrics"]) - len(keys) + j] is not None]
        print(f"{k}: {sum(r[j] is not None for r in rows.values())} mandals, {len(have)} districts; without: {[d for d in codes if d not in have]}")
    over = [(name[c], k) for k in crops for c, v in got[k].items() if c in got["cropped"] and v > got["cropped"][c]]
    print("crop larger than the whole cropped area (share left out):", over)


if __name__ == "__main__":
    rep, ab = pages(sys.argv[1]), pages(sys.argv[2])
    metrics, matrix = districts(rep, ab)
    if len(sys.argv) > 3:
        mandals(ab, sys.argv[3], metrics, matrix)
    dump = lambda p, x: p.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")), "utf-8")  # noqa: E731
    dst = OUT / "stats/extra"
    for level in ("district", "mandal"):  # what this run changed
        if (dst / "farm.json").exists() and level in matrix:
            o = json.loads((dst / "farm.json").read_text("utf-8"))["matrix"].get(level, {"units": [], "metrics": [], "values": []})
            was = {(u, k): v for u, r in zip(o["units"], o["values"]) for k, v in zip(o["metrics"], r)}; names = {}
            for f in ("districts", "mandals"):
                names |= {u["id"]: u["name"]["en"] for u in json.loads((OUT / f"units/{f}.json").read_text("utf-8"))["units"]}
            for u, r in zip(matrix[level]["units"], matrix[level]["values"]):
                d = [f"{k} {was.get((u, k))} -> {v}" for k, v in zip(matrix[level]["metrics"], r) if was.get((u, k)) != v]
                if d:
                    print("changed:", names[u], "; ".join(d))
    dump(dst / "farm.json", {"metrics": metrics, "matrix": matrix})
    dump(dst / "index.json", sorted({*json.loads((dst / "index.json").read_text("utf-8")), "farm.json"}))
    print(len(metrics), "metrics", (dst / "farm.json").stat().st_size, "bytes")
