"""out/travel/sights.json and trips.json.   PYTHONPATH=. python pipelines/travel/sights.py work/sights/sights-raw.json work/osm/places.osm.pbf out/travel

Texts are our own (sights.psv: Wikidata id | kind | English name | Telugu name | English | Telugu), written from Wikidata, the article in Wikipedia
and OpenStreetMap. Position: OpenStreetMap where the object was found (by its Wikidata tag, or picked by hand below), else Wikidata."""
import json, re, sys
from pathlib import Path
import osmium
from pipelines.common.no_label import NoLabel
HERE = Path(__file__).parent
# objects picked by hand, because they carry no Wikidata tag or the coordinates of Wikidata are rough or wrong
PICK = {"Q6360375": "w1413444562", "Q3766931": "w170707989", "Q17277243": "w959013780", "Q24283708": "n9903926837", "Q5403702": "n1170786460", "Q17351083": "w782449328", "Q17986872": "w742784121",
        "Q6366634": "n3641813110", "Q24946142": "w562030077", "Q12995435": "n12597533842", "Q22330090": "n6859344130", "Q48728537": "n13088088272", "Q28154517": "w1058239064", "Q17278426": "w884010057",
        "Q17280929": "w1175876975", "Q6980431": "n405392634", "Q28180050": "n3986411584", "Q16339060": "w395842217", "Q17280932": "n12483070267", "Q17284848": "r11337533", "Q17351034": "n4523313979",
        "Q25568667": "w497204232", "Q97016557": "w1247336003", "Q24705966": "w1265495108", "Q17284847": "w1293631954", "Q24908589": "n243711619", "Q24945876": "w178113824", "Q108443364": "w1090436375",
        "Q96983245": "r5781107", "Q18171028": "n11306451097", "Q7289110": "w1243726369", "Q114680313": "w1486450180", "Q7876452": "n370284781", "Q18128360": "n13204709673", "Q18395927": "w1528782011",
        "Q7647409": "n12078199201", "Q6347887": "n11704152394", "Q4946548": "n11392493324", "Q7796914": "w1088318134", "Q6440783": "n6779951402", "Q3429329": "w158320187", "Q13004961": "n11993388859"}
AT = {"Q33267511": [82.99815, 17.60085], "Q130260013": [79.11823, 14.26792], "Q7559215": [81.53509, 16.54127]}      # article or second Wikidata entry
PHONE = re.compile(r"(?<!\d)[6-9]\d{9}(?!\d)")      # ten-digit node numbers look like mobile numbers to tools/validate.py: such a sight keeps its Wikidata id
NO_PICTURE = {"Q7383787", "Q18128360", "Q24947672"}      # looked at the descriptions: a school instead of the temple; people as the subject
FREE = ("CC BY", "CC0", "Public domain", "PD", "GFDL", "FAL")

raw = {i["id"]: i for i in json.loads(Path(sys.argv[1]).read_text("utf-8"))}
rows = [l.split("|") for l in (HERE / "sights.psv").read_text("utf-8").splitlines() if l]
want = {q for q, *_ in rows}; back = {v: k for k, v in PICK.items()}; osm = {}
for o in osmium.FileProcessor(sys.argv[2]).with_locations().with_areas():
    s = o.type_str()
    if s == "r" or not len(o.tags): continue
    if s == "n": key, at = f"n{o.id}", (o.location.lon, o.location.lat)
    elif s == "a":
        p = [(n.lon, n.lat) for r in o.outer_rings() for n in r if n.location.valid()]
        if not p: continue
        key, at = ("w" if o.from_way() else "r") + str(o.orig_id()), ((min(x for x, _ in p) + max(x for x, _ in p)) / 2, (min(y for _, y in p) + max(y for _, y in p)) / 2)
    else:
        p = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
        if not p: continue
        key, at = f"w{o.id}", p[len(p) // 2]
    q = back.get(key) or (o.tags.get("wikidata") if o.tags.get("wikidata") in want and o.tags.get("wikidata") not in PICK else None)
    if q and (q not in osm or s == "a"): osm[q] = (key, at, o.tags.get("opening_hours"))
rules, items, used = NoLabel(), [], set()
for q, kind, en, te, ten, tte in rows:
    i = raw[q]; assert rules.name_ok(en) and rules.name_ok(te) and rules.name_ok(ten), f"rule hits {q}"
    o = osm.get(q); at = AT.get(q) or (o and o[1]) or i["at"]
    s = {"id": f"o:{o[0]}" if o and not PHONE.search(o[0]) else f"wd:{q}", "name": {"en": en, "te": te}, "at": [round(at[0], 5), round(at[1], 5)], "kind": kind, "text": {"en": ten, "te": tte}, "links": {"wikidata": q}}
    if i.get("enwiki"): s["links"]["wikipedia"] = "https://en.wikipedia.org/wiki/" + i["enwiki"].replace(" ", "_")
    if o and o[2]: s["hours"] = {"text": o[2], "source": "src:osm"}
    p = i.get("picture")
    if p and q not in NO_PICTURE and not PHONE.search(i["image"]) and i["image"] not in used and p["mime"].startswith("image/") and (p.get("licence") or "").startswith(FREE) and (p["author"] or p["licence"].startswith(("Public", "PD", "CC0"))):
        used.add(i["image"])
        s["picture"] = {"file": i["image"], "author": p["author"] or "unknown", "licence": p["licence"], "licence_url": (p.get("licence_url") or "").replace("http:", "https:") or None}
    s["sources"] = ["src:wikidata"] + (["src:wikipedia"] if "wikipedia" in s["links"] else []) + (["src:osm"] if o else []) + (["src:commons"] if "picture" in s else [])
    items.append(s)
ids = [s["id"] for s in items]; assert len(ids) == len(set(ids)), [x for x in ids if ids.count(x) > 1]
out = Path(sys.argv[3]); W = lambda n, d: (out / n).write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), "utf-8")
W("sights.json", {"as_of": "2026-12-23", "items": items})
print(len(items), "sights,", sum("picture" in s for s in items), "with a picture,", len(osm), "placed by OpenStreetMap,", sum("hours" in s for s in items), "with opening times")
print("no picture:", [s["name"]["en"] for s in items if "picture" not in s]); print("not found:", [k for k in PICK if k not in osm])
by = {s["links"]["wikidata"]: s for s in items}; P = json.loads((out / "places.json").read_text("utf-8"))["items"]
def town(n):
    r = next(r for r in P if r[2] == n and r[4] < 3); return {"name": {"en": r[2], "te": r[3]} if r[3] else {"en": r[2]}, "at": r[:2]}
trips = []
for t in json.loads((HERE / "trips.json").read_text("utf-8")):
    t["stops"] = [town(x) if not x.startswith("Q") else {"name": by[x]["name"], "at": by[x]["at"], "sight": by[x]["id"]} for x in t["stops"]]; trips.append(t)
W("trips.json", {"items": trips}); print(len(trips), "trips")
