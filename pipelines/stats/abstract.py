"""Columns of the Statistical Abstract 2024 for its 26 districts, each checked against the printed state row."""
import re

N26 = {"srikakulam": 519, "vizianagaram": 521, "parvathipurammanyam": 743, "allurisitharamaraju": 745, "visakhapatnam": 520, "anakapalli": 744, "kakinada": 746,
       "drbrambedkarkonaseema": 747, "eastgodavari": 505, "westgodavari": 523, "eluru": 748, "krishna": 510, "ntr": 749, "guntur": 506, "bapatla": 750,
       "palnadu": 751, "prakasam": 517, "spsnellore": 515, "kurnool": 511, "nandyal": 755, "ananthapuramu": 502, "srisathyasai": 754, "ysr": 504, "annamayya": 753,
       "chittoor": 503, "tirupati": 752}
OTHER = {"drbrakonaseema": 747, "konaseema": 747, "nellore": 515, "ysrkadapa": 504, "srisatyasai": 754, "sripottisriramulunellore": 515, "allurisitaramaraju": 745,
         "ntrdistrict": 749, "ysrdistrict": 504, "ananthapur": 502, "anantapuramu": 502, "drbrambedkarkonasema": 747}
TABLES = {  # key: table, printed column number, how the state row relates
    "health_centres": ("2.8", 13, "sum"), "hospital_beds": ("2.8", 19, "sum"), "hospitals": ("2.8", 12, "sum"), "rain_actual": ("3.3", 8, None), "rain_normal": ("3.3", 3, None),
    "land_total": ("4.2", 3, "sum"), "land_forest": ("4.2", 4, "sum"), "land_sown": ("4.2", 12, "sum"), "irrigated_net": ("5.3", 8, "sum"), "roads_km": ("11.4", 22, "sum"),
    "colleges_junior": ("18.19", 5, "sum"), "ration_cards": ("25.24", 6, "sum"), "anganwadis": ("25.28", 4, "sum"), "pensions": ("25.34", 44, "sum"),
    "bank_branches": ("15.1", 7, "sum"), "bank_deposits": ("15.1", 11, "sum"), "power_per_person": ("10.4", 8, None), "vehicles": ("11.2", 38, "sum")}


def district(s):
    s = re.sub(r"[^a-z]", "", (s or "").lower())
    return N26.get(s) or OTHER.get(s)


def number(c):
    c = (c or "").replace(",", "").replace(" ", "")
    return float(c) if re.fullmatch(r"-?\d+(\.\d+)?", c) else (0.0 if c in ("-", "–") else None)


def read(ab):
    out, lost = {}, []
    for key, (table, col, how) in TABLES.items():
        d, state = {}, None
        for _, tb in ab[table]:
            for x in tb:
                hit = next(((i, j) for i, r in enumerate(x[:5]) for j, c in enumerate(r) if re.sub(r"\s", "", c or "") == f"({col})"), None)
                if not hit or not any(district(r[1]) for r in x):
                    continue
                for r in x[hit[0] + 1:]:
                    v = number(r[hit[1]])
                    if v is None:
                        continue
                    if "ANDHRA" in (r[0] or "").upper() + (r[1] or "").upper():
                        state = v
                    elif district(r[1]):
                        d[str(district(r[1]))] = v
                    elif r[1]:
                        lost.append((key, r[1]))
        good = len(d) == 26 and (how is None or (state and abs(sum(d.values()) - state) <= max(2, 0.002 * state)))
        print(f"abstract {key}: {len(d)} districts, sum {sum(d.values()):.0f}, state {state}, {'ok' if good else 'NOT USED'}")
        if good:
            out[key] = (d, state)
    # schools: a block per district that ends with its total
    d, cur, state = {}, None, None
    for _, tb in ab["18.8"]:
        for x in tb:
            col = next(j for r in x[:4] for j, c in enumerate(r) if (c or "").strip() == "(3)")
            for r in x:
                name = next((c for c in r[1:3] if district(c)), None)
                if name:
                    cur = str(district(name))
                elif re.search("ANDHRA", " ".join(c or "" for c in r[:3])):
                    cur = "state"
                elif re.match(r"(?i)total", (r[0] or r[1] or "").strip()) and cur:
                    v = number(next((c for c in r[max(2, col - 1):col + 2] if number(c) is not None), None))
                    if cur == "state":
                        state = v
                    else:
                        d[cur] = v
                    cur = None
    good = len(d) == 26 and state and abs(sum(d.values()) - state) <= 2
    print(f"abstract schools: {len(d)} districts, sum {sum(v or 0 for v in d.values()):.0f}, state {state}, {'ok' if good else 'NOT USED'}")
    if good:
        out["schools"] = (d, state)
    if lost:
        print("names not known", lost[:20])
    return out
