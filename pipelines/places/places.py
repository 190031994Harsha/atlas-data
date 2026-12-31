"""Places of interest: OpenStreetMap first, Overture only where nothing of the same kind and similar name is near.

    python -m pipelines.places.places AP.osm.pbf RAW.osm.pbf OVERTURE.parquet OUT.ndjson

AP is the cleaned extract. RAW is read only to learn which areas must be cleared (in memory); Overture points in them are dropped.
"""
from __future__ import annotations
import json, re, sys
from collections import Counter, defaultdict
import numpy as np
import osmium, osmium.filter
import pyarrow.parquet as pq
import shapely
from rapidfuzz import fuzz
from scipy.spatial import cKDTree
from pipelines.base.fold import fold
from pipelines.base.osm_telugu import Telugu
from pipelines.common.no_label import CONTACT, HOME_NAME, NoLabel
from pipelines.common.osm_filter import cut_areas

AMENITY = {**dict.fromkeys("restaurant cafe fast_food food_court ice_cream bar pub biergarten".split(), ("food", 7)),
           "hospital": ("health", 6), "clinic": ("health", 6), "doctors": ("health", 7), "dentist": ("health", 7), "pharmacy": ("health", 7),
           "school": ("school", 7), "kindergarten": ("school", 8), "college": ("college", 5), "university": ("college", 3),
           "place_of_worship": ("worship", 6), "fuel": ("fuel", 6), "charging_station": ("charger", 6), "bank": ("bank", 7), "atm": ("bank", 9),
           "police": ("police", 6), "post_office": ("post", 7), "townhall": ("office", 6), "courthouse": ("office", 6), "marketplace": ("market", 5),
           "bus_station": ("bus", 4), "library": ("other", 6), "cinema": ("other", 6), "theatre": ("other", 6), "community_centre": ("other", 8), "fire_station": ("other", 7)}
TOURISM = {"museum": ("museum", 3), "gallery": ("museum", 5), "viewpoint": ("viewpoint", 5), "attraction": ("sight", 4), "zoo": ("sight", 3), "theme_park": ("sight", 4),
           "artwork": ("sight", 7), "aquarium": ("sight", 4), **dict.fromkeys("hotel guest_house hostel motel resort chalet apartment".split(), ("hotel", 6))}
LEISURE = {"park": ("park", 5), "garden": ("park", 6), "nature_reserve": ("park", 3), "stadium": ("sport", 4), "sports_centre": ("sport", 6), "pitch": ("sport", 8),
           "swimming_pool": ("sport", 8), "beach_resort": ("hotel", 6), "water_park": ("sight", 5)}
NATURAL = {"beach": ("beach", 3), "peak": ("sight", 6), "cave_entrance": ("sight", 4), "water": ("water", 6), "spring": ("water", 7)}


# Places that everybody knows and whose entry in OpenStreetMap carries no sign of it. Looked at one by one.
KNOWN = {"o:w1413444562": 2}      # the Kanaka Durga temple on the hill at Vijayawada


def osm_kind(t: dict[str, str]) -> tuple[str, int] | None:
    """Category of the contract and first rank (0 most important, 9 least)."""
    if t.get("disused") == "yes" or t.get("abandoned") == "yes": return None
    if t.get("aeroway") == "aerodrome": return ("airport", 1 if t.get("iata") else 4)
    if t.get("railway") in ("station", "halt"): return ("rail", 3 if t["railway"] == "station" else 5) if t.get("station") != "subway" else ("rail", 4)
    if t.get("industrial") == "port" or t.get("landuse") == "port" or "harbour" in t or t.get("seamark:type") == "harbour": return ("port", 2)
    if t.get("barrier") == "toll_booth": return ("toll", 5)
    for key, table in (("amenity", AMENITY), ("tourism", TOURISM), ("leisure", LEISURE), ("natural", NATURAL)):
        if t.get(key) in table: return table[t[key]]
    if t.get("waterway") == "waterfall": return ("sight", 4)
    if t.get("waterway") in ("dam", "weir"): return ("water", 4 if t["waterway"] == "dam" else 7)
    if "historic" in t and t["historic"] != "no": return ("sight", 5)
    if "healthcare" in t: return ("health", 7)
    if t.get("power") == "plant": return ("power", 4)
    if "shop" in t and t["shop"] not in ("vacant", "no"): return ("shop", 5 if t["shop"] == "mall" else 7 if t["shop"] in ("supermarket", "department_store") else 8)
    if "office" in t: return ("office", 6 if t["office"] == "government" else 8)
    if t.get("man_made") == "works" or t.get("landuse") == "industrial": return ("factory", 6)
    if t.get("highway") == "bus_stop": return ("bus", 8)
    if t.get("highway") in ("rest_area", "services"): return ("other", 6)
    return None


OVERTURE = {
    "health": "hospital pharmacy_and_drug_store dental_clinic diagnostics_imaging_or_lab_service health_care outpatient_care_facility specialized_medical_facility pediatric_clinic vision_or_eye_care_clinic surgery",
    "food": "restaurant casual_eatery cafe fast_food_restaurant coffee_shop smoothie_juice_bar non_alcoholic_beverage_venue bakery",
    "shop": "shopping fashion_and_apparel_store hardware_home_and_garden_store electronics_store food_and_beverage_store specialty_store sporting_goods_store shopping_mall books_music_and_video_store warehouse_club_store department_store convenience_store flowers_and_gifts_store toys_and_games_store office_supply_store auto_dealer vehicle_parts_store",
    "worship": "hindu_place_of_worship christian_place_of_worship muslim_place_of_worship buddhist_place_of_worship sikh_place_of_worship jain_place_of_worship",
    "school": "high_school elementary_school preschool specialty_school", "college": "college_university", "hotel": "hotel lodging resort", "bank": "bank_or_credit_union atm",
    "fuel": "gas_station fueling_station", "charger": "ev_charging_station", "office": "government_office", "police": "police_station", "post": "post_office",
    "sight": "historic_site monument waterfall castle fort", "museum": "museum art_gallery", "park": "park national_park garden", "beach": "beach",
    "rail": "train_station", "airport": "airport", "sport": "stadium_arena sport_or_fitness_facility swimming_pool", "factory": "manufacturer", "market": "farmers_market market",
    "other": "movie_theater library community_center theatre_venue",
}
OV_KIND = {c: k for k, v in OVERTURE.items() for c in v.split()}
OV_RANK = {"health": 7, "food": 8, "shop": 9, "worship": 7, "school": 8, "college": 6, "hotel": 7, "bank": 8, "fuel": 7, "charger": 7, "office": 8, "police": 7, "post": 8, "sight": 6,
           "museum": 5, "park": 7, "beach": 5, "rail": 6, "airport": 5, "sport": 8, "factory": 8, "market": 7, "other": 8}
LIKE = {"college": "school", "museum": "sight", "viewpoint": "sight", "market": "shop", "water": "sight", "beach": "sight", "park": "sight", "charger": "fuel"}   # kinds that are easily confused
PERSON = re.compile(r"^\s*(dr|adv|advocate|ca|prof|mr|mrs|ms|smt|sri\s+\w+\s+garu)\b[.\s]", re.I)     # a person, not a place
JUNK = re.compile(r"https?:|www\.|@|\d{7,}|[\U0001F300-\U0001FAFF]")
DOCTOR = re.compile(r"^\s*dr\b(?!.*\b(hospitals?|clinic|nursing|care|cent(?:re|er)|college|school|university|statue|park|museum|bhavan|stadium|library|colony|circle|road|hall|temple|station|dental|eye|diagnostics?|medical|laborator\w+)\b)", re.I)     # a doctor's own name, not a place
INDIC = re.compile(r"[\u0c00-\u0c7f]")
ELSEWHERE = re.compile(r",\s*(goa|kerala|tamil ?nadu|karnataka|telangana|odisha|maharashtra|delhi|hyderabad|chennai|bangalore|bengaluru|mumbai|kolkata|india)\s*$", re.I)
GRID = 111_320.0


def names(tags: dict[str, str]) -> tuple[str, str]:
    name, te, en = tags.get("name", ""), tags.get("name:te", ""), tags.get("name:en", "")
    if not te and INDIC.search(name): te = name
    if not en and re.search(r"[A-Za-z]", name): en = name
    return re.sub(r"\s+", " ", en).strip()[:80], re.sub(r"\s+", " ", te).strip()[:80]


def state_area(path: str):
    make = osmium.geom.WKBFactory()
    for a in osmium.FileProcessor(path).with_areas().with_filter(osmium.filter.TagFilter(("ISO3166-2", "IN-AP"))):
        if a.is_area() and a.tags.get("boundary") == "administrative":
            return shapely.from_wkb(make.create_multipolygon(a))
    raise SystemExit("state outline not found")


def from_osm(path: str) -> list[dict]:
    rows, make = [], osmium.geom.WKBFactory()
    fp = osmium.FileProcessor(path).with_areas().with_filter(osmium.filter.KeyFilter("name", "name:en", "name:te"))
    for o in fp:
        tags = {x.k: x.v for x in o.tags}
        kind = osm_kind(tags)
        if not kind: continue
        if o.is_node(): oid, at = f"o:n{o.id}", (o.lon, o.lat)
        elif o.is_area():
            try: p = shapely.from_wkb(make.create_multipolygon(o)).representative_point()
            except RuntimeError: continue
            oid, at = f"o:{'w' if o.from_way() else 'r'}{o.orig_id()}", (p.x, p.y)
        elif o.is_way() and not o.is_closed():
            n = [x for x in o.nodes if x.location.valid()]
            if not n: continue
            oid, at = f"o:w{o.id}", (n[len(n) // 2].lon, n[len(n) // 2].lat)
        else: continue
        k, r = kind
        en, te = names(tags)
        en, te = ('' if JUNK.search(x) or CONTACT.search(x) else x for x in (en, te))      # numbers of telephones, addresses of web pages
        if not en and not te: continue
        if DOCTOR.search(en) or HOME_NAME.search(en): continue
        if tags.get("amenity") == "hospital" and (tags.get("emergency") == "yes" or tags.get("beds") or "wikidata" in tags): r = 5
        if "wikidata" in tags or "wikipedia" in tags:
            r = max(0, min(r - 2, 3) if k in ("sight", "worship", "museum", "park", "beach", "water", "college", "airport", "port") else r if k == "rail" else r - 1)
        r = KNOWN.get(oid, r)
        rows.append({"id": oid, "k": k, "en": en, "te": te, "r": r, "at": at, "by": tags.get("name:te:by") if te else None})
    return rows


def water_areas(path: str):
    """Rivers and lakes as areas: a bank does not stand in the Krishna."""
    make, got = osmium.geom.WKBFactory(), []
    f = osmium.filter.TagFilter(("natural", "water"), ("waterway", "riverbank"))
    for a in osmium.FileProcessor(path).with_areas(f).with_filter(f):
        if a.is_area():
            try: got.append(shapely.make_valid(shapely.from_wkb(make.create_multipolygon(a))))
            except RuntimeError: pass
    return shapely.STRtree(got)


DRY = {"shop", "bank", "office", "health", "school", "college", "food", "hotel", "fuel", "charger", "police", "post", "factory", "market", "rail", "bus"}


def xy(rows): return np.array([[a[0] * GRID * np.cos(np.radians(16)), a[1] * GRID] for a in (r["at"] for r in rows)]).reshape(-1, 2)


def similar(a: dict, b: dict) -> bool:
    if LIKE.get(a["k"], a["k"]) != LIKE.get(b["k"], b["k"]): return False
    return any(x and y and fuzz.token_set_ratio(x, y) >= 80 for x in a["f"] for y in b["f"])


def main(ap: str, raw: str, overture: str, out: str) -> None:
    rules, count = NoLabel(), Counter()
    fine = lambda k, *n: all(rules.name_ok(x, k=k, **{"fuel": {"amenity": "fuel"}, "rail": {"railway": "station"}}.get(k, {})) for x in n)
    rows = [r for r in from_osm(ap) if fine(r["k"], r["en"], r["te"])]
    seen, clean = {}, []
    for r in sorted(rows, key=lambda r: r["r"]):                    # a school as point and as area: keep one
        r["f"] = [fold(r["en"]) if r["en"] else "", fold(r["te"]) if r["te"] else ""]
        key = (r["k"], r["f"][0] or r["f"][1], round(r["at"][0], 3), round(r["at"][1], 3))
        if key in seen: continue
        seen[key] = 1; clean.append(r)
    rows = clean
    count["OpenStreetMap"] = len(rows)
    state, areas = state_area(ap), cut_areas(raw)
    t = pq.read_table(overture)
    pts = shapely.from_wkb(t["geometry"].to_pylist()); shapely.prepare(state)
    inside = shapely.contains(state, pts)
    blocked = areas.points_inside(shapely.get_x(pts), shapely.get_y(pts))
    extra = []
    data = t.select(["id", "names", "basic_category", "confidence", "operating_status"]).to_pylist()
    for row, p, ok, no in zip(data, pts, inside, blocked):
        if not ok: continue
        count["Overture in the state"] += 1
        k = OV_KIND.get(row["basic_category"] or "")
        name = re.sub(r"\s+", " ", (row["names"] or {}).get("primary") or "").strip()
        if not k: count["left out: kind not used"] += 1; continue
        # sights, parks and beaches are often put at the wrong spot ("..., Goa" in Vijayawada): only sure ones
        if (row["confidence"] or 0) < (0.85 if k in ("sight", "park", "beach", "museum", "airport", "rail") else 0.6) or ELSEWHERE.search(name) or row["operating_status"] in ("permanently_closed", "temporarily_closed"): count["left out: not sure enough or closed"] += 1; continue
        if len(name) < 3 or len(name) > 70 or JUNK.search(name) or CONTACT.search(name) or PERSON.search(name) or HOME_NAME.search(name): count["left out: name of a person, too short or no name"] += 1; continue
        if no or not fine(k, name): continue        # not counted
        te = name if INDIC.search(name) else ""
        en = "" if te and not re.search(r"[A-Za-z]{3}", name) else name
        extra.append({"id": f"ov:{row['id']}", "k": k, "en": en, "te": te, "r": OV_RANK[k], "at": (p.x, p.y), "c": row["confidence"], "f": [fold(en) if en else "", fold(te) if te else ""]})
    extra.sort(key=lambda r: (-r["c"], r["id"]))
    everything = rows + extra
    near = cKDTree(xy(everything)).query_ball_point(xy(extra), 80, workers=-1)
    dropped: set[int] = set()
    for i, hood in enumerate(near):
        me = len(rows) + i
        if any(j < me and j not in dropped and similar(extra[i], everything[j]) for j in hood): dropped.add(me)
    count["left out: already there within 80 m"] = len(dropped)
    everything = [r for i, r in enumerate(everything) if i not in dropped]
    count["Overture used"] = len(everything) - len(rows)
    pts = shapely.points([r["at"] for r in everything])
    wet = set(water_areas(ap).query(pts, predicate="within")[0].tolist())
    before = len(everything); everything = [r for i, r in enumerate(everything) if not (i in wet and r["k"] in DRY)]
    count["left out: in the water"] = before - len(everything)
    # Telugu where the source has none: generic words and settlements only (osm_telugu.py); `by` = rule means "written by us"
    telugu = Telugu(); telugu.learn(ap)
    for r in everything:
        if r["te"] or not r["en"]: continue
        got = telugu.te_for(r["en"], r["k"], *r["at"])
        if got and fine(r["k"], got[0]): r["te"] = got[0]; r["by"] = "rule" if got[1] == "rule" else None; count["Telugu name added"] += 1
    # never crowded: in one square of about 600 m only the first 40 of the small ones keep their rank
    square = defaultdict(int)
    for r in sorted(everything, key=lambda r: (r["r"], r["id"].startswith("ov:"), r["id"])):
        if r["r"] >= 7:
            s = (int(r["at"][0] / 0.0055), int(r["at"][1] / 0.0055)); square[s] += 1
            if square[s] > 40: r["r"] = 9
    floor = {0: 5, 1: 7, 2: 9, 3: 10, 4: 11, 5: 12, 6: 12, 7: 13, 8: 14, 9: 14}
    with open(out, "w", encoding="utf-8") as f:
        for r in everything:
            assert fine(r["k"], r["en"], r["te"])
            props = {"id": r["id"], "k": r["k"], "r": r["r"], **({"en": r["en"]} if r["en"] else {}), **({"te": r["te"]} if r["te"] else {}), **({"by": r["by"]} if r.get("by") else {})}
            f.write(json.dumps({"type": "Feature", "tippecanoe": {"minzoom": floor[r["r"]], "layer": "p"}, "properties": props,
                                "geometry": {"type": "Point", "coordinates": [round(r["at"][0], 6), round(r["at"][1], 6)]}}, ensure_ascii=False) + "\n")
    for k, n in count.items(): print(f"{k}: {n}")
    print("kinds", dict(Counter(r["k"] for r in everything).most_common())); print("ranks", dict(sorted(Counter(r["r"] for r in everything).items())))
    print("with Telugu name", sum(bool(r["te"]) for r in everything))


if __name__ == "__main__":
    main(*sys.argv[1:5])
