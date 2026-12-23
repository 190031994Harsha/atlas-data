"""Census 2011 (Primary Census Abstract, 13 old districts) mapped to today's villages, mandals and districts.

python census.py XLSX_FOLDER LGD_FOLDER OUT.json
Villages are joined by their 2011 code (kept in the Local Government Directory). Towns of 2011: a census town keeps a village
code and is joined the same way; the wards of a municipal body are given to a mandal only if the old mandal has one successor
(or the rule in URBAN says so and the handbook figure agrees). Otherwise the mandal stays without a figure.
"""
import csv, json, sys
from collections import Counter, defaultdict
from pathlib import Path
import openpyxl

KEEP = ["No_HH", "TOT_P", "TOT_M", "TOT_F", "P_06", "M_06", "F_06", "P_SC", "P_ST", "P_LIT", "M_LIT", "F_LIT", "TOT_WORK_P", "TOT_WORK_M",
        "TOT_WORK_F", "MAIN_CL_P", "MAIN_AL_P", "MAIN_HH_P", "MAIN_OT_P", "MARGWORK_P", "MARG_CL_P", "MARG_AL_P", "MARG_HH_P", "MARG_OT_P"]


def lgd(folder, name):
    return list(csv.DictReader(open(next(Path(folder).glob(f"{name}.*.csv")), encoding="utf-8")))


def main(xlsx, lgd_folder, out):
    villages = [v for v in lgd(lgd_folder, "villages") if v["State Code"] == "28"]
    subs = {s["Sub-district Code"]: s for s in lgd(lgd_folder, "subdistricts") if s["State Code"] == "28"}
    rows = []
    for f in sorted(Path(xlsx).glob("*.xlsx")):
        it = openpyxl.load_workbook(f, read_only=True).active.iter_rows(values_only=True)
        head = next(it)
        rows += [dict(zip(head, r)) for r in it]
    vec = lambda r: [r[k] for k in KEEP]  # noqa: E731
    add = lambda a, b: [x + y for x, y in zip(a, b)]  # noqa: E731
    zero = [0] * len(KEEP)
    cv = {r["Town/Village"]: r for r in rows if r["Level"] == "VILLAGE"}
    # towns: one row per (old mandal, town); "(M + OG)" contains "(M)", so keep the larger one
    towns = {}
    for r in rows:
        if r["Level"] == "TOWN":
            k = (r["Subdistt"], r["Town/Village"])
            if k not in towns or r["TOT_P"] > towns[k]["TOT_P"]:
                towns[k] = r
    old_total = {(r["Subdistt"], r["TRU"]): r for r in rows if r["Level"] == "SUB-DISTRICT"}
    # check: urban part of each old mandal equals its towns; rural part equals its villages
    rural, urban = defaultdict(lambda: zero), defaultdict(lambda: zero)
    for r in cv.values():
        rural[r["Subdistt"]] = add(rural[r["Subdistt"]], vec(r))
    for (s, _), r in towns.items():
        urban[s] = add(urban[s], vec(r))
    bad = [s for (s, t) in old_total if t == "Total" and (rural[s] != vec(old_total[s, "Rural"]) or urban[s] != vec(old_total[s, "Urban"]))]
    print("old mandals", len(old_total) // 3, "sums differ in", [(b, old_total[b, "Total"]["Name"], urban[b][1] - old_total[b, "Urban"]["TOT_P"]) for b in bad])

    by_code = defaultdict(list)
    for v in villages:
        if v["Census 2011 Code"] not in ("0", ""):
            by_code[v["Census 2011 Code"]].append(v)
    ct = {k[1]: r for k, r in towns.items() if not k[1].startswith("80")}
    result, mandal, reason = {}, {m: list(zero) for m in subs}, Counter()
    holes = defaultdict(list)  # mandal -> parts that could not be placed
    succ = defaultdict(set)  # old mandal -> today's mandals
    for m, s in subs.items():
        if s["Census 2011 Code"] not in ("0", ""):
            succ[s["Census 2011 Code"].zfill(5)].add(m)
    # Srisailam has no 2011 code in the directory. The places of the old mandal 05264 have no other successor and add up to 31,834,
    # which is what the District Handbook of Nandyal prints for Srisailam.
    succ["05264"].add(next(m for m, x in subs.items() if x["Sub-district Name"] == "Srisailam"))
    for v in villages:
        c, m = v["Census 2011 Code"], v["Sub-District Code"]
        r = cv.get(c) or ct.get(c)
        if r:
            succ[r["Subdistt"]].add(m)
            if len(by_code[c]) > 1:
                reason["2011 village cut in several villages"] += 1
                if by_code[c][0] is v:
                    mandal[m] = add(mandal[m], vec(r))
                continue
            result[v["Village Code"]] = {"m": m, "name": v["Village Name (In English)"], "d": v["District Code"], "c": c,
                                         "town": c in ct, "v": vec(r)}
            mandal[m] = add(mandal[m], vec(r))
            reason["matched to a 2011 census town" if c in ct else "matched"] += 1
        else:
            reason["no 2011 code in the directory" if c in ("0", "") else "2011 code in the five mandals from Khammam"
                   if c[:2] == "57" and v["Sub-District Name (In English)"] in ("Chinturu", "Kunavaram", "Vararamachandrapuram", "Yetapaka", "Kukunoor", "Velairpadu")
                   else "2011 code not in the census files"] += 1
    lost = [r for c, r in {**cv, **ct}.items() if c not in by_code]
    lost_parts = []
    for r in lost:  # 2011 village without a successor in the directory: belongs to the old mandal's only successor
        s = succ[r["Subdistt"]]
        if len(s) == 1:
            m = next(iter(s)); mandal[m] = add(mandal[m], vec(r))
        elif r["TOT_P"]:
            lost_parts.append({"old": r["Subdistt"], "name": r["Name"], "to": sorted(s), "v": vec(r)})
            for m in s:
                holes[m].append((r["Name"], r["TOT_P"]))
    town_parts = []
    for (s, c), r in towns.items():
        if c.startswith("80"):
            one = len(succ[s]) == 1
            town_parts.append({"old": s, "code": c, "name": r["Name"], "to": sorted(succ[s]), "v": vec(r)})
            if one:
                m = next(iter(succ[s])); mandal[m] = add(mandal[m], vec(r))
            else:
                for m in succ[s]:
                    holes[m].append((r["Name"], r["TOT_P"]))
    print(dict(reason), "lost 2011 places", len(lost), sum(r["TOT_P"] for r in lost))
    print("holes", {subs[m]["Sub-district Name"]: h for m, h in holes.items()})
    print("mandals without any 2011 figure", [subs[m]["Sub-district Name"] for m in subs if mandal[m][1] == 0])
    total = sum(m[1] for m in mandal.values()); state = sum(r["TOT_P"] for r in rows if r["Level"] == "DISTRICT" and r["TRU"] == "Total")
    print("placed", total, "of", state)
    towns_all = defaultdict(lambda: zero)
    for (s, c), r in towns.items():
        if c.startswith("80"):
            towns_all[c] = add(towns_all[c], vec(r))
    json.dump({"keep": KEEP, "villages": result, "mandals": mandal, "holes": holes, "town_parts": town_parts, "towns": towns_all, "lost_parts": lost_parts,
               "reason": reason, "state13": state, "succ": {k: sorted(v) for k, v in succ.items()},
               "subs": {m: {"name": s["Sub-district Name"], "d": s["District Code"], "dn": s["District Name"], "c": s["Census 2011 Code"]} for m, s in subs.items()}},
              open(out, "w"))


main(*sys.argv[1:4])
