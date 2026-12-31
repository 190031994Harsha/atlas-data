"""Districts, mandals, villages and towns of Andhra Pradesh with their codes of the Local Government Directory (LGD).

    python -m pipelines.base.units WORK_FOLDER

Reads from WORK_FOLDER: ap.osm.pbf (cleaned), lgd/{districts,subdistricts,villages,urban_local_bodies,statewise_ulbs_coverage}*.csv,
LGD_Villages.parquet, SBM_ULBs.parquet. Writes out/units/*.json, districts.geojson, and WORK_FOLDER/units-<level>.ndjson for the tiles.

Districts and mandals come from OpenStreetMap relations that carry the LGD code (they fit into each other without gaps).
City mandals that were split after those outlines were drawn are cut with village outlines by today's village codes (SPLIT).
Where no village outline tells the line, the mandals share one outline and the file says so (SHARED). No line is guessed.
Villages without outline and settlement: positions.json, made by positions.py from sources that agree; it also lists outlines that sit on another place.
"""
from __future__ import annotations
import csv, glob, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path
import geopandas as gpd
import osmium, osmium.filter
import pandas as pd
import pyarrow.dataset as ds
import shapely
from shapely.geometry import mapping
from pipelines.base.fold import fold
from pipelines.common.no_label import NoLabel
from pipelines.base.telugu_names import names as more_telugu
from pipelines.names.apply import names as joined_telugu

W, OUT = Path(sys.argv[1]), Path(__file__).resolve().parents[2] / "out/units"
AS_OF = "2026-12-08"
# new mandal: (mandal whose drawn outline still holds it, names of drawn town outlines without a code of today that belong to it).
# The town belongs to the "Urban" mandal: the directory lists the town itself among the villages of that mandal.
SPLIT = {"7563": ("5271", []), "7426": ("5330", ["ANANTAPUR"]), "7427": ("5421", ["CHITTOOR"]), "7425": ("5284", ["NANDYAL"]), "7430": ("5139", ["ONGOLE"]),
         "7431": ("4836", ["VIZIANAGARAM"]), "7428": ("4966", ["ELURU"]), "7183": ("5259", ["KURNOOL", "JOHARAPURAM"]), "7182": ("5177", ["NELLORE"])}
SHARED = {"5010": ["6863", "6864", "6865"], "6836": ["6837", "6838", "6839"], "5074": ["6833"], "5034": ["7429"], "4886": ["7562"]}
SHARED_NAME = {"5010": ("Vijayawada city mandals", "విజయవాడ నగర మండలాలు"), "6836": ("Visakhapatnam city mandals", "విశాఖపట్నం నగర మండలాలు"), "5074": ("Guntur East and West", "గుంటూరు తూర్పు, పశ్చిమ"),
               "5034": ("Machilipatnam North and South", "మచిలీపట్నం ఉత్తర, దక్షిణ"), "4886": ("Y. Ramavaram and Gurthedu", None)}
PLACE = {"749": "NTR", "504": "YSR Kadapa"}      # spelling of capitals only
PLACE_TE = {"504": "వైఎస్సార్ కడప", "747": "డా. బి.ఆర్. అంబేద్కర్ కోనసీమ"}               # one spelling in the whole atlas; the open map writes వైయస్ఆర్


TOWN = {"Cuddapah": "Kadapa", "Rajahmundry": "Rajamahendravaram", "Palacole": "Palakollu", "Jaggiahpet": "Jaggayyapeta", "Ysr Tadigadapa": "YSR Tadigadapa", "Madanapalli": "Madanapalle"}   # today's spelling
TE = {"Kadapa": "కడప", "Rajamahendravaram": "రాజమహేంద్రవరం", "Palakollu": "పాలకొల్లు", "Jaggayyapeta": "జగ్గయ్యపేట", "YSR Tadigadapa": "వైఎస్సార్ తాడిగడప", "Madanapalle": "మదనపల్లె", "Visakhapatnam": "విశాఖపట్నం",
      "Alluru": "అల్లూరు", "Atmakur": "ఆత్మకూరు", "B Kothakota": "బి.కొత్తకోట", "Chilakaluripeta": "చిలకలూరిపేట", "Kalyandurg": "కళ్యాణదుర్గం", "Kovvur": "కొవ్వూరు", "Mangalagiri Tadepalli": "మంగళగిరి తాడేపల్లి",
      "Mydukur": "మైదుకూరు", "Naidupeta": "నాయుడుపేట", "Nidadavole": "నిడదవోలు", "Palamaner": "పలమనేరు", "Punganur": "పుంగనూరు", "Rajampet": "రాజంపేట", "Samalkot": "సామర్లకోట", "Sullurupeta": "సూళ్లూరుపేట",
      "Tadepalligudem": "తాడేపల్లిగూడెం", "Gudur": "గూడూరు", "Tadipatri": "తాడిపత్రి", "Y. Ramavaram": "వై. రామవరం", "Rudravaram": "రుద్రవరం", "Guntur East": "గుంటూరు తూర్పు", "Guntur West": "గుంటూరు పశ్చిమ",
      "Machilipatnam North": "మచిలీపట్నం ఉత్తర", "Machilipatnam South": "మచిలీపట్నం దక్షిణ", "Gopalapatnam": "గోపాలపట్నం", "Seethammadhara": "సీతమ్మధార", "Maharanipeta": "మహారాణిపేట", "Mulagada": "ములగాడ",
      "Vijayawada Central": "విజయవాడ సెంట్రల్", "Vijayawada East": "విజయవాడ తూర్పు", "Vijayawada North": "విజయవాడ ఉత్తర", "Vijayawada West": "విజయవాడ పశ్చిమ", "Nellore Urban": "నెల్లూరు అర్బన్", "Kurnool Urban": "కర్నూలు అర్బన్",
      "Nandyal Urban": "నంద్యాల అర్బన్", "Anantapur Urban": "అనంతపురం అర్బన్", "Chittoor Urban": "చిత్తూరు అర్బన్", "Eluru Urban": "ఏలూరు అర్బన్", "Ongole Urban": "ఒంగోలు అర్బన్", "Vizianagaram Urban": "విజయనగరం అర్బన్",
      "Adoni-2": "ఆదోని-2", "Gurthedu": "గుర్తేడు"}      # where OpenStreetMap has no Telugu name of the unit; common spellings


SEEK = {"B Kothakota": "Beerongi Kothakota", "Kalyandurg": "Kalyandurgam", "Naidupeta": "Nayudupeta", "Sullurupeta": "Sullurpeta"}      # spelling of the same town in OpenStreetMap, looked at one by one


def read(name: str) -> list[dict]:
    f = sorted(glob.glob(str(W / "lgd" / f"{name}.*csv")))[-1]
    with open(f, encoding="utf-8-sig", newline="") as h:
        return [r for r in csv.DictReader(h) if any("andhra pradesh" == str(v).strip().lower() for v in r.values())]


def tidy(name: str) -> str:
    n = re.sub(r"\((rural|urban)\)", r" \1", name.strip(), flags=re.I)       # "Vijayawada (Rural)" is another mandal than the city
    n = re.sub(r"\((ct|og|r|u|part|bit\.?\s?\d*|m|nm)\)", " ", n, flags=re.I)
    n = re.sub(r"\s*@\s*", " / ", re.sub(r"\s+", " ", n)).strip(" -,/")
    return n.title() if n.isupper() and len(n) > 4 else (n or name.strip())


def km2(gs) -> list[float]:
    return [round(a / 1e6, 2) for a in gpd.GeoSeries(list(gs), crs=4326).to_crs(6933).area]


def poly(g):
    parts = [p for p in shapely.get_parts(shapely.make_valid(g)) if p.geom_type in ("Polygon", "MultiPolygon")]
    return shapely.union_all(parts) if parts else shapely.Polygon()


def inner(g) -> list[float]:
    big = max(shapely.get_parts(g), key=lambda p: p.area)
    c = shapely.maximum_inscribed_circle(big, max(big.length / 400, 1e-4)).coords[0]
    return [round(c[0], 5), round(c[1], 5)]


def box(g) -> list[float]:
    return [round(x, 5) for x in g.bounds]


def text(en: str, te: str | None, own: bool = False) -> dict:
    te = re.split("[;,(]", te or "")[0].strip() or (TE.get(en) if own else None)
    if own and te and en.endswith(" Rural") and not re.search("గ్రామీణ|రూరల్", te): te += " రూరల్"      # not the city itself
    return {"en": en, **({"te": te} if te else {})}


# ---- OpenStreetMap: outlines and settlement names -------------------------------------------------------------------------------------
make = osmium.geom.WKBFactory()
def own_names(t: dict) -> dict:
    """Without the names that osm_telugu.py put together from these very lists."""
    return {k: v for k, v in t.items() if k != "name:te"} if t.get("name:te:by") == "rule" else t
osm_d, osm_m, places = {}, {}, []
# Relations without an LGD code, by their number: names change ("Eluru Mandal" became "Eluru" on 31 December 2026). Kurnool, Nellore, Eluru, Guntur, Machilipatnam, Visakhapatnam Urban, Vijayawada Urban
NO_CODE = {10179306: "5259", 10222914: "5177", 10143866: "4966", 10156634: "5074", 10154510: "5034", 10136099: "6836", 10154339: "5010"}
admin = osmium.filter.TagFilter(("boundary", "administrative"))
for a in osmium.FileProcessor(str(W / "ap.osm.pbf")).with_areas(admin).with_filter(admin):
    if not a.is_area(): continue
    t = own_names({x.k: x.v for x in a.tags})
    key, box_ = {"5": ("ref:LGD:district", osm_d), "6": ("ref:LGD:subdistrict", osm_m)}.get(t.get("admin_level"), (None, None))
    if key is None: continue
    ident = t.get(key) or (NO_CODE.get(a.orig_id()) if not a.from_way() else None)
    if ident: box_[ident] = (poly(shapely.from_wkb(make.create_multipolygon(a))), t.get("name:te"))
for n in osmium.FileProcessor(str(W / "ap.osm.pbf"), osmium.osm.NODE).with_filter(osmium.filter.KeyFilter("place")):
    t = own_names({x.k: x.v for x in n.tags})
    if t["place"] in ("city", "town", "village", "hamlet", "suburb", "neighbourhood", "locality", "quarter"):
        names = [t[k] for k in ("name", "name:en", "alt_name", "old_name") if k in t]
        te = t.get("name:te") or next((x for x in names if re.search(r"[\u0c00-\u0c7f]", x)), None)
        if names: places.append({"keys": {fold(x) for x in names} - {""}, "te": te, "place": t["place"], "at": shapely.Point(n.lon, n.lat)})
tree = shapely.STRtree([p["at"] for p in places])

# ---- LGD lists -------------------------------------------------------------------------------------------------------------------------
D = {r["District Code"]: r for r in read("districts")}
M = {r["Sub-district Code"]: r for r in read("subdistricts")}
V = {r["Village Code"]: r for r in read("villages")}
# The directory lists an entry that carries the name of a place no map may show. A settlement keeps its name where the rules say so (`ignore_when`), this one does not.
_rules = NoLabel(); _gone = [k for k, r in V.items() if _rules.verdict({"name": r["Village Name (In English)"], "place": "village"}).groups]
for k in _gone: del V[k]
print("left out by rules/no_label.yaml:", len(_gone))      # only the number; the log is public
print("LGD:", len(D), "districts,", len(M), "mandals,", len(V), "villages")
assert set(D) <= set(osm_d), "district without outline"

t = ds.dataset(W / "LGD_Villages.parquet").to_table(columns=["vil_lgd", "vilnam_soi", "subdt_lgd", "geometry"], filter=ds.field("state_lgd") == 28).to_pandas()
t["geometry"] = [poly(g) for g in shapely.from_wkb(t["geometry"])]
t["code"] = t.vil_lgd.fillna(0).astype(int).astype(str)
t["sub"] = t.subdt_lgd.fillna(0).astype(int).astype(str)

# ---- mandals ---------------------------------------------------------------------------------------------------------------------------
mandal = {k: v[0] for k, v in osm_m.items() if k in M}
spsr = poly(shapely.difference(osm_d["515"][0], shapely.union_all([g for k, g in mandal.items() if M[k]["District Code"] == "515"])))
if "5164" not in mandal:      # Atmakur (Nellore) carries no code in OpenStreetMap: it is the hole that its neighbours leave
    big = max(shapely.get_parts(spsr), key=lambda p: p.area)
    mandal["5164"] = big
how = {k: "osm" for k in mandal}
for new, (old, towns) in SPLIT.items():
    if new in mandal: continue
    whole = mandal[old]
    want = t[t.code.map(lambda c: V.get(c, {}).get("Sub-District Code")) == new].geometry.tolist()
    want += t[(t["sub"] == old) & t.vilnam_soi.str.strip().str.upper().isin(towns) & ~t.code.isin(V)].geometry.tolist()
    assert want, new
    piece = poly(shapely.intersection(shapely.union_all(want).buffer(0.0006).buffer(-0.0006), whole))
    rest = poly(shapely.difference(whole, piece))
    # crumbs along the outer line belong to the neighbour they touch
    crumbs = [p for p in shapely.get_parts(rest) if p.area < 2e-5]
    piece = shapely.union_all([piece, *crumbs]); rest = shapely.union_all([p for p in shapely.get_parts(rest) if p.area >= 2e-5])
    mandal[new], mandal[old] = piece, rest
    how[new] = how[old] = "cut"
group = {m: lead for lead, rest in SHARED.items() for m in rest}
for m in group: mandal.pop(m, None)
missing = [k for k in M if k not in mandal and k not in group]
print("mandals: with own outline", len(mandal) - len(SHARED), "| cut from village outlines", sum(v == "cut" for v in how.values()), "| sharing one of", len(SHARED), "outlines", len(SHARED) + len(group), "| none", missing)
assert not missing and len(mandal) + len(group) == 688

# shared borders stay shared: one simplification for all
keys = sorted(mandal, key=int)
fine = dict(zip(keys, shapely.coverage_simplify(shapely.set_precision([mandal[k] for k in keys], 1e-6), 0.00015)))
fine = {k: poly(g) for k, g in fine.items()}
district_of = {k: M[k]["District Code"] for k in M}
dist = {d: poly(shapely.union_all([g for k, g in fine.items() if district_of[k] == d]).buffer(0.0002).buffer(-0.0002)) for d in D}


def settlement(name: str, area, near=None, kinds=None) -> dict | None:
    """The settlement of that name in this area, from OpenStreetMap."""
    if area is None or shapely.is_empty(area): return None
    want = fold(tidy(name)); alt = {fold(x) for x in re.split(r"[/@]", tidy(name))} | {want}
    hits = [places[i] for i in tree.query(area, predicate="intersects") if places[i]["keys"] & alt and (not kinds or places[i]["place"] in kinds)]
    order = {"city": 0, "town": 1, "village": 2, "hamlet": 3}
    return min(hits, key=lambda p: (order.get(p["place"], 4), not p["te"])) if hits else None


HQ = json.loads((Path(__file__).parent / "headquarters.json").read_text(encoding="utf-8"))
area_d, area_m = dict(zip(dist, km2(dist.values()))), dict(zip(fine, km2(fine.values())))
per_d, per_v = Counter(district_of.values()), Counter(r["Sub-District Code"] for r in V.values())
note_shared = lambda n: {"en": f"The map shows one outline for {n} mandals; the line between them is not in any open source.", "te": f"పటంలో {n} మండలాలకు ఒకే సరిహద్దు చూపించాం."}
units_d, units_m, feats = [], [], defaultdict(list)
for d in sorted(D, key=int):
    name = text(PLACE.get(d) or tidy(D[d]["District Name(In English)"]), PLACE_TE.get(d) or osm_d[d][1])
    units_d.append({"id": f"d:{d}", "name": name, "parent": "s:28", "centre": inner(dist[d]), "bbox": box(dist[d]), "area_km2": area_d[d], "headquarters": HQ[d], "mandals": per_d[d],
                    "villages": sum(per_v[m] for m in M if district_of[m] == d)})
    feats["district"].append(({"id": f"d:{d}", **name, "p": "s:28", "a": area_d[d]}, dist[d]))
for m in sorted(M, key=int):
    lead = group.get(m, m); g = fine[lead]
    te = osm_m.get(m, (0, None))[1] if m not in group and m not in SHARED else None
    if m == "5304": te = "డి. హీరేహాళ్"          # the open map has only the first letter
    u = {"id": f"m:{m}", "name": text(tidy(M[m]["Sub-district Name"]), te, own=True), "parent": f"d:{district_of[m]}", "centre": inner(g), "bbox": box(g), "villages": per_v[m]}
    if lead in SHARED: u |= {"outline": f"m:{lead}", "note": note_shared(1 + len(SHARED[lead]))}
    else:
        u["area_km2"] = area_m[m]
        if how.get(m) == "cut": u["note"] = {"en": "Outline cut from village outlines; the older map shows the undivided mandal.", "te": "గ్రామాల సరిహద్దుల నుంచి గీసిన మండల సరిహద్దు; పాత మ్యాప్‌లో విడిపోకముందున్న మండలమే ఉంది."}
    units_m.append(u)
    if lead == m:
        both = {"with": ",".join(f"m:{x}" for x in SHARED[m])} if m in SHARED else {}
        nm = {k: v for k, v in zip(("en", "te"), SHARED_NAME[m]) if v} if m in SHARED else u["name"]
        feats["mandal"].append(({"id": f"m:{m}", **nm, "p": u["parent"], "a": area_m[m], **both}, g))

# ---- villages --------------------------------------------------------------------------------------------------------------------------
drawn = {c: shapely.union_all(list(g)) for c, g in t[t.code.isin(V)].groupby("code").geometry}
area_v = dict(zip(drawn, km2(drawn.values())))
# numbers, second names and the words for a bird sanctuary or a dig that stand in the name of the place on the map
NOT_THE_VILLAGE = re.compile(r"\s*(?:@.*|[-–]?\s*\d+|పక్షుల సంరక్షణ కేంద్రం|పురాతత్వ స్థలం)\s*$")
VOTED = json.loads((Path(__file__).parent / "positions.json").read_text(encoding="utf-8"))
read_names, wrong_names = joined_telugu()      # joined and read on 2026-12-31: they win
villages, stat, more = [], Counter(), more_telugu()      # more: names from Wikidata, only where the two sources here have none
for c, r in V.items():
    m = r["Sub-District Code"]; g = drawn.get(c); wide = fine[group.get(m, m)]
    # A few codes of the source sit on another village of the same name, or on half a mandal: then better no outline than a wrong one.
    if g is not None and (g.distance(wide) > 0.04 or g.area > wide.area): g = None; stat["outline of another place left out"] += 1
    s = settlement(r["Village Name (In English)"], g.buffer(0.004) if g is not None else wide)
    local = r["Village Name (In Local)"].strip()
    te = local if re.search(r"[\u0c00-\u0c7f]", local) else (s or {}).get("te")
    te = NOT_THE_VILLAGE.sub("", te or "").strip() or None
    name = text(tidy(r["Village Name (In English)"]), re.sub(r"\s+", " ", te) if te else None)
    if "te" not in name and f"v:{c}" in more: name["te"] = more[f"v:{c}"]; stat["of these from Wikidata"] += 1
    if f"v:{c}" in read_names: name["te"] = read_names[f"v:{c}"]; stat["of these from pipelines/names"] += 1
    elif f"v:{c}" in wrong_names: name.pop("te", None)
    u = {"id": f"v:{c}", "name": name, "parent": f"m:{m}"}
    if c in VOTED["wrong_outline"] and g is not None:      # the name stays as it was, the place is looked for again
        g, s = None, settlement(r["Village Name (In English)"], wide); stat["outline of another place left out"] += 1
    if g is None and c in VOTED["at"]:
        x, y, who = VOTED["at"][c]; u |= {"centre": [x, y], "centre_source": [VOTED["sources"][w] for w in who]}; stat["position by agreeing sources"] += 1
    elif s: u["centre"] = [round(s["at"].x, 5), round(s["at"].y, 5)]
    elif g is not None: u["centre"] = inner(g)
    else: u |= {"centre": inner(wide), "approximate": True}; stat["position not known: middle of the mandal"] += 1
    if g is not None:
        u["area_km2"] = area_v[c]; stat["with outline"] += 1
        feats["village"].append(({"id": u["id"], **name, "p": u["parent"], "a": area_v[c]}, g))
    if "te" in name: stat["with Telugu name"] += 1
    villages.append((district_of[m], u))
print("villages:", dict(stat))

# ---- towns -----------------------------------------------------------------------------------------------------------------------------
sbm = ds.dataset(W / "SBM_ULBs.parquet").to_table(columns=["ulbnm", "ulbcode", "geometry"], filter=ds.field("stcode") == "28").to_pandas()
sbm["geometry"] = [poly(g) for g in shapely.from_wkb(sbm.geometry)]
sbm["key"] = sbm.ulbnm.map(lambda n: fold(tidy(re.sub(r"\(.*?\)|municipal\w*|corporation|nagar panchayat|greater", " ", n, flags=re.I))))
cover = defaultdict(Counter)
for r in read("statewise_ulbs_coverage"): cover[r["Local Body Code"]][(r["District Code"], r["Subdistrict Code"])] += 1
KIND = {"4": {"en": "Municipal corporation", "te": "నగర పాలక సంస్థ"}, "5": {"en": "Municipality", "te": "పురపాలక సంఘం"}, "7": {"en": "Town council (Nagar panchayat)", "te": "నగర పంచాయతీ"}}
towns, tstat = [], Counter()
for r in read("urban_local_bodies"):
    c, en = r["Local Body Code"], tidy(re.sub(r"\b(greater|municipal corporation|municipality|nagar panchayat)\b", " ", re.sub(r"\((kurnool|nellore)\)", " ", r["Local Body Name (In English)"], flags=re.I), flags=re.I))
    where = cover[c].most_common(1)[0][0] if cover[c] else (None, None)
    d = where[0] if where[0] in dist else None
    zone = dist[d].buffer(0.02) if d else None
    seek = SEEK.get(en) or TOWN.get(en, en)
    s = settlement(seek, zone, kinds=("city", "town")) or settlement(en, zone, kinds=("city", "town")) or settlement(en, zone)
    census = r["Census 2011 Code"].strip()
    cand = [g for k, u, g in zip(sbm.key, sbm.ulbcode, sbm.geometry) if (census not in ("", "0") and str(u) == census) or (k == fold(en) and (zone is None or g.intersects(zone)))]
    if s: cand = [g for g in cand if g.distance(s["at"]) < 0.02]      # the source names a small area 27 km away "DHONE"
    src = "sbm"
    if not cand and census not in ("", "0"): cand, src = t[t.code == census].geometry.tolist(), "lgd"
    if not cand:
        near = t[(t.vilnam_soi.map(lambda n: fold(tidy(str(n)))) == fold(en)) & (t.code.astype(int) > 800000)]
        cand, src = [g for g in near.geometry if zone is None or g.intersects(zone)], "lgd"
    if s: cand = [g for g in cand if g.distance(s["at"]) < 0.02]
    g = shapely.union_all(cand) if cand else None
    u = {"id": f"t:{c}", "name": text(TOWN.get(en, en), TE.get(TOWN.get(en, en)) or (s or {}).get("te")), "type": KIND.get(r["Localbody Type Code"], KIND["5"])}
    # a city can reach into two districts: it belongs where its middle lies, or to the district of its own name
    spot = s["at"] if s else (shapely.Point(inner(g)) if g is not None else None)
    own = [x for x in cover[c] if x[0] in dist and fold(D[x[0]]["District Name(In English)"]) == fold(en)]
    lies = [x for x in cover[c] if spot is not None and x[0] in dist and dist[x[0]].contains(spot)]
    if own or lies: where = (own or lies)[0]; d = where[0]
    if d: u["parent"] = f"d:{d}"
    if where[1] in M: u["mandal"] = f"m:{where[1]}"
    if s: u["centre"] = [round(s["at"].x, 5), round(s["at"].y, 5)]
    elif g is not None: u["centre"] = inner(g)
    elif where[1] in M: u |= {"centre": inner(fine[group.get(where[1], where[1])]), "approximate": True}
    else: tstat["no position"] += 1; print("town without position:", en); continue
    if g is not None:
        u |= {"bbox": box(g), "area_km2": km2([g])[0]}; tstat[f"outline {src}"] += 1
        feats["town"].append(({"id": u["id"], **u["name"], "p": u.get("parent"), "a": u["area_km2"]}, g))
    else:
        x, y = u["centre"]; u["bbox"] = [round(x - .03, 5), round(y - .03, 5), round(x + .03, 5), round(y + .03, 5)]; tstat["no outline"] += 1; print("town without outline:", en)
    towns.append(u)
print("towns:", len(towns), dict(tstat), "Telugu", sum("te" in u["name"] for u in towns))

# ---- write -----------------------------------------------------------------------------------------------------------------------------
STATE_KM2 = next(u["area_km2"] for u in json.loads((OUT / "states.json").read_text(encoding="utf-8"))["units"] if u["id"] == "s:28")
METHOD = "Area measured from the outline in the map, equal-area projection; can differ from the official figure."
def dump(path: Path, x): path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
dump(OUT / "districts.json", {"as_of": AS_OF, "source": "src:lgd", "outline_source": "src:osm", "headquarters_source": "src:wikipedia-units", "method": METHOD, "units": units_d})
dump(OUT / "mandals.json", {"as_of": AS_OF, "source": "src:lgd", "outline_source": "src:osm", "method": METHOD, "units": units_m})
dump(OUT / "towns.json", {"as_of": AS_OF, "source": "src:lgd", "method": METHOD, "units": towns})
for d in D: dump(OUT / "villages" / f"{d}.json", {"as_of": AS_OF, "source": "src:lgd", "method": METHOD, "units": [u for x, u in villages if x == d]})
simple = shapely.coverage_simplify([dist[d] for d in dist], 0.0012)
dump(OUT / "districts.geojson", {"type": "FeatureCollection", "features": [
    {"type": "Feature", "properties": {"id": f"d:{d}", **next(u["name"] for u in units_d if u["id"] == f"d:{d}"), "source": "src:osm"}, "geometry": mapping(shapely.set_precision(poly(g), 1e-4))} for d, g in zip(dist, simple)]})
for level, minzoom in (("district", 4), ("mandal", 6), ("village", 10), ("town", 7)):
    with open(W / f"units-{level}.ndjson", "w", encoding="utf-8") as f:
        for props, g in feats[level]:
            f.write(json.dumps({"type": "Feature", "tippecanoe": {"layer": level, "minzoom": minzoom}, "properties": {k: v for k, v in props.items() if v is not None}, "geometry": mapping(shapely.set_precision(g, 1e-6))}, ensure_ascii=False) + "\n")
    print(level, len(feats[level]), "outlines")
total, state = sum(area_d.values()), STATE_KM2        # Survey of India / LGD outline of the state, measured the same way
print(f"districts together {total:.0f} km2, state outline {state:.0f} km2, difference {100 * (total / state - 1):.2f}%")
print("mandals together", round(sum(area_m.values())), "km2")
assert len(units_d) == 28 and len(units_m) == 688 and abs(total / state - 1) < 0.01
