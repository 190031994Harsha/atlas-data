"""What buildings and grounds are for: outlines and points from the cleaned OpenStreetMap extract, for the town view close up.

    python -m pipelines.civic.civic work/ap.osm.pbf work/civic.pmtiles

The extract has the no-label rules applied already; every name goes through them once more with its kind. No operator, telephone, address or person.
Layer `c`, zoom 14 only. `k` kind, `s` shape: `b` outline of a building, `a` ground around buildings, `n` a point, `l` a line.
Optional: `en`, `te` names, `f` faith (h c m b s j), `l` floors, `h` height in tenths of a metre, `r` form of the roof, `m` roof material, `p` sport, `w` = 1 well known (has an entry in Wikidata or Wikipedia).
"""
from __future__ import annotations
import collections, json, re, subprocess, sys
from pathlib import Path

HALL = re.compile(r"function|kalyana|mandapam|marriage|wedding|convention|banquet|ఫంక్షన్|కళ్యాణ|కల్యాణ", re.I)
MILL = re.compile(r"\b(rice|flour|oil|dal|cotton|spinning|ginning|jute|sugar)\b.*\b(mill|mills|factory|industr\w*)\b|మిల్లు", re.I)
STORE = re.compile(r"godown|warehouse|cold storage|గోదాము", re.I)
FAITH = {"hindu": "h", "christian": "c", "muslim": "m", "buddhist": "b", "sikh": "s", "jain": "j"}
AMENITY = {"hospital": "hospital", "clinic": "clinic", "health_post": "clinic", "doctors": "clinic", "school": "school", "kindergarten": "school", "childcare": "school",
           "college": "college", "university": "college", "place_of_worship": "worship", "fuel": "fuel", "bus_station": "bus", "marketplace": "market",
           "cinema": "cinema", "theatre": "cinema", "townhall": "office", "courthouse": "office", "police": "police", "fire_station": "fire", "post_office": "post", "bank": "bank",
           "library": "library", "community_centre": "hall", "events_venue": "hall", "conference_centre": "hall", "toilets": "toilets", "shelter": "shelter", "parking": "parking",
           "drinking_water": "tap", "fountain": "fountain"}
BUILDING = {"hospital": "hospital", "school": "school", "kindergarten": "school", "college": "college", "university": "college", "temple": "worship", "church": "worship", "mosque": "worship",
            "chapel": "worship", "train_station": "station", "warehouse": "warehouse", "industrial": "factory", "factory": "factory", "stadium": "stadium", "grandstand": "stadium", "supermarket": "mall",
            "apartments": "flats", "dormitory": "hostel", "hotel": "hotel", "roof": "roof", "construction": "site", "hut": "hut", "shed": "shed", "farm_auxiliary": "shed", "barn": "shed", "cowshed": "shed", "government": "office", "public": "office",
            "retail": "shops", "commercial": "shops", "greenhouse": "greenhouse", "ruins": "ruins"}
FAITH_OF = {"temple": "h", "church": "c", "chapel": "c", "mosque": "m"}
# points that are worth nothing without a house around them may stay points: the app joins them with the outline they lie in


def kind_of(t: dict[str, str]) -> str | None:
    """One kind for a feature with these tags, or None."""
    name = " ".join(t.get(k, "") for k in ("name", "name:en", "name:te"))
    if any(t.get(k) in ("yes", "1") for k in ("disused", "abandoned", "demolished")): return None
    if t.get("railway") in ("station", "halt"): return "station"
    if t.get("railway") == "platform": return "platform"
    if t.get("man_made") == "bridge" or t.get("bridge") == "yes": return None
    if t.get("highway") == "bus_stop": return "stop"
    if t.get("highway") == "crossing" or t.get("footway") == "crossing": return "crossing"
    if t.get("highway") == "mini_roundabout": return "island"
    if t.get("barrier") == "toll_booth": return "toll"
    if HALL.search(name) and ("building" in t or t.get("amenity") in ("events_venue", "community_centre", "conference_centre") or "leisure" in t): return "hall"
    if t.get("amenity") in AMENITY: return AMENITY[t["amenity"]]
    if t.get("building") in ("temple", "church", "chapel", "mosque"): return "worship"
    if t.get("shop") == "mall" or t.get("shop") in ("department_store", "supermarket"): return "mall"
    if t.get("healthcare") in ("hospital", "centre", "clinic"): return "hospital" if t["healthcare"] == "hospital" else "clinic"
    if t.get("leisure") == "stadium": return "stadium"
    if t.get("leisure") in ("pitch", "track", "playground", "swimming_pool", "bleachers"): return {"pitch": "pitch", "track": "track", "playground": "play", "swimming_pool": "pool", "bleachers": "seats"}[t["leisure"]]
    if t.get("tourism") in ("museum", "gallery"): return "museum"
    if t.get("tourism") in ("hotel", "guest_house"): return "hotel"
    if t.get("tourism") == "hostel": return "hostel"
    if t.get("tourism") == "artwork" or t.get("historic") in ("memorial", "monument", "statue"): return "statue"
    if t.get("historic") in ("fort", "castle", "city_gate", "ruins", "archaeological_site"): return "fort"
    if t.get("office") == "government": return "office"
    if t.get("landuse") == "religious": return "worship"
    if t.get("landuse") == "education": return "school"
    solid = "building" in t or t.get("man_made") == "works" or t.get("landuse") == "industrial"
    if solid and MILL.search(name): return "mill"
    if solid and STORE.search(name): return "warehouse"
    if t.get("man_made") == "works": return "factory"
    if t.get("building") in BUILDING: return BUILDING[t["building"]]
    if t.get("barrier") in ("wall", "city_wall", "fence", "retaining_wall", "hedge", "jersey_barrier", "median"): return {"wall": "wall", "city_wall": "rampart", "fence": "fence", "retaining_wall": "wall", "hedge": "hedge", "jersey_barrier": "divider", "median": "divider"}[t["barrier"]]
    if t.get("barrier") == "gate": return "gate"
    if t.get("man_made") == "pier": return "pier"
    if t.get("man_made") == "water_well": return "well"
    if t.get("man_made") == "flagpole": return "flag"
    if t.get("man_made") == "pond" or t.get("landuse") == "aquaculture": return "pond"
    if t.get("landuse") == "salt_pond": return "salt"
    if t.get("landuse") == "orchard": return "grove"
    if t.get("landuse") == "cemetery": return "graves"
    if t.get("landuse") == "construction": return "site"
    if t.get("waterway") in ("weir", "lock_gate", "sluice_gate", "floodgate"): return "gates"
    if t.get("roof:material") == "thatch": return "hut"
    if t.get("roof:shape") or t.get("roof:material") or t.get("building:levels"): return "house"
    return None


LINE = {"wall", "rampart", "fence", "hedge", "divider", "pier", "gates", "crossing", "platform", "track"}
GROUND = {"school", "college", "hospital", "worship", "bus", "market", "fuel", "office", "mill", "warehouse", "factory", "hall", "mall", "stadium", "station", "hotel", "police", "fort", "museum", "fire", "cinema"}
NAMED = GROUND | {"post", "bank", "library", "stop", "statue", "toll", "gates", "pond"}
# the same tests as tools/check_common.py: homes and practices with the name of a person
HOME = re.compile(r"(?i)['’]s? (?:house|home|residence|room|flat)$|\bresidence of\b|\b(?:my|our) (?:own )?(?:sweet )?(?:home|house)$|\b(?:smt|mr|mrs|shri|sri)\b.{2,40}\b(?:residence|illu)$")
DOCTOR = re.compile(r"(?i)^dr\b\.?\s*\w")


def _ships() -> re.Pattern:
    """The ship-style pattern of the rule file, blind to case: maps write such names in any spelling (found by a tester, 31 December 2026)."""
    import yaml
    from pipelines.common.no_label import RULES
    raw = yaml.safe_load(RULES.read_text(encoding="utf-8"))
    return re.compile("|".join(p for g in raw["groups"] for p in g.get("name_regex", []) if "INS" in p), re.I)


SHIPS = _ships()


def forbidden(t: dict[str, str]) -> bool:
    return any(SHIPS.search(v) for k, v in t.items() if "name" in k)


def number(v: str | None, factor: float, top: float) -> int | None:
    m = re.match(r"^\s*(\d{1,3}(?:\.\d+)?)\s*(?:m|metres?)?\s*$", v or "")
    return round(float(m[1]) * factor) if m and 0 < float(m[1]) <= top else None


def props_of(t: dict[str, str], k: str, rules, names) -> dict | None:
    p: dict = {"k": k}
    # small clinics often carry the name of a doctor: only their kind is kept. Of points called hospital only the names that say so
    if k in NAMED:
        en, te = names(t)
        for key, v in (("en", en), ("te", te)):
            if k == 'hospital' and re.search(r"\bdr\b", v, re.I): continue
            if v and not DOCTOR.search(v) and not HOME.search(v) and not re.search(r"https?:|www\.|@|\d{7,}", v) and rules.name_ok(v, k=k): p[key] = v
        if (en or te) and not (p.get("en") or p.get("te")) and k in ("mill", "warehouse", "factory"): return None    # a name that may not be shown: leave the whole thing out
    if k == "worship": p["f"] = FAITH.get(t.get("religion", "").split(";")[0], "") or FAITH_OF.get(t.get("building", ""), "")
    if k == "worship" and not p["f"]: del p["f"]
    if k in ("pitch", "track") and t.get("sport"): p["p"] = t["sport"].split(";")[0][:16]
    for key, tag, factor, top in (("l", "building:levels", 1, 60), ("h", "height", 10, 220)):
        if v := number(t.get(tag), factor, top): p[key] = v
    for key, tag in (("r", "roof:shape"), ("m", "roof:material")):
        if re.fullmatch(r"[a-z_\-]{3,14}", t.get(tag, "")): p[key] = t[tag]
    if "wikidata" in t or "wikipedia" in t: p["w"] = 1    # well known
    if k == "stop" and t.get("shelter") == "yes": p["f"] = "y"
    return p


def main(src: str, out: str) -> None:
    import osmium, osmium.geom, shapely
    from pipelines.common.no_label import NoLabel
    rules = NoLabel()
    INDIC = re.compile(r"[\u0c00-\u0c7f]")

    def names(tags: dict[str, str]) -> tuple[str, str]:
        name, te, en = tags.get("name", ""), tags.get("name:te", ""), tags.get("name:en", "")
        if not te and INDIC.search(name): te = name
        if not en and re.search(r"[A-Za-z]", name): en = name
        return re.sub(r"\s+", " ", en).strip()[:60], re.sub(r"\s+", " ", te).strip()[:60]

    count: collections.Counter[str] = collections.Counter()
    lines, make = Path(out).with_suffix(".ndjson"), osmium.geom.WKBFactory()
    lines.parent.mkdir(parents=True, exist_ok=True)
    keys = osmium.filter.KeyFilter("amenity", "railway", "highway", "footway", "barrier", "building", "shop", "healthcare", "leisure", "tourism", "historic", "office", "landuse", "man_made", "waterway", "roof:shape", "roof:material", "building:levels")
    with lines.open("w") as f:
        def put(p: dict, g) -> None:
            count[f"{p['k']}:{p['s']}"] += 1
            f.write(json.dumps({"type": "Feature", "properties": p, "geometry": shapely.geometry.mapping(g)}, ensure_ascii=False) + "\n")

        for o in osmium.FileProcessor(src).with_locations().with_areas().with_filter(keys):
            t = {x.k: x.v for x in o.tags}
            k = kind_of(t)
            if not k or forbidden(t): continue
            t = rules.clean(t)
            if t is None: continue
            p = props_of(t, k, rules, names)
            if p is None: continue
            if o.is_node():
                if k in ("wall", "fence", "house", "hut", "pond", "site"): continue
                put({**p, "s": "n"}, shapely.Point(round(o.lon, 6), round(o.lat, 6)))
            elif o.is_area():
                if o.from_way() and k in LINE and k not in ("platform", "track") and t.get("area") != "yes": continue      # a closed wall is a line
                try: g = shapely.from_wkb(make.create_multipolygon(o))
                except RuntimeError: continue
                building = "building" in t or k in ("roof", "hut", "house")
                put({**p, "s": "b" if building else "a"}, g)
            elif o.is_way() and k in LINE and (not o.is_closed() or k in ("wall", "rampart", "fence", "hedge", "divider")):
                pts = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
                if len(pts) > 1: put({**p, "s": "l"}, shapely.LineString(pts))
    print(dict(sorted(count.items())))
    subprocess.run(["tippecanoe", "-q", "-f", "-o", out, "-l", "c", "-Z14", "-z14", "-r1", "--no-feature-limit", "--no-tile-size-limit", "-b", "64", "--no-tiny-polygon-reduction", "--no-simplification-of-shared-nodes",
                    "-n", "Civic", "-A", "© OpenStreetMap contributors", str(lines)], check=True, timeout=900)
    print(Path(out).stat().st_size, "bytes")


if __name__ == "__main__":
    main(*sys.argv[1:3])
