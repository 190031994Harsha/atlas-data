"""Figures by mandal that build.py does not have, for the twelve districts whose borders changed on 31 December 2025 -> data/regrouped.json

python regroup.py FOLDER_WITH_HANDBOOKS WORK_FOLDER ABS26.json FARM_BOOKS.json
WORK_FOLDER keeps the pages already read. ABS26.json: result of abstract.read(). FARM_BOOKS.json: result of farm_mandals.py (paddy); run farm.py first.
after_build.py puts the result into out/stats, with our sums for the districts of today.

Every page and column below was looked up in the book. A table is used only if
1. every mandal of the book has a number and the mandals add up to the printed total of the old district, and
2. that total is within LIMIT of the Statistical Abstract 2024 for the same old district (both books come from the same office).
What fails is printed and stays "no data". Nothing is spread by area or by people.
"""
import json, pickle, re, sys
from collections import Counter
from pathlib import Path
import farm_lines, handbook, scan_grid

ROOT = Path(__file__).resolve().parents[2]
LIMIT = {"roads_length": .10, "schools": .07, "colleges_junior": .15, "hospital_beds": .15, "health_centres": .20, "anganwadis": .03}
# key -> volume -> (table, state of the figures, [(page, heading, which column of those that fit)]); "scan": read cell by cell from the picture
T = r"total\d*$"
P1, P2 = "2024-03-31", "2023-03-31"
SPEC = {
    "roads_length": {"AlluriSitaRamaraju": ("13", P1, [(202, T, -1)]), "Annamayya": ("13", P1, [(317, T, -1)]), "Chittoor": ("13.1", P2, [(212, T, -1)]),
                     "DRBRAmbedkarKonaseema": ("13", P1, [(218, T, -1)]), "Prakasam": ("13", P1, [(199, "scan", 4)]), "EastGodavari": ("13", P1, [(250, T, -1)]),
                     "SPSNellore": ("13.1", P1, [(244, T, -1)]), "Tirupati": ("13.1", P1, [(326, T, -1)]), "Bapatla": ("13.1", P1, [(231, T, -1)]), "YSRDistrict": ("13", P1, [(237, T, -1)])},
    "schools_primary": {"YSRDistrict": ("17.2", P1, [(258, T, 0)]), "SPSNellore": ("17.2", P1, [(267, T, 0)]), "Prakasam": ("17.2", P1, [(220, "scan", 5)]),
                        # Bapatla prints the private schools under "Total" and 0 under "private un-aided"; table 17.1 of the book has 18 + 1,031 + 52 + 41 + 0 + 83 = 1,225
                        "Bapatla": ("17.2", P1, [(254, r"schoolsstategovt|parishad|municipality|aided|^total10$", "all")]),
                        "AlluriSitaRamaraju": ("17.2", P1, [(217, T, 0)]), "Annamayya": ("17.2", P1, [(329, T, 0)]), "Tirupati": ("17.2", P1, [(339, T, 0)])},
    "schools_upper_primary": {"YSRDistrict": ("17.3", P1, [(259, T, 0)]), "SPSNellore": ("17.3", P1, [(268, T, 0)]), "Prakasam": ("17.3", P1, [(221, "scan", 5)]), "Bapatla": ("17.3", P1, [(255, T, 0)]),
                              "AlluriSitaRamaraju": ("17.3", P1, [(219, T, 0)]), "Annamayya": ("17.3", P1, [(331, T, 0)]), "Tirupati": ("17.3", P1, [(340, T, 0)])},
    "schools_high": {"YSRDistrict": ("17.4", P1, [(260, T, 0)]), "SPSNellore": ("17.4", P1, [(269, T, 0)]), "Prakasam": ("17.4", P1, [(222, "scan", 6)]), "Bapatla": ("17.4", P1, [(256, T, 0)]),
                     "AlluriSitaRamaraju": ("17.4", P1, [(221, T, 0)]), "Annamayya": ("17.4", P1, [(334, T, 0)]), "Tirupati": ("17.4", P1, [(341, T, 0)])},
    "colleges_junior": {"Chittoor": ("17.7", P1, [(227, T, 0)]), "Annamayya": ("17.7", P1, [(339, T, 0)]), "EastGodavari": ("17.7", P1, [(278, T, 0)]), "Bapatla": ("17.7", P1, [(259, T, 0)]),
                        "DRBRAmbedkarKonaseema": ("17.7", P1, [(241, T, 0)]), "YSRDistrict": ("17.7", P1, [(264, T, 0)]), "Prakasam": ("17.7", P1, [(225, "scan", 7)]),
                        "SPSNellore": ("17.7", P1, [(272, T, 0)]), "Tirupati": ("17.7", P1, [(344, T, 0)])},
    "hospital_beds": {"AlluriSitaRamaraju": ("2.1", P1, [(50, r"beds10$", 0)]), "Annamayya": ("2.1", P1, [(54, r"beds10$", 0)]), "Chittoor": ("2.1", P1, [(39, r"beds13$", 0)]),
                      "DRBRAmbedkarKonaseema": ("2.1", P1, [(63, r"beds10$", 0)]), "EastGodavari": ("2.1", P1, [(57, r"beds14$", 0)]), "SPSNellore": ("2.1", P1, [(61, r"beds14$", 0)]),
                      "Tirupati": ("2.1", P1, [(66, r"beds15$", 0)]), "Bapatla": ("2.1", P1, [(55, r"beds14$", 0)]), "YSRDistrict": ("2.1", P1, [(72, r"beds14$", 0)]), "Prakasam": ("2.1", P1, [(59, "scan", 0)])},
    # Ananthapuramu: build.py read table 2.3 (54 centres); table 2.1 prints 45 by mandal, exactly the figure of the abstract, so after_build.py puts 2.1 in its place
    "health_centres": {"Ananthapuramu": ("2.1", P1, [(55, r"primaryhealthcentres", 0)]), "EastGodavari": ("2.1", P1, [(56, r"primaryhealthcentres", 0)]), "Annamayya": ("2.1", P1, [(54, r"primaryhealthcentres", 0)]), "SPSNellore": ("2.1", P1, [(61, r"primaryhealthcentres", 0)]),
                       "Tirupati": ("2.1", P1, [(66, r"primaryhealthcentres", 0)]), "YSRDistrict": ("2.1", P1, [(71, r"primaryhealthcentres", 0)]), "Prakasam": ("2.1", P1, [(58, "scan", 7)])},
    "anganwadis": {"AlluriSitaRamaraju": ("3.2", P1, [(58, r"anganwadicentres", 0)]), "Annamayya": ("3.2", P1, [(68, r"anganwadicentres", 0)]), "Bapatla": ("3.2", P1, [(66, r"anganwadicentres", 0)]),
                   "SPSNellore": ("3.2", P1, [(73, r"anganwadicentres", 0)]), "Tirupati": ("3.2", P1, [(75, r"anganwadicentres", 0)]), "YSRDistrict": ("3.2", P1, [(81, r"anganwadicentres", 0)]), "Prakasam": ("3.2", P1, [(68, "scan", 0)])},
}
# livestock census 2012: cattle (3 columns), buffaloes (3), sheep, goats, horses, donkeys, camels, pigs, dogs, rabbits, poultry, in this order in every volume
LIVE = {"AlluriSitaRamaraju": (131, 132, 133), "Annamayya": (173, 174), "Chittoor": (116, 117, 118), "DRBRAmbedkarKonaseema": (139, 140), "EastGodavari": (152, 153), "Tirupati": (173, 174, 175, 176, 177),
        "Prakasam": (126, 127), "Kakinada": (135, 136), "Vizianagaram": (129, 130), "Krishna": (116, 117, 118, 119), "Palnadu": (134, 135), "SriSatyaSai": (121, 122)}
OWN = {"YSRDistrict": {"Jmdugu": "Jammalamadugu", "Jmudugu": "Jammalamadugu", "Proddatur urban": "Proddutur"}, "EastGodavari": {"Rajamahendravaram Urban": "Rajamahendravaram Urban", "Rajahmundry (Urban)": "Rajamahendravaram Urban"},
       "Prakasam": {"Ongoie": "Ongole", "Ongoie (Muncipality)": "Ongole"}}
ABS = {"roads_length": "roads_km"}


def columns(folder, work, vol, page, who):
    """columns of numbers of one page; tables of equal width on one page (one for each division) are read as one table"""
    f = work / f"{vol}_{page}.pkl"
    if f.exists():
        tables = [t for _, t in pickle.loads(f.read_bytes())[1]["tables"]]
    else:
        import pymupdf
        pg = pymupdf.open(f"{folder}/{vol}-2024.pdf")[page - 1]; tables = [t.extract() for t in pg.find_tables().tables]
        f.write_bytes(pickle.dumps((vol, {"tables": [(0, t) for t in tables]})))
    groups = []
    for t in tables:
        t = [[None if c is None else " ".join(c.split()) for c in r] for r in t]
        hits = Counter(j for r in t for j, c in enumerate(r[:7]) if c and farm_lines.num(c) is None and who(c) not in (None, "total", "sub"))
        if not hits:
            continue
        col = max(hits, key=lambda j: len({r[j] for r in t if r[j] and who(r[j]) not in (None, "total", "sub")}))
        first = next((i for i, r in enumerate(t) if r[col] and who(r[col]) not in (None, "total", "sub") and any(farm_lines.num(c) is not None for c in r[col + 1:])), 0)
        head = [re.sub(r"\s", "", "".join(t[i][j] or "" for i in range(first))).lower() for j in range(col + 1, len(t[0]))]
        body = [(next((w for c in r[:col + 1] if c and farm_lines.num(c) is None and (w := who(c)) in ("total", "sub")), None) or (who(r[col]) if r[col] else None), r[col], r[col + 1:]) for r in t[first:]]
        g = next((g for g in groups if len(g[0]) == len(head)), None)
        g[1].extend(body) if g else groups.append((head, body))
    out = []
    for head, body in groups:
        for j, h in enumerate(head):
            vals, total, bad = {}, None, []
            for w, name, cells in body:
                v = farm_lines.num(cells[j]) if j < len(cells) else None
                if w == "total":
                    total = v if v is not None else total
                elif w == "sub":
                    continue
                elif w is None:
                    if v is not None and name and re.search("[A-Za-z]{3}", name):
                        bad.append(name)
                elif v is None:
                    bad.append(name)
                else:
                    vals[w] = vals.get(w, 0) + v  # town and country part of one mandal
            if vals:
                out.append((h, vals, total, bad))
    return out


def fits(vals, total):
    return total is not None and abs(sum(vals.values()) - total) <= max(.06, .0001 * total)


def main(folder, work, abs26, farm):
    work = Path(work); work.mkdir(exist_ok=True)
    subs = {u["id"][2:]: {"name": u["name"]["en"], "d": u["parent"][2:]} for u in json.loads((ROOT / "out/units/mandals.json").read_text("utf-8"))["units"]}
    A = json.load(open(abs26)); result = {}; books = {}
    seen = {}

    def who_of(vol):
        if vol not in seen:
            w = farm_lines.names(vol, subs); own = {a: next((m for m, s in subs.items() if s["name"] == b), None) or w(b) for a, b in OWN.get(vol, {}).items()}; memo = {}
            seen[vol] = lambda c: own[c] if c in own else memo[c] if c in memo else memo.setdefault(c, w(c))
        return seen[vol]

    def one(vol, page, pat, which):
        who = who_of(vol)
        if pat == "scan":
            return scan_grid.column(folder, work, page, which, who)
        cs = [c for c in columns(folder, work, vol, page, who) if re.search(pat, c[0])]
        if which == "all":
            assert all(not c[3] and fits(c[1], c[2]) for c in cs) and len(cs) == 6, [c[0] for c in cs]
            return "sum of six columns", {m: sum(c[1][m] for c in cs) for m in cs[0][1]}, sum(c[2] for c in cs), []
        return cs[which]
    for key, vols in SPEC.items():
        for vol, (table, day, parts) in vols.items():
            page, pat, which = parts[0]
            try:
                _, vals, total, bad = one(vol, page, pat, which)
            except (IndexError, FileNotFoundError) as e:
                print(f"{key} {vol}: page {page} not read ({type(e).__name__})"); continue
            a = A.get(ABS.get(key, key), [{}])[0].get(str(handbook.V2D[vol][0])) if key != "colleges_junior" else COLLEGES.get(handbook.V2D[vol][0])
            s = sum(vals.values()); why = None
            if total is None and key == "colleges_junior" and vol == "Chittoor":
                total = 103  # page 227, last row, without the word "total"
            if key == "anganwadis" and vol == "Bapatla":
                total = a  # the book prints 2,540 under 25 mandals that make 1,888; the abstract prints 1,888
            if bad or not fits(vals, total):
                why = f"sum {s:g}, printed {total}, not read: {bad[:4]}"
            elif a and abs(s / a - 1) > LIMIT[key]:
                why = f"the book has {s:g}, the abstract {a:g} for the same old district"
            print(f"{key} {vol}: table {table}, page {page}, {len(vals)} mandals, sum {s:g}, abstract {a}: {'NOT USED, ' + why if why else 'ok'}")
            if not why:
                books.setdefault(key, {})[vol] = {"table": table, "page": page, "as_of": day, "total": round(total, 2), "abstract": a, "mandals": vals}
            else:
                result.setdefault("not_used", {}).setdefault(key, {})[vol] = why
    # schools: three tables together, and their sum against the abstract
    for vol in list(books.get("schools_high", {})):
        ks = ("schools_primary", "schools_upper_primary", "schools_high"); a = A["schools"][0][str(handbook.V2D[vol][0])]
        have = all(vol in books.get(k, {}) for k in ks); s = sum(books[k][vol]["total"] for k in ks) if have else None
        ok = have and abs(s / a - 1) <= LIMIT["schools"]; print(f"schools {vol}: {s}, abstract {a:g}: {'ok' if ok else 'NOT USED'}")
        if ok:
            books.setdefault("schools", {})[vol] = {"table": "17.2, 17.3, 17.4", "page": books["schools_primary"][vol]["page"], "as_of": P1, "total": s, "abstract": a,
                                                    "mandals": {m: sum(books[k][vol]["mandals"][m] for k in ks) for m in books["schools_high"][vol]["mandals"]}}
        else:
            books["schools_high"].pop(vol)
    for k in ("schools_primary", "schools_upper_primary"):
        books.pop(k, None)
    for vol, ps in LIVE.items():
        who = who_of(vol); cs = []
        try:
            for i, p in enumerate(ps):
                cs += [c for c in (scan_grid.columns(folder, work, p, who) if vol == "Prakasam" else columns(folder, work, vol, p, who))]
        except FileNotFoundError:
            continue
        bad = [c[0][-20:] for c in cs if c[3] or not fits(c[1], c[2])]
        ok = len(cs) == 15 and not bad and len({frozenset(c[1]) for c in cs}) == 1 and "poultry" in cs[14][0] or vol == "Prakasam" and len(cs) == 15 and not bad
        print(f"livestock 2012 {vol}: pages {ps}, {len(cs)} columns, {'ok' if ok else f'NOT USED {bad}'}")
        if ok:
            ms = cs[0][1]
            for key, part in (("livestock_2012", cs[:12]), ("poultry_2012", cs[14:])):
                v = {m: sum(c[1][m] for c in part) for m in ms}
                books.setdefault(key, {})[vol] = {"table": "7.3" if vol in ("Annamayya", "Tirupati", "Prakasam", "SriSatyaSai") else "7.2", "page": ps[0] if key[0] == "l" else ps[-1], "as_of": "2012", "total": sum(c[2] for c in part), "abstract": None, "mandals": v}
    # paddy of table 5.4 as farm.py uses it, for the main table (key paddy_area)
    may = json.loads(Path(farm).with_name("paddy_books.json").read_text())  # farm.py compared these with the abstract
    for vol, keys in json.loads(Path(farm).read_text()).items():
        x = keys.get("paddy")
        if vol in may and x and x["whole"]:
            books.setdefault("paddy_area", {})[vol] = {"table": "5.4", "page": x["pages"][0], "as_of": P1, "total": x["total"], "abstract": None, "mandals": {**x["mandals"], **x["city"]}}
    result["books"] = {k: books[k] for k in sorted(books)}
    roads = A["roads_km"]; result["roads_abstract"] = {"state": roads[1], **roads[0]}
    (Path(__file__).parent / "data/regrouped.json").write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), "utf-8")


# Statistical Abstract 2024, table 18.19, column 5 (page 490 of the PDF)
COLLEGES = {519: 169, 521: 173, 743: 80, 745: 70, 520: 174, 744: 131, 746: 142, 747: 126, 505: 123, 523: 116, 748: 126, 510: 125, 749: 170, 506: 158, 750: 99, 751: 131, 517: 188, 515: 185,
            511: 157, 755: 139, 502: 143, 754: 113, 504: 152, 753: 137, 503: 134, 752: 185}

if __name__ == "__main__":
    main(*sys.argv[1:5])
