"""Write out/stats/** from the checked inputs.

python build.py WORK_FOLDER       expects income.json census.json hbk.json jjm.csv nfhs.csv states.json abstract.json, optional people.json
"""
import csv, json, shutil, sys
from collections import defaultdict
from pathlib import Path
import abstract as abstract_mod
from metrics import HEALTH, METRICS, PER_10000, NFHS, STATE, C11

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "out/stats"
W = Path(sys.argv[1])
rd = lambda n: json.load(open(W / n))  # noqa: E731
CEN, HBK, INC, ST, AB = rd("census.json"), rd("hbk.json"), rd("income.json"), rd("states.json"), rd("abstract.json")
PEOPLE = rd("people.json") if (W / "people.json").exists() else None
CODE = json.load(open(Path(__file__).parent / "data/districts.json"))["code"]
TE = {519: "శ్రీకాకుళం", 521: "విజయనగరం", 743: "పార్వతీపురం మన్యం", 745: "అల్లూరి సీతారామరాజు", 791: "పోలవరం", 520: "విశాఖపట్నం", 744: "అనకాపల్లి",
      746: "కాకినాడ", 747: "డా. బి.ఆర్. అంబేద్కర్ కోనసీమ", 505: "తూర్పు గోదావరి", 523: "పశ్చిమ గోదావరి", 748: "ఏలూరు", 510: "కృష్ణా", 749: "ఎన్టీఆర్",
      506: "గుంటూరు", 750: "బాపట్ల", 751: "పల్నాడు", 790: "మార్కాపురం", 517: "ప్రకాశం", 515: "శ్రీ పొట్టి శ్రీరాములు నెల్లూరు", 511: "కర్నూలు",
      755: "నంద్యాల", 502: "అనంతపురం", 754: "శ్రీ సత్యసాయి", 504: "వైఎస్సార్ కడప", 753: "అన్నమయ్య", 503: "చిత్తూరు", 752: "తిరుపతి"}
SUBS = CEN["subs"]
DIST = {str(c): n for n, c in CODE.items()}
MND = defaultdict(list)
for m, s in SUBS.items():
    MND[s["d"]].append(m)
K = {k: i for i, k in enumerate(CEN["keep"])}
BY = {m.key: m for m in METRICS}
vals = {"state": defaultdict(dict), "district": defaultdict(dict), "mandal": defaultdict(dict), "town": defaultdict(dict)}
notes = {}  # (level, code, key) -> extra note
log = []


def put(level, code, key, v, nd=None, note=None):
    if v is None:
        return
    vals[level][str(code)][key] = round(v, nd) if nd is not None else (int(v) if float(v).is_integer() else v)
    if note:
        notes[level, str(code), key] = note


# 1. income report
for key, t in INC["tables"].items():
    name = {"population_projected": "population"}.get(key, key)
    if name in BY:
        f = 1000 if name == "population" else 1
        for d, row in t["districts"].items():
            put("district", CODE[d], name, row[3] * f)
        put("state", 28, name, t["state"][3] * f)
T = INC["tables"]
for where, code, pick in [("district", c, (lambda t, n=n: T[t]["districts"][n])) for n, c in CODE.items()] + [("state", 28, lambda t: T[t]["state"])]:
    tot = pick("gva_total")[3]
    for s in ("agriculture", "industry", "services"):
        put(where, code, f"share_{s}", 100 * pick(f"gva_{s}")[3] / tot, 1)
    put(where, code, "gddp_growth", 100 * (pick("gddp")[7] / pick("gddp")[6] - 1), 1)


# 2. census
def census_facts(v, urban=None, small=50):
    g = lambda k: v[K[k]]  # noqa: E731
    p = g("TOT_P"); r = {"population_2011": p, "households_2011": g("No_HH")}
    if p >= small:
        r["sc_2011"], r["st_2011"] = round(100 * g("P_SC") / p, 1), round(100 * g("P_ST") / p, 1)
        r["workers_2011"] = round(100 * g("TOT_WORK_P") / p, 1)
        if g("TOT_M"):
            r["sex_ratio_2011"] = round(1000 * g("TOT_F") / g("TOT_M"))
        if g("M_06") >= 500:
            r["child_sex_ratio_2011"] = round(1000 * g("F_06") / g("M_06"))
        if p - g("P_06") > 0:
            r["literacy_2011"] = round(100 * g("P_LIT") / (p - g("P_06")), 1)
        if g("TOT_F") - g("F_06") > 0:
            r["literacy_women_2011"] = round(100 * g("F_LIT") / (g("TOT_F") - g("F_06")), 1)
        if g("TOT_WORK_P"):
            r["farm_workers_2011"] = round(100 * (g("MAIN_CL_P") + g("MAIN_AL_P") + g("MARG_CL_P") + g("MARG_AL_P")) / g("TOT_WORK_P"), 1)
        if urban is not None:
            r["urban_2011"] = round(100 * urban / p, 1)
    return r


add = lambda a, b: [x + y for x, y in zip(a, b)]  # noqa: E731
hb11 = {}  # 2011 population of the mandals as printed in the handbooks
for vol in HBK.values():
    hb11.update(vol.get("hb_pop2011", {}).get("mandals", {}))
KHAMMAM = {"4731", "4732", "4733", "4734", "4735"}
mandal, urban, state_of = {}, defaultdict(int), {}
for m, v in CEN["mandals"].items():
    mandal[m] = list(v)
for v in CEN["villages"].values():
    if v["town"]:
        urban[v["m"]] += v["v"][K["TOT_P"]]
placed = defaultdict(list)
for t in CEN["town_parts"]:
    if len(t["to"]) == 1:
        urban[t["to"][0]] += t["v"][K["TOT_P"]]; placed[t["to"][0]].append(t)
    else:  # the city part goes to the mandal for which the handbook prints exactly this sum
        fit = [m for m in t["to"] if hb11.get(m) == mandal[m][K["TOT_P"]] + t["v"][K["TOT_P"]]]
        if len(fit) == 1:
            m = fit[0]; mandal[m] = add(mandal[m], t["v"]); urban[m] += t["v"][K["TOT_P"]]; t["placed"] = m
state_of = {}
for m, v in mandal.items():
    p = v[K["TOT_P"]]
    if m in hb11 and hb11[m] == p and p:
        state_of[m] = "confirmed"
    elif m in hb11 and p == 0:
        state_of[m] = "handbook only"
    elif m in hb11:
        state_of[m] = "differs"
    elif m in CEN["holes"] or p == 0:
        state_of[m] = "open"
    else:
        state_of[m] = "not compared"
# a mandal without any 2011 village hides inside a neighbour: the neighbour's sum is then too large
for m, how in state_of.items():
    name = SUBS[m]["name"]
    if how in ("confirmed",) or (how == "not compared" and m not in CEN["holes"]):
        for k, x in census_facts(mandal[m], urban[m]).items():
            put("mandal", m, k, x)
    elif how == "handbook only" or (how == "differs" and not any(x not in hb11 for ms in CEN["succ"].values() if m in ms for x in ms)):
        put("mandal", m, "population_2011", hb11[m], note=("Printed in the District Handbook 2024", "జిల్లా హ్యాండ్‌బుక్ 2024లో అచ్చయినది"))
    if how in ("differs", "open", "handbook only"):
        log.append(f"census mandal {name} ({DIST[SUBS[m]['d']]}): {how}, sum of villages {mandal[m][K['TOT_P']]}, handbook {hb11.get(m)}")
districts_2011 = {}
for d, ms in MND.items():
    tot, urb = [0] * len(K), 0
    for m in ms:
        tot = add(tot, CEN["mandals"][m]); urb += sum(v["v"][K["TOT_P"]] for v in ()) + 0
    for t in CEN["lost_parts"]:  # 2011 villages without a village of today; the old mandal has several successors in one district
        if {SUBS[m]["d"] for m in t["to"]} == {d}:
            tot = add(tot, t["v"])
    for t in CEN["town_parts"]:
        # the old mandal Visakhapatnam (04867) lies whole in the city and has no successor by code: its five new mandals are in the district
        ds = {SUBS[m]["d"] for m in t["to"]} or ({"520"} if t["old"] == "04867" else set())
        assert len(ds) == 1, t
        if len(t["to"]) != 1 and ds == {d}:
            tot = add(tot, t["v"])
        if ds == {d}:
            urb += t["v"][K["TOT_P"]]
    urb += sum(v["v"][K["TOT_P"]] for v in CEN["villages"].values() if v["town"] and SUBS[v["m"]]["d"] == d)
    KHAMMAM = {"Kunavaram": "కూనవరం", "Chinturu": "చింతూరు", "Vararamachandrapuram": "వరరామచంద్రపురం", "Velairpadu": "వేలేరుపాడు", "Kukunoor": "కుక్కునూరు", "Yetapaka": "ఎటపాక"}
    missing = [SUBS[m]["name"] for m in ms if SUBS[m]["name"] in KHAMMAM]
    districts_2011[d] = (tot, urb, missing)
print("2011 population of the 28 districts", sum(t[0][K["TOT_P"]] for t in districts_2011.values()), "of", CEN["state13"], "in the 13 census files")
extra = sum(hb11.get(m, 0) for m in SUBS if SUBS[m]["name"] in ("Chinturu", "Kunavaram", "Vararamachandrapuram", "Kukunoor", "Velairpadu", "Yetapaka"))
print("with the six mandals from Khammam", CEN["state13"] + extra, "| state abstract prints", ST["28"]["pop"][0])
for d, (tot, urb, missing) in districts_2011.items():
    n = None
    if missing:
        add_p = sum(hb11.get(m, 0) for m in MND[d] if SUBS[m]["name"] in missing)
        put("district", d, "population_2011", tot[K["TOT_P"]] + add_p, note=("With the mandals that were in Khammam district in 2011", "2011లో ఖమ్మం జిల్లాలో ఉన్న మండలాలతో కలిపి"))
        n = ("Without " + ", ".join(missing) + ", which were in Khammam district in 2011", "2011లో ఖమ్మం జిల్లాలో ఉన్న మండలాలు లేకుండా: " + ", ".join(KHAMMAM[m] for m in missing))
    if missing and add_p > 0.1 * tot[K["TOT_P"]]:  # shares without so many people would mislead
        continue
    for k, x in census_facts(tot, urb).items():
        if k in ("population_2011", "households_2011") and missing:
            continue
        put("district", d, k, x, note=n)
a28 = ST["28"]
put("state", 28, "population_2011", a28["pop"][0]); put("state", 28, "literacy_2011", a28["literacy"], 1); put("state", 28, "literacy_women_2011", a28["literacy_f"], 1)
put("state", 28, "sex_ratio_2011", a28["sexratio"]); put("state", 28, "sc_2011", 100 * a28["sc"][0] / a28["pop"][0], 1); put("state", 28, "st_2011", 100 * a28["st"][0] / a28["pop"][0], 1)
put("state", 28, "urban_2011", 100 * a28["urban"][0] / a28["pop"][0], 1)

# 3. tap water
tap, tapm = {}, defaultdict(lambda: [0, 0])
lgd = {v["Village Code"]: v for v in csv.DictReader(open(next((W / "l8").glob("villages.*.csv")), encoding="utf-8")) if v["State Code"] == "28"}
for r in csv.DictReader(open(W / "jjm.csv", encoding="utf-8")):
    h, c = int(r["households"]), int(r["tap_connections"]); v = lgd[r["village_lgd_code"]]
    tap[r["village_lgd_code"]] = (h, c)
    for key in (("mandal", v["Sub-District Code"]), ("district", v["District Code"]), ("state", "28")):
        tapm[key][0] += h; tapm[key][1] += c
for (lev, code), (h, c) in tapm.items():
    if h >= 100:
        put(lev, code, "tap_water", 100 * c / h, 1)

# 4. handbooks: mandals, and districts of today when every mandal of the district is known
HB = {"bank_branches": 1, "ration_cards": 1, "pensions": 1, "schools_high": 1, "colleges_junior": 1, "anganwadis": 1, "health_centres": 1, "police_stations": 1, "paddy_area": 1}
ABS26 = abstract_mod.read(AB)
import handbook as hbmod  # noqa: E402
LIMIT = {"rain_actual": .02, "rain_normal": .02, "land_total": .01, "land_forest": .02, "land_sown": .05, "irrigated_net": .03, "anganwadis": .03, "ration_cards": .03,
         "pensions": .07, "colleges_junior": .15, "bank_branches": .10, "schools": .07, "health_centres": .20}
SCHOOLS = ("schools_primary", "schools_upper_primary", "schools_high")


def gate(vol, keys):
    """the district total of the handbook must agree with the Statistical Abstract of the same office"""
    d = str(hbmod.V2D[vol][0]); x = keys.get("land_total")
    if x and x["total"] and x["total"] < 60000:  # one volume prints square kilometres
        x["mandals"] = {m: v * 100 for m, v in x["mandals"].items()}; x["city"] = {m: v * 100 for m, v in x["city"].items()}
        log.append(f"{vol}: area of the mandals printed in square kilometres")
    size = lambda x: sum(x["mandals"].values()) + sum(x["city"].values())  # noqa: E731
    for k, lim in LIMIT.items():
        parts = SCHOOLS if k == "schools" else (k,)
        if not all(p in keys for p in parts):
            if k == "schools":
                for p in parts:
                    keys.pop(p, None)
            continue
        t = sum(size(keys[p]) for p in parts); rain = k.startswith("rain")
        if rain:
            t /= len(keys[k]["mandals"]) + len(keys[k]["city"])
        a = ABS26[k][0][d]; whole = all(keys[p]["whole"] for p in parts)
        if not a or not (abs(t / a - 1) <= lim if whole or rain else t <= a * (1 + lim)):
            log.append(f"dropped: {vol} {k}: handbook {t:.0f}{'' if whole else ' (part)'}, abstract {a:.0f}")
            for p in parts:
                keys.pop(p)
    for k in ("hospitals", "hospital_beds", "crimes", "roads_km", "land_cropped", "irrigated_gross"):  # counted differently from volume to volume
        keys.pop(k, None)


hb_listed = {vol: set(keys.get("hb_pop2011", {}).get("mandals", {})) for vol, keys in HBK.items()}
for vol, keys in HBK.items():
    gate(vol, keys)
# Sums cannot see rows in a wrong order (one volume prints some tables like that). So: figures that follow the number of people must do so.
BAND = {"ration_cards": (.18, .50), "pensions": (.05, .25), "anganwadis": (.0003, .0050), "schools_high": (.00005, .0012), "schools_primary": (.0002, .0045)}


def rank(v):
    o = sorted(range(len(v)), key=lambda i: v[i]); r = [0] * len(v)
    for a, i in enumerate(o):
        r[i] = a
    return r


def alike(a, b):
    a, b = rank(a), rank(b); n = len(a); m = (n - 1) / 2
    return sum((x - m) * (y - m) for x, y in zip(a, b)) / max(1e-9, sum((x - m) ** 2 for x in a))


for vol, keys in HBK.items():
    pop = keys.get("hb_pop2011", {}).get("mandals", {}); weak = []
    for k in list(BAND) + ["bank_branches", "colleges_junior", "schools_upper_primary", "police_stations", "health_centres"]:
        if k not in keys:
            continue
        ms = [m for m in keys[k]["mandals"] if pop.get(m)]
        r = alike([keys[k]["mandals"][m] for m in ms], [pop[m] for m in ms]) if len(ms) >= 8 else None
        lo, hi = BAND.get(k, (0, 9))
        out = [m for m in ms if not lo <= keys[k]["mandals"][m] / pop[m] <= hi]
        if (r is not None and r < .4 and k in ("ration_cards", "pensions")) or len(out) > .15 * len(ms):
            weak.append(k)
            log.append(f"dropped: {vol} {k}: does not follow the population (rank correlation {r if r is None else round(r, 2)}, {len(out)} of {len(ms)} outside the range)")
        else:
            for m in out:
                log.append(f"left out: {vol} {k} of {SUBS[m]['name']}: {keys[k]['mandals'][m]:g} for {pop[m]:g} people")
                del keys[k]["mandals"][m]; keys[k]["whole"] = False
    if set(weak) & {"ration_cards", "pensions"}:  # then the order of the rows of this volume is not to be trusted at all
        log.append(f"dropped: {vol}: all figures by mandal, because {', '.join(weak)} fail")
        for k in list(keys):
            if k != "hb_pop2011":
                keys.pop(k)
    else:
        for k in weak:
            for x in (SCHOOLS if k in SCHOOLS else (k,)):
                keys.pop(x, None)
    # single values far away from the rest of the volume
    g = keys.get("groundwater_nov", {}).get("mandals", {})
    if g:
        med = sorted(g.values())[len(g) // 2]
        for m in [m for m in g if g[m] > 5 * med]:
            log.append(f"left out: {vol} ground water of {SUBS[m]['name']}: {g[m]:g} m, middle of the volume {med:g} m"); del g[m]
    a, b = (keys.get(k, {}).get("mandals", {}) for k in ("rain_actual", "rain_normal"))
    ch = {m: 100 * (a[m] / b[m] - 1) for m in a if b.get(m)}
    if ch:
        med = sorted(ch.values())[len(ch) // 2]
        for m in [m for m in ch if abs(ch[m] - med) > 50]:
            log.append(f"left out: {vol} rain of {SUBS[m]['name']}: {ch[m]:.0f} % against normal, middle of the volume {med:.0f} %"); del a[m]
    for m in [m for m, v in keys.get("land_sown", {}).get("mandals", {}).items() if v == 0]:
        log.append(f"left out: {vol} land sown of {SUBS[m]['name']}: 0"); del keys["land_sown"]["mandals"][m]
# districts whose mandals are the same as in 2024
changed = set()
for vol, listed in hb_listed.items():
    home = str(hbmod.V2D[vol][0])
    away = {SUBS[m]["d"] for m in listed} - {home}
    changed |= {home} | away if away else set()
seen_home = {str(hbmod.V2D[v][0]) for v in HBK if hb_listed[v]}
if "517" not in seen_home:  # the volume of Prakasam is a scan; Markapuram came out of that district
    changed |= {"517", "790"}
SAME = [d for d in DIST if d not in changed and d in seen_home]
print("borders changed since 2024:", sorted(DIST[d] for d in changed), "| not compared:", sorted(DIST[d] for d in set(DIST) - set(SAME) - changed))
src_of = {}  # (level, code, key) -> another source than the usual one
raw = defaultdict(dict)  # key -> mandal -> value; "city:" parts are kept per volume for the district sums
city = defaultdict(lambda: defaultdict(float)); volumes = defaultdict(dict)
new2025 = {m for m in SUBS if m not in hb11}  # not printed as a mandal of its own in 2024
for vol, keys in HBK.items():
    for key, x in keys.items():
        volumes[key][vol] = x["whole"]
        for m, v in x["mandals"].items():
            raw[key][m] = v
        for n, v in x["city"].items():
            city[key][str(hbmod.V2D[vol][0])] += v
# a mandal that was cut after 2024: the figure covers both parts, so it is not shown for one of them
SPLIT = {}
for ms in CEN["succ"].values():
    for o in ms:
        for m in ms:
            if m in new2025 and o in hb11 and state_of[o] == "differs":
                SPLIT.setdefault(o, []).append(m)
print("divided after the handbooks", {SUBS[k]["name"]: [SUBS[x]["name"] for x in v] for k, v in SPLIT.items()})
def whole_district(key, d):
    """sum over today's mandals, only if nothing is missing"""
    ms = [m for m in MND[d]]
    have = [m for m in ms if m in raw[key]]
    lack = [m for m in ms if m not in raw[key]]
    # mandals that did not exist in the handbooks are inside others (divided cities, mandals cut later)
    really = [m for m in lack if m in hb11]
    if really or not have:
        return None
    if lack and not city[key].get(d) and not any(set(lack) & set(v) for v in SPLIT.values()):
        return None
    return sum(raw[key][m] for m in have) + city[key].get(d, 0)


def ratio(a, b, f=100.0):
    return f * a / b if a is not None and b else None


for m in SUBS:
    if m in SPLIT:
        continue
    g = lambda k: raw[k].get(m)  # noqa: E731
    for k in HB:
        put("mandal", m, k, g(k))
    if None not in (g("schools_primary"), g("schools_upper_primary"), g("schools_high")):
        put("mandal", m, "schools", g("schools_primary") + g("schools_upper_primary") + g("schools_high"))
    if g("rain_actual") and 150 < g("rain_actual") < 3000:
        put("mandal", m, "rainfall", g("rain_actual"), 0)
        if g("rain_normal") and 300 < g("rain_normal") < 2500:
            put("mandal", m, "rainfall_change", 100 * (g("rain_actual") / g("rain_normal") - 1), 0)
    if g("groundwater_nov") and 0 < g("groundwater_nov") < 120:
        put("mandal", m, "groundwater_depth", g("groundwater_nov"), 1)
    lt = g("land_total")
    if lt and lt > 500:
        for k, s in (("forest_share", "land_forest"), ("sown_share", "land_sown")):
            r = ratio(g(s), lt)
            if r is not None and r <= 100:
                put("mandal", m, k, r, 1)
    if g("land_sown") and g("land_sown") > 200:
        r = ratio(g("irrigated_net"), g("land_sown"))
        if r is not None:
            if r <= 100:
                put("mandal", m, "irrigated_share", r, 1)
            else:
                log.append(f"irrigated more than sown: {SUBS[m]['name']} {r:.0f}%")
REGROUPED = ("Sum of today's mandals from the District Handbooks 2024", "జిల్లా హ్యాండ్‌బుక్‌లు 2024 ప్రకారం నేటి మండలాల మొత్తం")
DIRECT = ["bank_branches", "ration_cards", "pensions", "colleges_junior", "anganwadis", "health_centres", "bank_deposits", "power_per_person", "vehicles",
          "schools", "hospitals", "hospital_beds"]


def best(key, d):
    """district figure: the abstract where the borders are the same as in 2024, else the sum of today's mandals"""
    if d in SAME and key in ABS26:
        return ABS26[key][0][d], None
    if key == "schools":
        p = [whole_district(k, d) for k in SCHOOLS]
        return (sum(p) if None not in p else None), REGROUPED
    return whole_district(key, d), REGROUPED


for d in DIST:
    for key in DIRECT + ["schools_high", "police_stations", "paddy_area"]:
        v, how = best(key, d)
        if v is not None:
            put("district", d, key, v, 0 if key != "bank_deposits" else 0, note=how if key in ABS26 else None)
            if how or key not in ABS26:
                src_of["district", d, key] = "src:des-handbooks-2024"
    w = {k: best(k, d)[0] for k in ("land_total", "land_forest", "land_sown", "irrigated_net", "roads_km")}
    if w["land_total"]:
        put("district", d, "density", vals["district"][d]["population"] / (w["land_total"] / 100), 0)
        for k, x in (("forest_share", "land_forest"), ("sown_share", "land_sown")):
            put("district", d, k, ratio(w[x], w["land_total"]), 1)
        if w["roads_km"]:
            put("district", d, "road_density", w["roads_km"] / (w["land_total"] / 1e4), 0)
    r = ratio(w["irrigated_net"], w["land_sown"])
    if r and r <= 100:
        put("district", d, "irrigated_share", r, 1)
    if d not in SAME:
        for k in ("density", "forest_share", "sown_share", "irrigated_share"):
            src_of["district", d, k] = "src:des-handbooks-2024"
    if d in SAME:
        put("district", d, "rainfall", ABS26["rain_actual"][0][d], 0)
        put("district", d, "rainfall_change", 100 * (ABS26["rain_actual"][0][d] / ABS26["rain_normal"][0][d] - 1), 0)
# the two districts of the scanned volume: area measured from the outline
for u in rd("base_districts.json")["units"]:
    d = u["id"][2:]
    if "density" not in vals["district"][d]:
        put("district", d, "density", vals["district"][d]["population"] / u["area_km2"], 0, note=("Area measured from the outline of the map", "మ్యాప్‌లోని సరిహద్దును బట్టి కొలిచిన విస్తీర్ణం"))
        src_of["district", d, "density"] = "src:des-ddp-2025"
S = {k: v[1] for k, v in ABS26.items()}
for key in DIRECT:
    if S[key] is not None:
        put("state", 28, key, S[key], 0)
put("state", 28, "density", vals["state"]["28"]["population"] / (S["land_total"] / 100), 0); put("state", 28, "forest_share", ratio(S["land_forest"], S["land_total"]), 1)
put("state", 28, "sown_share", ratio(S["land_sown"], S["land_total"]), 1); put("state", 28, "irrigated_share", ratio(S["irrigated_net"], S["land_sown"]), 1)
put("state", 28, "road_density", S["roads_km"] / (S["land_total"] / 1e4), 0); put("state", 28, "rainfall", S["rain_actual"], 0)
put("state", 28, "rainfall_change", 100 * (S["rain_actual"] / S["rain_normal"] - 1), 0)

for lev in ("mandal", "district", "state"):
    for u, x in vals[lev].items():
        for k in PER_10000:
            if k in x and x.get("population_2011"):
                put(lev, u, k + "_rate", 1e4 * x[k] / x["population_2011"], 0 if k in ("pensions", "ration_cards", "vehicles") else 1)
                if (lev, u, k) in src_of:
                    src_of[lev, u, k + "_rate"] = src_of[lev, u, k]

# 6. our own estimate for mandals from the raster
if PEOPLE:
    # test of the outlines: GHS-POP 2010 summed over the outline against the census of 2011 for the same mandal
    trust = set()
    for m in SUBS:
        a = vals["mandal"][m].get("population_2011")
        if a and 0.6 <= PEOPLE["ghsl"]["2010"][m] / a <= 1.5:
            trust.add(m)
    print("mandal outlines that pass the census test", len(trust), "of", sum("population_2011" in v for v in vals["mandal"].values()))
    # and the raster must not say that a mandal grew quite differently from its district since 2011
    plausible = set()
    for m in trust:
        d = SUBS[m]["d"]; grown = vals["district"][d]["population"] / vals["district"][d]["population_2011"]
        r = PEOPLE["worldpop_2026_scaled"][m] / vals["mandal"][m]["population_2011"] / grown
        if 0.75 <= r <= 1.35:
            plausible.add(m)
    print("mandal estimates that are plausible against 2011", len(plausible), "of", len(trust))
    for m in plausible:
        put("mandal", m, "population_estimate", round(PEOPLE["worldpop_2026_scaled"][m], -2))

# ---------------------------------------------------------------- writing
FMT = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))  # noqa: E731


def fact(m, v, note=None, source=None):
    f = {"key": m.key, "value": v, "unit": m.unit, "as_of": m.as_of, "kind": m.kind, "source": source or m.source}
    n = note or (m.note if m.note[0] else None)
    if n:
        f["note"] = {k: x for k, x in (("en", n[0]), ("te", n[1])) if x}
    if m.method:
        f["method"] = m.method
    return f


RANGE = {"density": (20, 30000), "sex_ratio_2011": (750, 1250), "income_per_person": (.3 * 294507, 4 * 294507)}
for lev in vals:
    for u, x in vals[lev].items():
        for k, v in x.items():
            lo, hi = RANGE.get(k, (0, 100) if BY[k].unit == "%" and "change" not in k and "growth" not in k else (0 if "change" not in k and "growth" not in k else -100, 1e12))
            assert lo <= v <= hi, (lev, u, k, v)
        if x.get("households_2011"):
            assert 2.5 <= x["population_2011"] / x["households_2011"] <= 6.5, (lev, u, x["population_2011"], x["households_2011"])

shutil.rmtree(OUT, ignore_errors=True)
for p in ("matrix", "unit/district", "unit/mandal", "unit/village", "unit/state", "unit/town"):
    (OUT / p).mkdir(parents=True, exist_ok=True)

# towns: municipal bodies that existed in 2011
towns = {}
for u in csv.DictReader(open(next((W / "l8").glob("urban_local_bodies.*.csv")), encoding="utf-8")):
    if u["State Code"] == "28" and u["Census 2011 Code"] in CEN["towns"]:
        towns[u["Local Body Code"]] = u["Local Body Name (In English)"]
        for k, x in census_facts(CEN["towns"][u["Census 2011 Code"]]).items():
            put("town", u["Local Body Code"], k, x, note=("Borders of the town in 2011, with its outgrowths", "2011 నాటి పట్టణ సరిహద్దులు, పట్టణాన్ని ఆనుకుని పెరిగిన ప్రాంతాలతో కలిపి"))
NAME = lambda s: {"Ntr": "NTR", "Y.S.R. Kadapa": "YSR Kadapa"}.get(s, s)  # noqa: E731

order = [m.key for m in METRICS]
levels = defaultdict(list)
for lev, units in (("district", sorted(DIST, key=int)), ("mandal", sorted(SUBS, key=int)), ("town", sorted(towns, key=int))):
    keys = [k for k in order if any(k in vals[lev][u] for u in units)]
    keys = [k for k in keys if sum(k in vals[lev][u] for u in units) >= 0.35 * len(units)]  # too thin to colour: only in the card
    for k in keys:
        levels[k].append(lev)
    pre = {"district": "d:", "mandal": "m:", "town": "t:"}[lev]
    (OUT / f"matrix/{lev}.json").write_text(FMT({"metrics": keys, "units": [pre + u for u in units], "values": [[vals[lev][u].get(k) for k in keys] for u in units]}), encoding="utf-8")
    print(lev, len(units), {k: sum(k in vals[lev][u] for u in units) for k in keys})
for k in vals["state"]["28"]:
    levels[k].insert(0, "state")

# health survey, old districts: shown in the card with the name of the old district, never as a colour of today's districts
old = {}
for r in csv.DictReader(open(W / "nfhs.csv", encoding="utf-8")):
    if r["state"].startswith("Andhra") and r["indicator_no"] in HEALTH:
        old.setdefault(r["district"], {})[r["indicator_no"]] = r
OLD = {"542": "Srikakulam", "543": "Vizianagaram", "544": "Visakhapatnam", "545": "East Godavari", "546": "West Godavari", "547": "Krishna", "548": "Guntur", "549": "Prakasam",
       "550": "Sri Potti Sriramulu Nellore", "551": "Y.S.R.", "552": "Kurnool", "553": "Anantapur", "554": "Chittoor"}
succ_old = defaultdict(lambda: defaultdict(int))
oldm = {}
import openpyxl  # noqa: E402
for f in sorted((W / "raw/census_2011_pca/census_2011_pca").glob("*.xlsx")):
    for r in openpyxl.load_workbook(f, read_only=True).active.iter_rows(min_row=2, max_col=7, values_only=True):
        if r[6] == "SUB-DISTRICT":
            oldm[r[2]] = r[1]
for o, ms in CEN["succ"].items():
    if o in oldm:
        for m in ms:
            succ_old[SUBS[m]["d"]][oldm[o]] += CEN["mandals"][m][K["TOT_P"]]
health = {}
for d, x in succ_old.items():
    o, p = max(x.items(), key=lambda kv: kv[1])
    if p / max(1, sum(x.values())) >= 0.84 and d != "791":  # half of Polavaram was in Khammam
        health[d] = (OLD[o], round(100 * p / sum(x.values())))
print("old district of", len(health), "districts;", {DIST[d]: v for d, v in health.items() if v[1] < 100}, "none:", [DIST[d] for d in DIST if d not in health])


def health_facts(d):
    if d not in health:
        return []
    o = health[d][0]; res = []
    for no, (key, en, te, better) in HEALTH.items():
        r = old[o].get(no)
        try:
            v = float(r["nfhs6_value"])
        except (TypeError, ValueError):
            continue
        n = f"Old district {o} (borders of 2011)" + ("; small sample" if r["small_sample_flag"] == "True" else "")
        res.append({"key": key, "value": v, "unit": "%", "as_of": "2024", "kind": "official", "source": NFHS, "note": {"en": n, "te": "పాత జిల్లా సరిహద్దుల ప్రకారం (2011)"}})
    return res


def facts(lev, code):
    out = []
    for m in METRICS:
        if m.key in vals[lev][code]:
            src = src_of.get((lev, code, m.key))
            if lev == "mandal" and m.source == "src:des-abstract-2024":
                src = "src:des-handbooks-2024"
            if lev == "state" and m.key.endswith("_2011"):
                src = "src:des-abstract-2024"
            if lev == "mandal" and m.key == "population_2011" and state_of.get(code) in ("handbook only", "differs"):
                src = "src:des-handbooks-2024"
            out.append(fact(m, vals[lev][code][m.key], notes.get((lev, code, m.key)), src))
    return out


for d in DIST:
    (OUT / f"unit/district/{d}.json").write_text(FMT({"id": f"d:{d}", "name": {"en": DIST[d], "te": TE[int(d)]}, "parent": "s:28", "facts": facts("district", d) + health_facts(d)}), encoding="utf-8")
for m, s in SUBS.items():
    (OUT / f"unit/mandal/{m}.json").write_text(FMT({"id": f"m:{m}", "name": {"en": s["name"]}, "parent": "d:" + s["d"], "facts": facts("mandal", m)}), encoding="utf-8")
for t, n in towns.items():
    (OUT / f"unit/town/{t}.json").write_text(FMT({"id": f"t:{t}", "name": {"en": n}, "facts": facts("town", t)}), encoding="utf-8")

# villages: one file per mandal, a table instead of facts (17,957 villages)
VK = ["population_2011", "households_2011", "literacy_2011", "literacy_women_2011", "sex_ratio_2011", "workers_2011", "farm_workers_2011", "sc_2011", "st_2011", "tap_water", "km_station", "km_highway"]
NEAR = rd("near.json")["villages"] if (W / "near.json").exists() else {}
nv = 0
for m, s in SUBS.items():
    table = {}
    for code, v in lgd.items():
        if v["Sub-District Code"] != m:
            continue
        f = census_facts(CEN["villages"][code]["v"], small=100) if code in CEN["villages"] else {}
        if code in tap and tap[code][0] >= 10:
            f["tap_water"] = round(100 * tap[code][1] / tap[code][0], 1)
        if code in NEAR:
            f["km_station"], f["km_highway"] = NEAR[code]
        row = [f.get(k) for k in VK]
        if any(x is not None for x in row):
            table[code] = row; nv += 1
    (OUT / f"unit/village/{m}.json").write_text(FMT({"id": f"m:{m}", "name": {"en": s["name"]}, "parent": "d:" + s["d"], "facts": [], "village_metrics": VK, "villages": table}), encoding="utf-8")
for k in VK:
    if k in BY:
        levels[k].append("village")
print("villages with at least one figure", nv, "of", len(lgd))

# all states
SK = {}
for c in range(1, 39):
    if c in (25, 26):
        continue
    x, f, n = ST[str(c)], {}, {}
    parts = [ST["25"], ST["26"]] if c == 38 else [x]
    if all("projection" in p for p in parts):
        a, b = (sum(p["projection"][y] for p in parts) for y in ("2026", "2036"))
        f["s_population"] = int(a * 1000); f["s_population_change"] = round(100 * (b / a - 1), 1)
        ab = sum(p["projection_abstract"]["2026"] for p in parts)
        if abs(ab - a) > 2:
            n["s_population"] = (f"Two official papers differ: the report of 2019 prints {a * 1000:,.0f}, the Statistical Abstract 2024 of Andhra Pradesh prints {ab * 1000:,.0f}.", f"రెండు అధికారిక పత్రాల్లో సంఖ్యలు వేరుగా ఉన్నాయి: 2019 నాటి నివేదికలో {a * 1000:,.0f}, ఆంధ్రప్రదేశ్ గణాంకాల పుస్తకం 2024లో {ab * 1000:,.0f}.")
    if all("pop" in p for p in parts):
        p = sum(q["pop"][0] for q in parts); f["s_population_2011"] = int(p); f["s_density_2011"] = round(p / sum(q["area"] for q in parts)) if c not in (1,) else None
        f["s_urban_2011"] = round(100 * sum(q["urban"][0] for q in parts) / p, 1)
        f["s_sex_ratio_2011"] = round(1000 * sum(q["pop"][2] for q in parts) / sum(q["pop"][1] for q in parts))
        if c != 38:
            f["s_literacy_2011"], f["s_literacy_women_2011"] = round(x["literacy"], 1), round(x["literacy_f"], 1)
        if c == 1:
            for k in list(f):
                if k.endswith("_2011"):
                    n[k] = ("Census 2011 counted Jammu and Kashmir together with Ladakh", "2011 జనాభా లెక్కల్లో జమ్మూ కాశ్మీర్‌ను, లడఖ్‌ను కలిపి లెక్కించారు")
    if x.get("imr") is not None:
        f["s_infant_deaths"] = x["imr"]
    if "2024-25" in x.get("income", {}):
        f["s_income_per_person"] = x["income"]["2024-25"]
    SK[c] = ({k: (int(v) if isinstance(v, float) and v.is_integer() and k != "s_population_change" else v) for k, v in f.items() if v is not None}, n)
keys = [m.key for m in STATE]
(OUT / "matrix/state.json").write_text(FMT({"metrics": keys, "units": [f"s:{c}" for c in SK], "values": [[SK[c][0].get(k) for k in keys] for c in SK]}), encoding="utf-8")
print("states", {k: sum(k in f for f, _ in SK.values()) for k in keys})
SN = {1: "Jammu and Kashmir", 2: "Himachal Pradesh", 3: "Punjab", 4: "Chandigarh", 5: "Uttarakhand", 6: "Haryana", 7: "Delhi", 8: "Rajasthan", 9: "Uttar Pradesh", 10: "Bihar", 11: "Sikkim",
      12: "Arunachal Pradesh", 13: "Nagaland", 14: "Manipur", 15: "Mizoram", 16: "Tripura", 17: "Meghalaya", 18: "Assam", 19: "West Bengal", 20: "Jharkhand", 21: "Odisha", 22: "Chhattisgarh",
      23: "Madhya Pradesh", 24: "Gujarat", 27: "Maharashtra", 28: "Andhra Pradesh", 29: "Karnataka", 30: "Goa", 31: "Lakshadweep", 32: "Kerala", 33: "Tamil Nadu", 34: "Puducherry",
      35: "Andaman and Nicobar Islands", 36: "Telangana", 37: "Ladakh", 38: "Dadra and Nagar Haveli and Daman and Diu"}
SBY = {m.key: m for m in STATE}
for c, (f, n) in SK.items():
    fs = [fact(SBY[k], v, n.get(k)) for k, v in f.items()]
    if c == 28:
        fs = facts("state", "28") + [x for x in fs if x["key"] not in ("s_population_2011", "s_urban_2011", "s_sex_ratio_2011", "s_literacy_2011", "s_literacy_women_2011")]
    (OUT / f"unit/state/{c}.json").write_text(FMT({"id": f"s:{c}", "name": {"en": SN[c]}, "facts": fs}), encoding="utf-8")

# metrics
rows = []
for m in METRICS + STATE:
    lv = ["state"] if m.key.startswith("s_") else list(dict.fromkeys(levels[m.key]))
    if not lv:
        continue
    r = {"key": m.key, "label": {"en": m.en, "te": m.te}, "unit": m.unit, "group": m.group, "levels": lv, "as_of": m.as_of, "source": m.source, "better": m.better, "format": m.format, "kind": m.kind}
    if m.period[0]:
        r["period"] = {k: x for k, x in zip(("en", "te"), m.period) if x}
    if m.note[0]:
        r["note"] = {k: x for k, x in zip(("en", "te"), m.note) if x}
    if m.method:
        r["method"] = m.method
    if m.unit_label:
        r["unit_label"], r["rate"] = dict(zip(("en", "te"), m.unit_label)), True
    other = {}
    for lev in ("district", "mandal"):
        if lev in lv:
            ss = sorted({f["source"] for u in vals[lev] for f in facts(lev, u) if f["key"] == m.key})
            if ss and ss != [m.source]:
                other[lev] = ss
    if other:
        r["sources_by_level"] = other
    if m.key.startswith("s_"):
        r["scope"] = "india"
    rows.append(r)
for no, (key, en, te, better) in HEALTH.items():
    rows.append({"key": key, "label": {"en": en, "te": te}, "unit": "%", "group": "health", "levels": [], "as_of": "2024", "source": NFHS, "better": better, "format": "0.0", "kind": "official",
                 "period": {"en": "Health survey 2023-24, 13 old districts", "te": "ఆరోగ్య సర్వే 2023-24, పాత 13 జిల్లాలు"}})
(OUT / "metrics.json").write_text(FMT(rows), encoding="utf-8")
Path(W / "build.log").write_text("\n".join(log))
if PEOPLE:
    (OUT / "years").mkdir()
    ys = sorted(PEOPLE["ghsl"], key=int)
    how = {"source": "src:ghsl-pop", "kind": "estimated", "method": "GHS-POP R2023A cells of 100 m, summed over today's borders; every fifth year. A model: it can differ from the census."}
    dd = sorted(DIST, key=int); tot = {d: [sum(PEOPLE["ghsl"][y][m] for m in MND[d]) for y in ys] for d in dd}
    (OUT / "years/district.json").write_text(FMT({"years": [int(y) for y in ys], "units": ["d:" + d for d in dd], "values": [[round(v, -2) for v in tot[d]] for d in dd], **how}), encoding="utf-8")
    mm = sorted(trust, key=int)
    (OUT / "years/mandal.json").write_text(FMT({"years": [int(y) for y in ys], "units": ["m:" + m for m in mm], "values": [[round(PEOPLE["ghsl"][y][m], -2) for y in ys] for m in mm], **how}), encoding="utf-8")
    (OUT / "years/state.json").write_text(FMT({"years": [2011, 2016, 2021, 2026, 2031, 2036], "units": [f"s:{c}" for c in SK if "projection" in ST[str(c)]],
        "values": [[int(ST[str(c)]["projection"][str(y)] * 1000) for y in (2011, 2016, 2021, 2026, 2031, 2036)] for c in SK if "projection" in ST[str(c)]],
        "source": "src:projection-2036", "kind": "official", "note": {"en": "Projection of 2019, 1 July of each year", "te": "2019లో వేసిన అంచనా, ప్రతి సంవత్సరం జూలై 1కి"}}), encoding="utf-8")
print(len(rows), "metrics;", len(log), "remarks in build.log")
