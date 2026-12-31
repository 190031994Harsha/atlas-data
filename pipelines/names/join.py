"""Telugu names from sources, joined by code or by the exact name at the same place.

    python -m pipelines.names.join HAND        HAND = the files of branch try/telugu-names; writes names.json and prints what waits for a reader
    python -m pipelines.names.join HAND todo   prints the pairs that nobody has read yet

Ways of joining, best first (the last part of every row of names.json):
  villages (v:)  census        census code of 2011 or LGD code on Wikidata or in the article of Telugu Wikipedia, and the consonants agree
                 census read   the same code; the English spelling is loose, so the pair was read and accepted (read.txt)
                 mandal        the same English name in the same mandal, once on each side
                 list          the list of villages of the mandal in Telugu Wikipedia: the one name between the same two neighbours
  places (o:)    tag           the wikidata tag of the feature leads to the item, and the names agree (or the pair was read)
                 station       the station code is the same
                 name          exactly the same English name, the same kind, the only one within 2 km
                 twin          the map has the same feature twice (point and outline), one of them with name:te
                 village       a place on the map that bears exactly the name of the one village or town whose middle is within 2.5 km
                 place         a station that bears exactly the name of the place it stands in (within 3 km)
Two villages of one name in a mandal are left out wherever the name joins. Nothing is transliterated.
"""
from __future__ import annotations
import csv, difflib, gzip, json, math, re, sys
from collections import Counter, defaultdict
from pathlib import Path
from pipelines.base.fold import fold
from pipelines.base.telugu_names import bones, load, plain, sounds_like, tidy_te
from pipelines.common.no_label import CONTACT, NoLabel

HERE = Path(__file__).parent
DATA, ROOT = HERE / "names.json", HERE.parents[1]
RULES = NoLabel()
TELUGU = re.compile(r"[\u0c05-\u0c39]")


def rows(hand: Path, name: str) -> list[dict]:
    if not (hand / f"{name}.tsv.gz").exists(): print("no", name, file=sys.stderr); return []
    with gzip.open(hand / f"{name}.tsv.gz", "rt", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE, escapechar="\\"))


def reading() -> tuple[set[str], set[str], set[str]]:
    """Codes that were read: plain, with the number taken off, with the number kept."""
    parts = (HERE / "read.txt").read_text(encoding="utf-8").split("\n# ")
    codes = [set(re.findall(r"^\d{6}\b.*", p, re.M)) for p in parts]
    got = [set(" ".join(c).split()) for c in codes if c]
    assert len(got) == 3
    return tuple(got)


def titles() -> dict[str, list[str]]:
    lines = (HERE / "read_titles.tsv").read_text(encoding="utf-8").splitlines()
    return {"v:" + x[0]: x[1:] for x in (y.split("\t") for y in lines if y and y[0] != "#")}


def clean(te: str) -> str | None:
    """A label as it can stand on a map; None if it is not plain Telugu. Figures are allowed."""
    te = re.sub(r"\s+", " ", re.sub(r"\s*\([^)]*\)", "", te).replace("\u200d", "")).strip(" -,/")
    if not TELUGU.search(te) or re.search(r"[A-Za-z]", te) or CONTACT.search(te) or len(te) > 80: return None
    return None if re.search(r"(?:^|[ ./\-])[\u0c00-\u0c04\u0c3e-\u0c56]|[\u0c3e-\u0c4c]{2}", te) else te


def metres(a, b) -> float: return math.hypot((a[0] - b[0]) * 111320 * math.cos(math.radians(16)), (a[1] - b[1]) * 110600)


def numbered(en: str, te: str) -> str:
    """Bits and parts: the Telugu words of the label with the number written as in the English name."""
    te = re.split(r"\s*@", te)[0]
    word = re.sub(r"\s*(?:బిట్|BIT)?\s*[-–]?\s*(?:[IVXivx]+|\d+)\s*$", "", te).strip()
    n = re.search(r"[-– ]\s*([IVX]+)\b", en, re.I)
    return f"{word} బిట్ - {n[1].upper()}" if re.search(r"\bbit\b", en, re.I) else f"{word} - {n[1].upper()}" if n else te


# ---- villages -------------------------------------------------------------------------------------------------------------------------------
def villages(hand: Path) -> tuple[dict, list]:
    L, (accepted, off, keep) = {i: u for i, (_, u) in load().items()}, reading()
    old = json.loads(DATA.read_text(encoding="utf-8"))["names"] if DATA.exists() else {}
    te_now = {i: None if i in old else u["name"].get("te") for i, u in L.items()}
    mandal = {m["id"]: m["name"] for m in json.loads((ROOT / "out/units/mandals.json").read_text(encoding="utf-8"))["units"]}
    same = Counter((u["parent"], plain(u["name"]["en"])) for u in L.values())
    got, todo = {}, []

    def give(i, te, source, way, checked=False):
        en = L[i]["name"]["en"]
        if i in got or not te or not RULES.name_ok(te, place="village") or not RULES.name_ok(en, place="village"): return
        if not checked and (tidy_te(te) != te or sounds_like(en, te) < 1): todo.append([i, en, te, source, way]); return
        got[i] = [te, source, way]
    codes = defaultdict(dict)
    for prop, c, item, te, en, m in json.loads((hand / "wikidata.json").read_text(encoding="utf-8")): codes[c].setdefault(item, [te, prop])
    for r in rows(hand, "wd_codes_more"): codes[r["code"]].setdefault(r["item"] + " " + r["way"], [r["te"], r["prop"]])
    pages = [p for p in rows(hand, "te_pages") if not p["item"].startswith("->")]
    by_page = defaultdict(list)
    for p in pages:
        if len(p["codes"].split("|")) == 1 and p["codes"]: by_page[p["codes"]].append(p["title"])
    for i in te_now:
        c = i[2:]
        if te_now[i] and i not in FIX: continue
        labels = [(te, f"wikidata:{k.split()[0]} {p}") for k, (te, p) in codes.get(c, {}).items() if " " not in k]
        if len(labels) == 1:
            te, src = labels[0]
            if c in accepted: give(i, re.sub(r"\s*@\s*", " / ", re.sub(r"\s*\([^)]*\)", "", te)).strip(), src, "census read", True)
            if c in off: give(i, re.sub(r"\s*(?:-?\s*\d+|,.*)$", "", te).strip(), src, "census read", True)
            if c in keep: give(i, numbered(L[i]["name"]["en"], te), src, "census read", True)
        more = [(te, s) for te, s in labels] + [(te, f"wikidata:{k.split()[0]} {p}") for k, (te, p) in codes.get(c, {}).items() if k.endswith("alias")]
        more += [(t, f"tewiki:{t.replace(' ', '_')}") for t in by_page.get(c, []) if len(by_page[c]) == 1]
        fits = {x: s for te, s in reversed(more) if (x := tidy_te(te)) and sounds_like(L[i]["name"]["en"], x) >= 1}
        if len(fits) == 1 or (fits and len({bones(x) for x in fits}) == 1): give(i, *list(fits.items())[-1], "census")
        elif i not in got:
            for te, s in more[-1:]: todo.append([i, L[i]["name"]["en"], te, s, "census"])
    for i, x in titles().items():
        if not te_now.get(i): give(i, x[0], "tewiki:" + x[-1].replace(" ", "_"), "census read", True)
    # the same name in the same mandal
    pool = defaultdict(dict)
    for r in rows(hand, "wd_mandals") + rows(hand, "wd_box"):
        if r["en"] and r["mandal"]: pool[plain(re.sub(r"\s*mandal$", "", r["mandal"], flags=re.I)), plain(r["en"].split(",")[0])][r["item"]] = r["te"]
    names_of = Counter(plain(m["en"]) for m in mandal.values())
    for i, u in L.items():
        m, en = plain(mandal[u["parent"]]["en"]), plain(u["name"]["en"])
        if te_now.get(i) or i in got or same[u["parent"], en] > 1 or names_of[m] > 1: continue
        found = pool.get((m, en), {})
        if len(found) == 1:
            (item, te), = found.items()
            if tidy_te(te): give(i, tidy_te(te), f"wikidata:{item}", "mandal")
    said = defaultdict(set)
    for p in pages:
        for m in {re.sub(r"[\s.]", "", x) for x in p["mandal"].split("|")[:1]}:
            for en in {plain(x) for x in p["latin"].split("|")[:1]} - {""}: said[m, en].add((p["title"], p["codes"]))
    for i, u in L.items():
        m, en = re.sub(r"[\s.]", "", mandal[u["parent"]].get("te", "")), plain(u["name"]["en"])
        if te_now.get(i) or i in got or same[u["parent"], en] > 1: continue
        found = said.get((m, en), set())
        if len(found) == 1:
            (title, code), = found
            if tidy_te(title) and (not code or i[2:] in code): give(i, tidy_te(title), "tewiki:" + title.replace(" ", "_"), "mandal")
    # the list of the mandal: neighbours by code on our side, by order on theirs
    lists = defaultdict(list)
    for r in rows(hand, "te_lists"):
        if "నిర్జన" in r["section"]: continue
        m = re.search(r"\[[^\]|]*\|([^\]]*)\]", r["text"])
        te = tidy_te(m[1] if m else re.sub(r"^[#*\s]+", "", r["text"]))
        if te: lists[re.sub(r"\s*\(.*\)", "", r["title"])].append(te)
    key = lambda s: re.sub(r"[\s\u200c.]", "", s)
    by_m = defaultdict(list)
    for i, u in L.items(): by_m[u["parent"]].append(i)
    for m, ids in by_m.items():
        their = lists.get(f"{mandal[m].get('te', '')} మండలం")
        if not their: continue
        where = defaultdict(list)
        for n, t in enumerate(their): where[key(t)].append(n)
        ids.sort(key=lambda i: i[2:])
        taken = {key(te_now.get(i) or got.get(i, [""])[0]) for i in ids}
        for a, i, b in zip(ids, ids[1:], ids[2:]):
            if te_now.get(i) or i in got or same[m, plain(L[i]["name"]["en"])] > 1: continue
            x, y = (where.get(key(te_now.get(j) or got.get(j, [""])[0]), []) for j in (a, b))
            if len(x) == len(y) == 1 and y[0] - x[0] == 2:
                te = their[x[0] + 1]
                if key(te) not in taken: give(i, te, f"tewiki:{mandal[m]['te'].replace(' ', '_')}_మండలం", "list")
    # two different villages of a mandal with one Telugu name: the new one goes
    here = defaultdict(set)
    for i, u in L.items(): here[u["parent"], key(got[i][0] if i in got else te_now.get(i) or i)].add(plain(u["name"]["en"]))
    for i in [i for i in got if len(here[L[i]["parent"], key(got[i][0])]) > 1]: todo.append([i, L[i]["name"]["en"], *got.pop(i)[:2], "same as a neighbour"])
    return got, todo


# Names that stand in the list of villages today and are another place or broken. "" = no name until a source has one, else the census code leads to the right one.
FIX = {f"v:{c}": None for c in "582553 579968 583600 587330 587771 583582 595992 583641 584879 592609 583468 586661 587395 581254 583210 585305 586536 586631 586671".split()}
DROP = {"v:596252": "another village", "v:595909": "another village", "v:592574": "number of the other part", "v:929887": "broken letters", "v:929902": "number that the village does not have", "o:n1068785214": "Telugu name of another hill", "o:w116300109": "Telugu name of another structure"}
SET = {"v:592145": ["కోడూరు - II", "wikidata P5578", "census read"], "v:930555": ["కల్లూరు", "src:osm, full stop taken off", "census read"]}


# ---- everything else on the map --------------------------------------------------------------------------------------------------------------
def kind(t: dict) -> str:
    """Rough kind of a feature: only like joins like."""
    if t.get("railway") in ("station", "halt") or t.get("station"): return "station"
    if t.get("place") == "island" or t.get("place") == "islet": return "island"
    if "place" in t or t.get("boundary") == "administrative": return "place"
    if t.get("natural") in ("water", "spring", "bay", "strait") or "waterway" in t or t.get("landuse") in ("reservoir", "basin"): return "water"
    if t.get("natural") in ("peak", "hill", "ridge", "mountain_range", "cave_entrance"): return "hill"
    if t.get("boundary") in ("protected_area", "national_park") or t.get("leisure") == "nature_reserve" or t.get("natural") == "wood" or t.get("landuse") == "forest": return "forest"
    if t.get("amenity") in ("university", "college", "school"): return "learning"
    if t.get("amenity") == "place_of_worship": return "worship"
    if t.get("amenity") in ("hospital", "clinic"): return "health"
    if t.get("aeroway") == "aerodrome": return "airport"
    return next((f"{k}={t[k]}" for k in ("amenity", "tourism", "historic", "leisure", "natural", "man_made", "power", "office", "industrial", "landuse", "aeroway") if k in t), "")


WIKI_KIND = {"Q55488": "station", "Q532": "place", "Q56436498": "place", "Q3957": "place", "Q515": "place", "Q4022": "water", "Q131681": "water", "Q23397": "water", "Q12323": "water", "Q8502": "hill", "Q54050": "hill",
             "Q23442": "island", "Q3918": "learning", "Q189004": "learning", "Q44539": "worship", "Q842402": "worship", "Q16917": "health", "Q1248784": "airport", "Q46169": "forest", "Q179049": "forest", "Q8514": "", "Q1549591": "place", "Q2154459": "place"}
SUFFIX = re.compile(r"\b(?:railway station|station|junction|jn|temple|river|lake|reservoir|dam|island|hills?|district|mandal|city|town|halt|andhra pradesh|india)\b", re.I)


def agree(en: str, r: dict) -> bool:
    """The name on the map and a name of the item are the same words."""
    core = lambda s: plain(SUFFIX.sub(" ", re.sub(r"\(.*?\)|,.*", " ", s))) or plain(s)
    return any(core(en) == core(x) or fold(core(en)) == fold(core(x)) for x in [r["en"], *r["en_alias"].split("|"), r["enwiki"]] if x)


def places(hand: Path, vill: dict) -> tuple[dict, list]:
    O = rows(hand, "osm")
    for o in O:
        o["t"], o["o"] = json.loads(o["tags"]), json.loads(o["other"])
        o["at"], o["kind"] = (float(o["lon"]), float(o["lat"])), kind(o["t"])
        o["te"] = o["te"] or (o["name"] if TELUGU.search(o["name"]) else "")
        o["en"] = o["en"] or (o["name"] if re.search(r"[A-Za-z]", o["name"]) else "")
    items, pages = {r["item"]: r for r in rows(hand, "wd_tagged")}, {p["item"]: p["title"] for p in rows(hand, "te_pages") if p["item"].startswith("Q")}
    yes, no = tag_reading()
    old = json.loads(DATA.read_text(encoding="utf-8"))["names"] if DATA.exists() else {}
    got, todo, count = {}, [], Counter(q for o in O for q in [o["t"].get("wikidata", "")] if q)
    grid = defaultdict(list)
    for o in O: grid[int(o["at"][0] * 20), int(o["at"][1] * 20)].append(o)
    around = lambda at: (x for i in (-1, 0, 1) for j in (-1, 0, 1) for x in grid[int(at[0] * 20) + i, int(at[1] * 20) + j])

    def give(o, te, source, way) -> bool:
        te = clean(te or "")
        if te and way in ("name", "twin", "place", "village") and o["kind"] in ("place", "station") and not close(o["en"], te, 0.95 if way == "twin" else 0.8): todo.append([o["id"], way, o["en"], te]); return False
        if te and o["kind"] == "station" and not re.search(r"station", o["en"], re.I): te = short_station(te)      # "Nandalur" on the map, not "Nandalur railway station"
        if not te or not RULES.name_ok(te, **{k: v for k, v in o["t"].items() if k in ("place", "railway", "amenity", "landuse", "office", "highway")}): return False
        got["o:" + o["id"]] = [te, source, way]; return True
    stations = defaultdict(set)
    for r in rows(hand, "wd_stations"):
        if "రైల్వే" in r["te"]: stations[r["code"].upper()].add((r["te"], "wikidata:" + r["item"] + " P296"))
    for p in rows(hand, "te_pages"):
        for c in p["station"].split("|"):
            if c and c not in stations and "రైల్వే" in p["title"]: stations[c].add((p["title"], "tewiki:" + p["title"].replace(" ", "_")))
    box = defaultdict(list)
    for r in rows(hand, "wd_box"):
        at = re.search(r"Point\(([\d.]+) ([\d.]+)\)", r["at"])
        k = {WIKI_KIND[x] for x in r["kind"].split("|") if x in WIKI_KIND}
        if r["en"] and at: box[plain(r["en"].split(",")[0])].append((r, (float(at[1]), float(at[2])), k))
    for o in O:
        if o["te"] or not o["en"]: continue
        q = o["t"].get("wikidata", "")
        r = items.get(q)
        if r:
            te, src = (r["te"], "wikidata:" + q) if r["te"] else (r["tewiki"] or pages.get(q, ""), "tewiki:" + (r["tewiki"] or pages.get(q, "")).replace(" ", "_"))
            if te and clean(te):
                if (agree(o["en"], r) or (o["id"], q) in yes) and (o["id"], q) not in no:
                    if give(o, te, src, "tag"): continue
                elif (o["id"], q) not in no: todo.append([o["id"], q, o["kind"], o["en"], r["en"], clean(te), count[q]])
        if o["kind"] == "station":
            s = {x for c in re.split(r"[;,]", (o["t"].get("ref", "") + ";" + o["t"].get("railway:ref", "")).upper()) for x in stations.get(c.strip(), ())}
            if s:
                te, src = sorted(s, key=lambda x: "tewiki" in x[1])[0]
                if sounds_like(SUFFIX.sub(" ", o["en"]).strip(), short_station(te)) >= 0.8 and give(o, te, src, "station"): continue
                todo.append([o["id"], "station", o["en"], te])
        near = [r for r, at, k in box.get(plain(o["en"]), []) if o["kind"] in k and metres(o["at"], at) < (6000 if o["kind"] == "water" else 2000)]
        if len(near) == 1 and give(o, near[0]["te"], "wikidata:" + near[0]["item"], "name"): continue
        twins = {x["te"]: x for x in around(o["at"]) if x["te"] and x["kind"] == o["kind"] and o["kind"] and plain(x["en"]) == plain(o["en"]) and metres(o["at"], x["at"]) < 1000}
        if len(twins) == 1 and len(plain(o["en"])) > 3 and not GENERIC.search(o["en"]):
            (te, x), = twins.items()
            if give(o, te, "osm:" + x["id"], "twin"): continue
        if o["t"].get("place") in ("village", "hamlet", "town", "isolated_dwelling"):
            here = {te: i for te, i, at in vill.get(plain(o["en"]), []) if metres(o["at"], at) < 2500}
            if len(here) == 1 and give(o, *list(here.items())[0], "village"): continue
        if o["kind"] == "station":
            core = plain(re.sub(r"\b(?:railway station|station|halt)\b", " ", o["en"], flags=re.I))
            here = {x["te"]: "osm:" + x["id"] for x in around(o["at"]) if x["te"] and x["t"].get("place") in ("city", "town", "village", "suburb", "hamlet") and plain(x["en"]) == core and metres(o["at"], x["at"]) < 3000}
            here |= {te: i for te, i, at in vill.get(core, []) if metres(o["at"], at) < 3000} if not here else {}
            if len(here) == 1:
                (te, src), = here.items()
                give(o, te, src, "place")
    # cities and towns of the journey planner: ids of our own, the same point as on the map
    for lon, lat, en, te, rank, i in json.loads((ROOT / "out/travel/places.json").read_text(encoding="utf-8"))["items"]:
        if te and i not in old: continue
        same = [x for x in around((lon, lat)) if x["t"].get("place") in ("city", "town") and metres((lon, lat), x["at"]) < 300]
        for x in same:
            if "o:" + x["id"] in got: got[i] = [*got["o:" + x["id"]]]
            elif x["te"] and clean(x["te"]): got[i] = [clean(x["te"]), "osm:" + x["id"], "twin"]
        if i in got: continue
        r = [r for r, at, k in box.get(plain(en), []) if "place" in k and metres((lon, lat), at) < 4000 and close(en, r["te"])]
        if len({x["te"] for x in r}) == 1 and clean(r[0]["te"]) and RULES.name_ok(r[0]["te"], place="town"): got[i] = [clean(r[0]["te"]), "wikidata:" + r[0]["item"], "name"]
        here = {te: k for te, k, at in vill.get(plain(en), []) if metres((lon, lat), at) < 3500}
        if i not in got and len(here) == 1: got[i] = [*list(here.items())[0], "village"]
    return got, todo


# Letters that a program put for others in many titles of the hill villages: "putthu" for puttu, "gudha" for guda, "geddha" for gedda.
MISPRINT = re.compile(r"(?:పుత్తు|పట్టు|గుద|గెద్ద|గడ్ద|కొటూరూ?|కోటూరు)$")


def close(en: str, te: str, limit: float = 0.8) -> bool:
    """A guard against a wrong name in the source (Edugunta, ఏపిగుంట), not a way of joining."""
    a, b = bones(re.sub(r"\b(?:railway station|station|junction|halt)\b|\(.*?\)", " ", en, flags=re.I)), bones(short_station(te))
    return not MISPRINT.search(te) and difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() >= limit


GENERIC = re.compile(r"^(?:government|govt|municipal|post|police|railway|public|primary|high|zilla|z\.?p|m\.?p)\b", re.I)


def short_station(te: str) -> str: return re.sub(r"\s*(?:రైల్వే)?\s*(?:స్టేషన్|స్టేషను|జంక్షన్|హాల్ట్|కూడలి)", "", re.sub(r"\(.*\)", "", te)).strip()


def tag_reading() -> tuple[set, set]:
    """read_tags.tsv: feature, item, yes or no, why. Pairs whose names differ in their words, read one by one."""
    f = HERE / "read_tags.tsv"
    r = [x.split("\t") for x in f.read_text(encoding="utf-8").splitlines() if x and x[0] != "#"] if f.exists() else []
    return {(x[0], x[1]) for x in r if x[2] == "yes"}, {(x[0], x[1]) for x in r if x[2] == "no"}


def main(hand: Path, todo_only: bool) -> None:
    v, vt = villages(hand)
    L = {i: u for i, (_, u) in load().items()}
    where = defaultdict(list)
    for i, u in L.items():
        te = v[i][0] if i in v else u["name"].get("te")
        if te and not u.get("approximate") and i not in DROP: where[plain(u["name"]["en"])].append((te, i, u["centre"]))
    for u in json.loads((ROOT / "out/units/towns.json").read_text(encoding="utf-8"))["units"]:
        if "te" in u["name"] and not u.get("approximate"):
            k = plain(u["name"]["en"])
            if not any(te == u["name"]["te"] for te, _, _ in where[k]): where[k].append((u["name"]["te"], u["id"], u["centre"]))
    p, pt = places(hand, where)
    if todo_only:
        for x in vt + pt: print(*x, sep=" | ")
        return
    for i, x in SET.items(): v[i] = x
    v, p = ({i: x for i, x in q.items() if i not in DROP} for q in (v, p))
    head = {"about": "Telugu names: id -> [name, source, way of joining]. Ways: see join.py. A row of this file wins over an older name; an id in 'drop' loses its name.",
            "licence": "Wikidata: CC0. OpenStreetMap: ODbL 1.0. tewiki = Telugu Wikipedia, names taken as facts from titles and lists, CC BY-SA 4.0, contributors named by the article.", "retrieved": "2026-12-31", "drop": DROP}
    lines = ",\n".join(f"{json.dumps(k)}: {json.dumps(x, ensure_ascii=False)}" for k, x in sorted({**v, **p}.items()))
    DATA.write_text(json.dumps(head, ensure_ascii=False)[:-1] + ', "names": {\n' + lines + "\n}}\n", encoding="utf-8")
    print(len(v), "villages", Counter((x[2], x[1].split(":")[0]) for x in v.values())); print(len(p), "places", Counter((x[2], x[1].split(":")[0]) for x in p.values()))
    print("waiting for a reader", len(vt), len(pt))


if __name__ == "__main__": main(Path(sys.argv[1]), len(sys.argv) > 2)
