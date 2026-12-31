"""Read an OpenStreetMap extract once and keep what the building join needs (work file, NEVER published or uploaded).

python pipelines/buildings/osm_prep.py IN.osm.pbf OUT.pkl

OUT holds: state, districts, heights (outline, metres from tags), marks (type code and public name of places and buildings that passed the no-label rules).
The areas to be cleared are not in it: part.py makes them again in memory and never writes them.
This script prints nothing about removed objects, not even how many there were.
"""
from __future__ import annotations
import pickle, re, sys
from pathlib import Path
import osmium, osmium.filter, shapely

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pipelines.common.no_label import NoLabel, is_home  # noqa: E402
from pipelines.buildings.names import MORE  # noqa: E402


WORSHIP = {"temple", "church", "mosque", "cathedral", "chapel", "shrine", "gurdwara", "religious", "monastery"}
B = {**{k: 1 for k in ("house", "residential", "detached", "semidetached_house", "terrace", "bungalow", "hut", "villa", "cabin")},
     "apartments": 2, "dormitory": 2, "hostel": 2,
     **{k: 3 for k in ("retail", "commercial", "supermarket", "kiosk", "hotel", "shop", "mall")}, "office": 4,
     **{k: 5 for k in ("industrial", "warehouse", "factory", "manufacture")},
     **{k: 6 for k in ("school", "college", "university", "kindergarten")}, "hospital": 7, "clinic": 7,
     **{k: 8 for k in WORSHIP}, **{k: 9 for k in ("government", "public", "civic", "fire_station")},
     **{k: 10 for k in ("farm", "farm_auxiliary", "barn", "shed", "greenhouse", "cowshed", "sty", "stable")},
     **{k: 11 for k in ("train_station", "transportation", "station", "bus_station", "terminal")}}
AMENITY = {**{k: 6 for k in ("school", "college", "university", "kindergarten")}, **{k: 7 for k in ("hospital", "clinic", "doctors")},
           "place_of_worship": 8, "monastery": 8, **{k: 9 for k in ("townhall", "courthouse", "police", "post_office", "fire_station", "public_building")},
           "bus_station": 11, "ferry_terminal": 11, "bank": 4,
           **{k: 3 for k in ("restaurant", "fast_food", "cafe", "pharmacy", "marketplace", "cinema", "fuel", "bar", "food_court")}}


def kind(t: dict) -> tuple[int, bool]:
    """(type code, the tags describe the building itself)"""
    b = t.get("building")
    if t.get("amenity") in AMENITY: return AMENITY[t["amenity"]], bool(b)
    if t.get("healthcare"): return 7, bool(b)
    if t.get("railway") == "station" or t.get("aeroway") == "terminal": return 11, bool(b)
    if t.get("office") == "government": return 9, bool(b)
    if b in B: return B[b], True
    if t.get("tourism") in ("hotel", "guest_house", "motel"): return 3, bool(b)
    if t.get("shop") and t["shop"] not in ("vacant", "no"): return 3, bool(b)
    if t.get("office"): return 4, bool(b)
    if t.get("landuse") == "industrial" or t.get("man_made") == "works" or t.get("industrial"): return 5, bool(b)
    return 0, False


# a practitioner or resident named on the map is a private person
PERSON = re.compile(r"(?i)\b(dr|mr|mrs|ms|smt|prof|advocate|surgeon|physician|residence|house of|m\.?b\.?b\.?s)\b|\bhouse$")


def public_name(t: dict, k: int, rules: NoLabel) -> str | None:
    """Names of institutions only; never of small practices or shops, which often carry a person's name."""
    big = t.get("shop") in ("mall", "department_store") or t.get("tourism") == "hotel" or t.get("amenity") == "cinema"
    if not (k in (5, 6, 7, 8, 9, 11) or big) or t.get("amenity") == "doctors": return None
    if t.get("landuse") == "industrial" and not t.get("name"): return None
    if k == 7 and not (t.get("amenity") == "hospital" or t.get("building") == "hospital" or t.get("healthcare") == "hospital"): return None
    n = (t.get("name:en") or t.get("name") or "").strip()
    if not 3 <= len(n) <= 80 or PERSON.search(n) or re.search(r"\d{6}|#", n): return None
    return n if rules.name_ok(n) and not MORE.search(n) else None


KEYS = ("building", "amenity", "healthcare", "railway", "aeroway", "office", "shop", "tourism", "landuse", "man_made", "industrial",
        "boundary", "military", "aerodrome:type", "aerodrome", "operator:type", "generator:source", "plant:source", "resource",
        "mineral", "name", "radar", "tower:type")


def metres(t: dict) -> float:
    """Height of a building from its own tags: height, or floors times 3 m plus 1 m parapet. 0 = not known."""
    def num(v):
        m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*m?\s*", v or ""); return float(m[1]) if m else 0.0
    h, f = num(t.get("height") or t.get("building:height")), num(t.get("building:levels"))
    h = h if 2.5 <= h <= 200 else 0.0
    f = f if 1 <= f <= 50 else 0.0
    if h and kind(t)[0] != 8 and (h > f * 6 + 10 if f else h > 60): h = 0.0     # typing errors such as one floor with 100 m
    return h or (f * 3.0 + 1.0 if f else 0.0)


def main(src: str, dst: str) -> None:
    rules, wkb = NoLabel(), osmium.geom.WKBFactory()
    out = {"state": None, "districts": [], "marks": [], "heights": []}   # marks: (geometry, is_area, own building, type, name)
    fp = osmium.FileProcessor(src).with_areas(osmium.filter.KeyFilter(*KEYS)).with_filter(osmium.filter.KeyFilter(*KEYS))
    for o in fp:
        node, area = o.is_node(), o.is_area()
        if not (node or area): continue
        t = {x.k: x.v for x in o.tags}
        if set(t) == {"building"} and t["building"] == "yes": continue
        if area and t.get("boundary") == "administrative" and t.get("admin_level") in ("4", "5"):
            g = shapely.make_valid(shapely.from_wkb(wkb.create_multipolygon(o)))
            if t["admin_level"] == "4":
                if t.get("name:en", t.get("name")) == "Andhra Pradesh": out["state"] = g
            else: out["districts"].append((t.get("name:en") or t.get("name"), g))
            continue
        tall = metres(t) if area and t.get("building") else 0.0
        if not kind(t)[0] and not tall: continue       # cheap test first
        t = rules.clean(t)
        if t is None: continue
        k, own = kind(t)
        if not k and not tall: continue
        try:
            g = shapely.from_wkb(wkb.create_point(o) if node else wkb.create_multipolygon(o))
        except Exception:
            continue
        if tall: out["heights"].append((g, tall))
        if k: out["marks"].append((g, area, own, k, None if is_home(t) else public_name(t, k, rules)))
    Path(dst).write_bytes(pickle.dumps(out))
    print("state outline:", out["state"] is not None, "| districts:", len(out["districts"]), "| marks:", len(out["marks"]),
          "| with name:", sum(m[4] is not None for m in out["marks"]))


if __name__ == "__main__":
    main(*sys.argv[1:3])
