"""Crop tables (5.4) which the ruled-table reader of handbook.py cannot name: the heading is a picture, or the mandal is missing on later pages of the table.

farm_mandals.py calls fixed(). For every column the page and the place were looked up by eye in the book: the first number after the name is column 0.
A column is used only if every mandal has a number and the mandals add up to the printed district total of that column.
lines: rows of `pdftotext -layout`; with "serial" the mandal comes from the serial number, whose name stands on the first page of the table.
cells: ruled cells of the page. A second check that a sum cannot give: food crops + other crops = gross area sown in every single mandal
(exact in all 36 mandals of YSR, all 31 of Chittoor and all 15 of Parvathipuram Manyam), so the rows of all pages stand in the same order.
Kakinada stays out: its table 5.4 prints only the kharif season, with the 86,538 hectares of paddy of kharif 2024-25 in the Season and Crop Report.
East Godavari: cotton and groundnut stay out, because the cell of Seethanagaram is empty there.
"""
import re, subprocess
import handbook

N = r"(?:-?\d[\d,]*(?:\.\d+)?|-|–)"
FIXED = {  # volume: (reader, page with the serial numbers or None, {key: (page, numbers in a row, which)})
    "Chittoor": ("lines", (75, 6), {"paddy": (75, 6, 2), "maize": (76, 9, 5), "chilli": (79, 9, 8), "cotton": (81, 9, 5), "groundnut": (81, 9, 8), "food": (81, 9, 2), "other": (85, 9, 2),
                                    "gross_54": (85, 9, 5), "net_54": (85, 9, 8)}),
    "YSRDistrict": ("lines", (109, 9), {"paddy": (109, 9, 2), "maize": (110, 9, 2), "chilli": (113, 9, 5), "cotton": (115, 9, 2), "groundnut": (115, 9, 5), "food": (114, 9, 8), "other": (118, 9, 8),
                                        "gross_54": (119, 6, 2), "net_54": (119, 6, 5)}),
    "ParvathipuramManyam": ("lines", None, {"paddy": (80, 6, 2), "maize": (81, 12, 5), "cotton": (85, 12, 2), "groundnut": (85, 12, 5), "food": (84, 12, 11), "other": (88, 9, 2),
                                            "gross_54": (88, 9, 5), "net_54": (88, 9, 8)}),
    "Visakhapatnam": ("lines", None, {"paddy": (106, 9, 2), "maize": (107, 9, 2), "chilli": (110, 9, 5), "cotton": (112, 9, 2), "groundnut": (112, 9, 5), "gross_54": (116, 6, 2), "net_54": (116, 6, 5)}),
    "AlluriSitaRamaraju": ("cells", None, {"chilli": (96, 9, 5), "groundnut": (98, 9, 5)}),
    "EastGodavari": ("cells", None, {"paddy": (103, 9, 2), "maize": (104, 9, 2), "chilli": (107, 9, 5), "gross_54": (113, 6, 2)})}
# East Godavari prints "Rajahmundry (Urban)" for no. 7 and once more "Urban" for no. 8, whose assembly seat is Rajahmundry Rural and which has 2,053 hectares of fields
SAME_NAME = {"EastGodavari": {"Rajahmundry (Urban)": "Rajamahendravaram Urban", "Rajamahendravaram Urban": "Rajamahendravaram Rural"}}


def num(c):
    c = (c or "").replace(",", "").replace(" ", "")
    return 0.0 if c in ("-", "–") else float(c) if re.fullmatch(r"-?\d+(\.\d+)?", c) else None


def names(vol, subs):
    """function: printed name -> mandal code, 'city:...', 'total', 'sub' or None (the same rules as handbook.py)"""
    from rapidfuzz import fuzz
    simple = handbook.simple; near = handbook.V2D[vol]
    cand = {m: simple(re.split(r" H/O", s["name"])[0]) for m, s in subs.items() if int(s["d"]) in near}
    first = {}
    for m in sorted(cand, key=lambda m: near.index(int(subs[m]["d"])), reverse=True):
        first[cand[m]] = m
    alias = {}
    for a, b in handbook.ALIAS.items():
        if handbook.ALIAS_IN.get(a, vol) == vol:
            m, n = max(sorted(cand.items(), key=lambda kv: near.index(int(subs[kv[0]]["d"]))), key=lambda kv: fuzz.ratio(simple(b), kv[1]))
            if fuzz.ratio(simple(b), n) >= 80:
                alias[simple(a)] = m
    own = {a: next(m for m, s in subs.items() if s["name"] == b) for a, b in SAME_NAME.get(vol, {}).items()}

    def who(cell):
        cell = " ".join(cell.split()); t = re.sub(r"[^a-z]", "", cell.lower())
        if cell in own:
            return own[cell]
        if re.search(r"^sub|division", t):
            return "sub"
        if "total" in t:
            return "total"
        if len(t) < 3:
            return None
        n = simple(cell); bare = simple(re.sub(r"(?i)\(?\b(u|r|urban|rural)\b\)?", "", cell))
        if n in alias or n in first:
            return alias.get(n) or first[n]
        sc = sorted(((fuzz.ratio(n, x), m) for m, x in cand.items()), reverse=True)
        if sc and sc[0][0] >= 84 and (len(sc) < 2 or sc[0][0] - sc[1][0] >= 4):
            return sc[0][1]
        if bare != n and bare in first:
            return first[bare]
        return "city:" + n if len(n) > 4 and any(x.startswith(n) and re.search("urban|rural|east|vest|nort|sut|kentral", x[len(n):]) for x in cand.values()) else None
    return who


def lines(text, n, who):
    """rows of a page: (serial number, mandal code or 'total'/'sub'/None, the last n numbers, printed name)"""
    out = []
    for x in text.split("\n"):
        m = re.search(r"((?:(?<=\s)|^)%s(?:\s+%s){%d})\s*$" % (N, N, n - 1), x)
        if not m or re.fullmatch(r"[\s\d()]*", x):
            continue
        ch = [c for c in re.split(r"\s{2,}|(?<=\d)\s", x[:m.start(1)].strip()) if c]
        lab = next(((w, c) for c in reversed(ch) if re.search("[A-Za-z]{3}", c) and (w := who(c))), (None, ""))
        out.append((int(ch[0]) if ch and ch[0].isdigit() else None, lab[0], [num(c) for c in m[1].split()], lab[1]))
    return out


def cells(page, n, who):
    out = []
    for t in page.find_tables().tables:
        for r in t.extract():
            if len(r) <= n:
                continue
            lab = next(((w, c) for c in reversed(r[:-n]) if c and re.search("[A-Za-z]{3}", c) and (w := who(c))), (None, ""))
            if lab[0]:
                out.append((None, lab[0], [num(c) for c in r[-n:]], " ".join(lab[1].split())))
    return out


def fixed(folder, subs):
    import pymupdf
    result = {}
    for vol, (how, serial, spec) in FIXED.items():
        pdf = f"{folder}/{vol}-2024.pdf"; who = names(vol, subs); doc = pymupdf.open(pdf)
        text = lambda p: subprocess.run(["pdftotext", "-layout", "-f", str(p), "-l", str(p), pdf, "-"], capture_output=True, timeout=60).stdout.decode("utf-8", "replace")  # noqa: B023,E731
        no = {s: w for s, w, _, _ in lines(text(serial[0]), serial[1], who) if s and w not in (None, "sub", "total")} if serial else None
        got = {}
        for key, (p, n, j) in spec.items():
            rows = lines(text(p), n, who) if how == "lines" else cells(doc[p - 1], n, who)
            vals, total, bad = {}, None, []
            for s, w, x, name in rows:
                if w == "total":
                    total = x[j]
                elif w != "sub":
                    w = no.get(s) if no else w
                    if w is None or w in vals or x[j] is None:
                        bad.append(name or str(s))
                    else:
                        vals[w] = x[j]
            ok = bool(vals) and not bad and total is not None and abs(sum(vals.values()) - total) <= 1 and (not no or set(vals) == set(no.values()))
            print(f"fixed {vol} {key}: page {p}, {len(vals)} mandals, sum {sum(vals.values()):.0f}, printed {total}: {'ok' if ok else 'NOT USED ' + str(bad[:4])}")
            if ok:
                got[key] = {"pages": [p], "total": total, "mandals": {m: v for m, v in vals.items() if m[:5] != "city:"}, "city": {f"{m}|{m[5:]}": v for m, v in vals.items() if m[:5] == "city:"}, "whole": True}
        full = lambda k: {**got[k]["mandals"], **got[k]["city"]}  # noqa: B023,E731
        if {"food", "other", "gross_54"} <= set(got):
            f, o, g = full("food"), full("other"), full("gross_54"); off = [m for m in g if abs(f[m] + o[m] - g[m]) > 1]
            print(f"fixed {vol}: food + other crops = gross area in {len(g) - len(off)} of {len(g)} mandals", off)
            if off:
                got = {}
        result[vol] = {k: v for k, v in got.items() if k not in ("food", "other")}
    return result
