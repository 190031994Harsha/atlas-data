"""Read an OpenStreetMap extract once and keep what the building join needs (work file, NEVER published or uploaded).

python pipelines/buildings/osm_prep.py IN.osm.pbf OUT.pkl

OUT holds: cuts (areas of the no-label rules; buildings touching them are left out completely), state, districts,
marks (type code and public name of places and buildings that passed the no-label rules).
This script prints nothing about removed objects, not even how many there were.
"""
from __future__ import annotations
import pickle, re, sys
from pathlib import Path
import osmium, shapely, yaml

RULES = Path(__file__).resolve().parents[2] / "rules/no_label.yaml"


def _hit(cond: dict, tags: dict) -> bool:
    """All keys of one condition must fit. '*' any value, a list = any of, '!x' = none of (a missing tag fits)."""
    for k, want in cond.items():
        have = tags.get(k)
        want = want if isinstance(want, list) else [want]
        vals = [v.strip() for v in have.split(";")] if have else []
        no = [w[1:] for w in want if str(w).startswith("!")]
        yes = [w for w in want if not str(w).startswith("!")]
        if no and any(v in no for v in vals): return False
        if yes and not (vals and ("*" in yes or any(v in yes for v in vals))): return False
    return True


class Rules:
    def __init__(self, path: Path = RULES):
        self.groups = []
        for g in yaml.safe_load(path.read_text("utf-8"))["groups"]:
            if g["action"] == "strip": continue
            words = [re.compile(r"\b" + re.escape(w) + r"\b", re.I) for w in g.get("name_words", [])]
            words += [re.compile(w) for w in g.get("name_regex", [])]
            self.groups.append((g["action"], g.get("osm_any", []), words, g.get("ignore_when", [])))

    def name_ok(self, *names: str | None) -> bool:
        return not any(p.search(n) for n in names if n for _, _, ps, _ in self.groups for p in ps)

    def action(self, tags: dict) -> str | None:
        """'cut', 'drop' or None."""
        names = [v for k, v in tags.items() if k in ("name", "operator", "official_name", "alt_name", "short_name", "old_name")
                 or k.startswith("name:")]
        found = None
        for act, conds, words, ignore in self.groups:
            hit = any(_hit(c, tags) for c in conds)
            if not hit and not any(_hit(c, tags) for c in ignore):
                hit = any(p.search(n) for n in names for p in words)
            if hit:
                if act == "cut": return "cut"
                found = act
        return found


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


def public_name(t: dict, k: int, rules: Rules) -> str | None:
    """Names of institutions only; never of small practices or shops, which often carry a person's name."""
    big = t.get("shop") in ("mall", "department_store") or t.get("tourism") == "hotel" or t.get("amenity") == "cinema"
    if not (k in (5, 6, 7, 8, 9, 11) or big) or t.get("amenity") == "doctors": return None
    if t.get("landuse") == "industrial" and not t.get("name"): return None
    if k == 7 and not (t.get("amenity") == "hospital" or t.get("building") == "hospital" or t.get("healthcare") == "hospital"): return None
    n = (t.get("name:en") or t.get("name") or "").strip()
    if not 3 <= len(n) <= 80 or PERSON.search(n) or re.search(r"\d{6}", n): return None
    return n if rules.name_ok(n) else None


KEYS = ("building", "amenity", "healthcare", "railway", "aeroway", "office", "shop", "tourism", "landuse", "man_made", "industrial",
        "boundary", "military", "aerodrome:type", "aerodrome", "operator:type", "generator:source", "plant:source", "resource",
        "mineral", "name", "radar", "tower:type")


def main(src: str, dst: str) -> None:
    rules, wkb = Rules(), osmium.geom.WKBFactory()
    out = {"cuts": [], "state": None, "districts": [], "marks": []}   # marks: (geometry, is_area, own building, type, name)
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
        act = rules.action(t)
        if act == "drop" or (act and node): continue
        if act != "cut":
            k, own = kind(t)
            if not k: continue
        try:
            g = shapely.from_wkb(wkb.create_point(o) if node else wkb.create_multipolygon(o))
        except Exception:
            continue
        if act == "cut": out["cuts"].append(shapely.make_valid(g)); continue
        out["marks"].append((g, area, own, k, public_name(t, k, rules)))
    Path(dst).write_bytes(pickle.dumps(out))
    print("state outline:", out["state"] is not None, "| districts:", len(out["districts"]), "| marks:", len(out["marks"]),
          "| with name:", sum(m[4] is not None for m in out["marks"]))


if __name__ == "__main__":
    main(*sys.argv[1:3])
