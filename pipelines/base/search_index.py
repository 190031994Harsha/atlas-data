"""Search index in small files. python -m pipelines.base.search_index PLACES.ndjson[.gz]

out/search/top.json: states, districts, mandals, towns. out/search/<two letters of the sound key>.json: villages and places up to rank 6.
Row: [id, en, te, lon, lat, rank, parent, other names]. A ninth field 1: the place of this village is not known, the point is the middle of its mandal. Rank 0 = most important. The app folds names with the same rules (fold.ts).
"""
import gzip, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path
from pipelines.base.fold import fold
from pipelines.common.no_label import CONTACT, NoLabel

ROOT = Path(__file__).resolve().parents[2] / "out"
ALSO = {"Visakhapatnam": "Vizag|Waltair|Vizagapatam", "Vijayawada": "Bezawada|బెజవాడ", "Rajamahendravaram": "Rajahmundry|Rajamundry|రాజమండ్రి", "YSR Kadapa": "Kadapa|Cuddapah|వైయస్ఆర్ కడప|వైఎస్ఆర్ కడప", "Kadapa": "Cuddapah",
        "Machilipatnam": "Masulipatnam|Bandar|బందరు", "Kakinada": "Cocanada", "Eluru": "Ellore", "Srikakulam": "Chicacole", "Ananthapuramu": "Anantapur", "Bheemunipatnam": "Bhimili|Bimlipatam|భీమిలి",
        "Sri Potti Sriramulu Nellore": "Nellore|SPSR Nellore", "NTR": "NTR Vijayawada", "Dr. B.R. Ambedkar Konaseema": "Konaseema|కోనసీమ", "Alluri Sitharama Raju": "ASR|Alluri Sitarama Raju", "Guntur": "Guntoor"}
WEAK = {"of", "the", "and", "sri", "dr", "br", "st", "no", "in", "at", "near", "new", "old", "road"}
RANK_KEEP = 6
# words that stand in thousands of names: they open a file only as the first word
COMMON = {fold(w) for w in 'hospital hospitals hotel hotels school college temple church masjid mosque center centre medical medicals restaurant store stores station office high public junior degree government govt college university house guest lodge park bank clinic nursing home general supermarket petrol pump bunk fuel post police railway society limited ltd pvt private and andhra pradesh ap branch family model english medium lake tank cheruvu devasthanam swamy swami'.split()}
rows, top = [], []


def row(u, rank):
    en, te = u["name"].get("en", ""), u["name"].get("te", "")
    r = [u["id"], en, te, round(u["centre"][0], 4), round(u["centre"][1], 4), rank, u.get("parent") or "", ALSO.get(en, "")]
    if u.get("approximate"): r.append(1)
    while r[-1] == "": r.pop()
    return r


def units(name): return json.loads((ROOT / "units" / name).read_text(encoding="utf-8"))["units"]


top += [row(u, 1) for u in units("states.json")] + [row(u, 0) for u in units("districts.json")] + [row(u, 1) for u in units("towns.json")] + [row(u, 2) for u in units("mandals.json")]
for f in sorted((ROOT / "units/villages").glob("*.json")): rows += [row(u, 4) for u in json.loads(f.read_text(encoding="utf-8"))["units"]]
# The capital is not in the directory of municipal bodies. Name and point from OpenStreetMap (node n8434044218, place=city, capital=4), read on 2026-12-23.
capital = ["o:n8434044218", "Amaravati", "అమరావతి", 80.5154, 16.511, 0, "d:506", "Capital|రాజధాని"]
top.append(capital)
rules, p = NoLabel(), Path(sys.argv[1])
for line in (gzip.open(p, "rt", encoding="utf-8") if p.suffix == ".gz" else p.open(encoding="utf-8")):
    f = json.loads(line); a = f["properties"]
    if a["r"] > RANK_KEEP or a["k"] in ("bus", "bank", "fuel"): continue
    if CONTACT.search(a.get("en", "")) or CONTACT.search(a.get("te", "")): continue      # a telephone number in a name
    if not all(rules.name_ok(a.get(x), k=a["k"], railway="station" if a["k"] == "rail" else "") for x in ("en", "te")): continue
    rows.append(row({"id": a["id"], "name": a, "centre": f["geometry"]["coordinates"]}, min(9, a["r"] + 2)))
shards = defaultdict(list)
for r in rows:
    keys = set()
    for name in r[1:3]:
        words = fold(name).split()
        keys |= {w[:2] for i, w in enumerate(words[:4]) if len(w) >= 2 and (i == 0 or w not in COMMON) and (w not in WEAK or len(words) == 1)}
    for k in keys: shards[k].append(r)
out = ROOT / "search"; out.mkdir(exist_ok=True)
for old in out.glob("??.json"): old.unlink()
dump = lambda name, x: (out / name).write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
dump("top.json", {"rows": top})
# the same rows by the last two characters of the id: a link that names only a village or a place finds it
by_id = defaultdict(list)
for r in rows + [capital]: by_id[r[0][-2:]].append(r)
(out / "id").mkdir(exist_ok=True)
for k, r in by_id.items(): dump(f"id/{k}.json", {"rows": sorted(r)})
for k, r in shards.items(): dump(f"{k}.json", {"rows": sorted(r, key=lambda x: (x[5], x[1]))})
dump("fold_test.json", {"cases": [[r[i], fold(r[i])] for r in (top + rows)[::97] for i in (1, 2) if len(r) > i and r[i]]})
sizes = sorted(((out / f"{k}.json").stat().st_size, k) for k in shards)
print(len(top), "rows on top,", len(rows), "rows in", len(shards), "shards; largest", [(k, s // 1000) for s, k in sizes[-5:]], "KB; top", (out / "top.json").stat().st_size // 1000, "KB;", sum(s for s, _ in sizes) // 1000, "KB together")
