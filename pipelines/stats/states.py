"""Figures of all states and union territories.

python states.py ABSTRACT_TABLES.json PROJECTION.txt RBI_TABLE9.txt OUT.json
Counts are repaired and checked by persons = men + women; the projection of two papers is compared.
"""
import json, re, sys

CODE = {"jammukashmir": 1, "himachalpradesh": 2, "punjab": 3, "chandigarh": 4, "uttarakhand": 5, "haryana": 6, "delhi": 7, "nctofdelhi": 7, "rajasthan": 8,
        "uttarpradesh": 9, "bihar": 10, "sikkim": 11, "arunachalpradesh": 12, "nagaland": 13, "manipur": 14, "mizoram": 15, "tripura": 16, "meghalaya": 17,
        "assam": 18, "westbengal": 19, "jharkhand": 20, "odisha": 21, "chhattisgarh": 22, "madhyapradesh": 23, "gujarat": 24, "damandiu": 25,
        "dadranagarhaveli": 26, "maharashtra": 27, "andhrapradesh": 28, "karnataka": 29, "goa": 30, "lakshadweep": 31, "lakshwadweep": 31, "kerala": 32,
        "tamilnadu": 33, "puducherry": 34, "andamannicobarislands": 35, "telangana": 36, "ladakh": 37, "dadranagarhavelianddamananddiu": 38, "allindia": 0}


def code(s):
    s = re.sub(r"[^a-z]", "", re.sub(r"\(.*?\)", "", (s or "").lower().replace("&", "")))
    return CODE.get(s)


def num(c):
    c = (c or "").replace(",", "").replace(" ", "").rstrip(".")
    return float(c) if re.fullmatch(r"-?\d+(\.\d+)?", c) else (0.0 if c == "-" else None)


def main(abstract, projection, rbi, out):
    ab = json.load(open(abstract))
    rows = lambda t: [(code(r[1] or r[0]), r) for _, tb in ab[t] for x in tb for r in x if code(r[1] or r[0]) is not None]  # noqa: E731
    res, log = {c: {} for c in CODE.values()}, []

    def three(name, t, a):
        for c, r in rows(t):
            p, m, f = (num(x) for x in r[a:a + 3])
            if None in (p, m, f) or p != m + f:
                # one of the three is printed wrong; the total row and the other tables decide
                log.append((t, name, r[1] or r[0], r[a:a + 3]))
            res[c][name] = (p, m, f)
    three("pop", "27.1", 4); three("rural", "27.2", 2); three("urban", "27.2", 5); three("lit", "27.3", 5); three("sc", "27.4", 2); three("st", "27.4", 5)
    for c, r in rows("27.1"):
        res[c]["area"], res[c]["sexratio"] = num(r[2]), num(r[7])
    for c, r in rows("27.3"):
        res[c]["literacy"], res[c]["literacy_f"] = num(r[8]), num(r[10])
        a = num(r[8]); m, f = num(r[9]), num(r[10])
        assert f < a < m, r
    for c, r in rows("27.45"):
        res[c]["imr"] = num(r[5])
    for c in res:
        x = res[c]
        if "pop" in x:
            p, m, f = x["pop"]
            alt = [sum(v) for v in zip(x["rural"], x["urban"])]  # second printing of the same count
            if p != m + f:
                assert alt[0] == alt[1] + alt[2], (c, x["pop"], alt)
                log.append(("repaired by table 27.2", c, x["pop"], alt)); x["pop"] = tuple(alt)
            elif alt[0] != p:
                log.append(("27.1 and 27.2 differ", c, x["pop"], alt))
            sr = x["pop"][2] / x["pop"][1] * 1000
            if abs(sr - x["sexratio"]) > 1:
                log.append(("sex ratio", c, sr, x["sexratio"]))
    total = sum(x["pop"][0] for c, x in res.items() if c and "pop" in x)
    print("states add up to", total, "all India printed", res[0]["pop"][0])

    # official projection, table 11: blocks of three areas with persons, men, women
    lines = open(projection, encoding="utf-8").read().splitlines()
    s = next(i for i, l in enumerate(lines) if "projected total population by sex as on 1st july" in l.lower() and i > 1000)
    e = next(i for i, l in enumerate(lines) if "projected urban population by sex as on 1st july" in l.lower() and i > s)
    head, prj = None, {}
    for l in lines[s:e]:
        cells = [c for c in re.split(r"\s{2,}", l.strip()) if c]
        cs = [code(c) if code(c) is not None else (0 if c.strip().upper() == "INDIA" else None) for c in cells]
        if cells and l.strip().isupper() and ("ARUNACHAL" in cells or cells == ["PRADESH"]):
            cells, cs = ["ARUNACHAL PRADESH"], [12]  # printed in two lines, the other two names between them
            head = [12] + [c for c in (head or []) if c in (13, 14)]
        elif cells and all(c is not None for c in cs) and l.strip().isupper():
            head = cs if not (head == [12] and cs == [13, 14]) else [12, 13, 14]
        if "DAMAN & DIU" in l and "GOA" in l:
            head = [25, 26, 30]  # Daman and Diu, Dadra and Nagar Haveli (printed in three lines), Goa
        if "LAKSHADWEEP" in l and "PUDUCHERRY" in l:
            head = [31, 34, 35]
        m = re.match(r"\s*(2011|2016|2021|2026|2031|2036)\b(.*)", l)
        if m and head:
            v = [num(x) for x in m[2].split()]
            if not v:
                continue
            if l.lstrip().startswith("20") and len(v) != 3 * len(head):
                raise SystemExit(f"{l} {head}")
            for i, c in enumerate(head):
                assert abs(v[3 * i] - v[3 * i + 1] - v[3 * i + 2]) <= 2, (c, l)
                prj.setdefault(c, {})[int(m[1])] = v[3 * i]
    print("projection of", len(prj), "areas")
    other = {}
    for (_, tb), years in zip([p for p in ab["27.49"] if any(p[1])], ((2011, 2016), (2021, 2026), (2031, 2036))):
        for x in tb:
            for r in x:
                c = code(r[1] or r[0])
                if c is not None:
                    other.setdefault(c, {}).update({years[0]: num(r[2]), years[1]: num(r[5])})
    for c in prj:
        d = {y: (prj[c].get(y), other[c].get(y)) for y in (2011, 2016, 2021, 2026, 2031, 2036) if prj[c].get(y) != other[c].get(y)}
        if d:
            print("projection differs (report, state abstract)", c, d)
        res[c]["projection"] = prj[c]; res[c]["projection_abstract"] = other[c]

    # Reserve Bank, table 9 of the Handbook on the Indian Economy 2025-26
    names, inc = None, {}
    for l in open(rbi, encoding="utf-8"):
        l = l.strip()
        if l.startswith("State / Union Territory"):
            t = re.sub(r"[^a-z ]", "", l.lower().replace("state / union territory", "").replace("&", "").replace("all- india per capita nni", "allindia"))
            t = t.replace(" ", ""); names = []
            while t:
                k = max((k for k in CODE if t.startswith(k)), key=len); names.append(CODE[k]); t = t[len(k):]
            base = None
        if "Base" in l:
            base = l
        m = re.match(r"(20\d\d-\d\d) (.*)", l)
        if m and names and base and "2011-12" in base:
            v = m[2].split(); assert len(v) == len(names), (l, names)
            for c, x in zip(names, v):
                if num(x) and x != ".":
                    inc.setdefault(c, {})[m[1]] = num(x)
    for c in inc:
        res[c]["income"] = inc[c]
    print("income of", len(inc), "areas; 2024-25:", sum("2024-25" in v for v in inc.values()), "2025-26:", sum("2025-26" in v for v in inc.values()))
    for x in log:
        print("note", x)
    json.dump(res, open(out, "w"))


main(*sys.argv[1:5])
