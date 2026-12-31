"""Raw rows for Telugu names, on a GitHub machine (workflow spare-1.yml).

    python -m pipelines.names.fetch osm AP.osm.pbf HAND          features of the cleaned extract that carry a name: osm.tsv
    python -m pipelines.names.fetch wikidata HAND                labels, codes and positions: wd_*.tsv
    python -m pipelines.names.fetch tewiki DUMP.xml.bz2 PROPS.sql.gz HAND    Telugu Wikipedia, from its public dump: te_pages.tsv, te_lists.tsv

Everything passes the no-label filter before it is written: a row whose name is refused is left out, only totals are printed.
"""
from __future__ import annotations
import bz2, csv, gzip, json, re, sys
import xml.etree.ElementTree as ET
from pathlib import Path
from pipelines.base.telugu_names import SPARQL, WIKIDATA, ask
from pipelines.common.no_label import CONTACT, NoLabel

RULES = NoLabel()
AREA = (76.6, 12.5, 84.9, 19.3)
KEEP = "place railway station waterway natural water leisure tourism historic amenity aeroway boundary landuse landform man_made power office industrial ref railway:ref wikidata wikipedia operator:type".split()


def table(path: Path, head: list[str], rows: list[list]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, escapechar="\\")
        w.writerow(head)
        w.writerows([re.sub(r"\s+", " ", str(x)) for x in r] for r in rows)
    print(path.name, len(rows), flush=True)


def osm(pbf: str, hand: Path) -> None:
    import osmium, osmium.filter
    rows, make = [], osmium.geom.WKBFactory()
    import shapely
    for o in osmium.FileProcessor(pbf).with_areas().with_filter(osmium.filter.KeyFilter("name", "name:en", "name:te")):
        t = {x.k: x.v for x in o.tags}
        if "wikidata" not in t and ("highway" in t or "shop" in t or ("building" in t and not any(k in t for k in KEEP[:13]))): continue
        if not RULES.verdict(t).drop and not any(CONTACT.search(v) for k, v in t.items() if "name" in k):
            if o.is_node(): i, x, y = f"n{o.id}", o.lon, o.lat
            elif o.is_area():
                try: p = shapely.from_wkb(make.create_multipolygon(o)).representative_point()
                except RuntimeError: continue
                i, x, y = f"{'w' if o.from_way() else 'r'}{o.orig_id()}", p.x, p.y
            elif o.is_way() and not o.is_closed():
                n = [q for q in o.nodes if q.location.valid()]
                if not n: continue
                i, x, y = f"w{o.id}", n[len(n) // 2].lon, n[len(n) // 2].lat
            elif o.is_relation() and t.get("type") in ("waterway", "route"): i, x, y = f"r{o.id}", 0, 0
            else: continue
            other = {k: v for k, v in t.items() if re.fullmatch(r"(?:alt|old|official|short|loc)_name(?::te|:en)?", k)}
            rows.append([i, round(x, 5), round(y, 5), t.get("name", ""), t.get("name:en", ""), t.get("name:te", ""), json.dumps({k: t[k] for k in KEEP if k in t}, ensure_ascii=False), json.dumps(other, ensure_ascii=False)])
    table(hand / "osm.tsv", "id lon lat name en te tags other".split(), rows)


def ok(*names: str) -> bool: return all(RULES.name_ok(n) for n in names if n)


def wikidata(hand: Path) -> None:
    val = lambda b, k: b.get(k, {}).get("value", "")
    q = lambda b, k: val(b, k).rsplit("/", 1)[-1]

    def run(what: str, query: str) -> list[dict]:
        try: got = ask(SPARQL, {"query": query, "format": "json"}, 3)["results"]["bindings"]
        except RuntimeError as e: print(what, "FAILED", e, flush=True); return []
        print(what, len(got), flush=True); return got
    # 1. items that the map names: labels, aliases, article, station code
    ids = set()
    for r in csv.DictReader((hand / "osm.tsv").open(encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE, escapechar="\\"):
        ids |= set(re.findall(r"\bQ\d+\b", json.loads(r["tags"]).get("wikidata", "")))
    ids, rows = sorted(ids), []
    print("items named on the map", len(ids), flush=True)
    for n in range(0, len(ids), 50):
        try: got = ask(WIKIDATA, {"action": "wbgetentities", "ids": "|".join(ids[n:n + 50]), "props": "labels|aliases|sitelinks|claims", "languages": "en|te", "sitefilter": "tewiki|enwiki", "format": "json"})["entities"]
        except RuntimeError as e: print("items", n, "FAILED", e, flush=True); continue
        for i, e in got.items():
            claim = lambda p: [c["mainsnak"]["datavalue"]["value"] for c in e.get("claims", {}).get(p, []) if "datavalue" in c.get("mainsnak", {})]
            at = (claim("P625") or [{}])[0]
            r = [e.get("id", i), e.get("labels", {}).get("en", {}).get("value", ""), e.get("labels", {}).get("te", {}).get("value", ""), "|".join(a["value"] for a in e.get("aliases", {}).get("te", [])), "|".join(a["value"] for a in e.get("aliases", {}).get("en", [])),
                 e.get("sitelinks", {}).get("tewiki", {}).get("title", ""), e.get("sitelinks", {}).get("enwiki", {}).get("title", ""), "|".join(x["id"] for x in claim("P31") if "id" in x), "|".join(map(str, claim("P296"))), "|".join(map(str, claim("P5578") + claim("P12745"))),
                 at.get("longitude", ""), at.get("latitude", "")]
            if ok(*r[1:7]): rows.append(r)
    table(hand / "wd_tagged.tsv", "item en te te_alias en_alias tewiki enwiki kind station census lon lat".split(), rows)
    # 2. stations by code
    rows = [[q(b, "i"), val(b, "c"), val(b, "en"), val(b, "te"), val(b, "at")] for b in run("stations", '''SELECT ?i ?c ?en ?te ?at WHERE { ?i wdt:P296 ?c ; wdt:P17 wd:Q668 ; rdfs:label ?te . FILTER(LANG(?te)="te")
        OPTIONAL { ?i rdfs:label ?en . FILTER(LANG(?en)="en") } OPTIONAL { ?i wdt:P625 ?at } }''') if ok(val(b, "en"), val(b, "te"))]
    table(hand / "wd_stations.tsv", "item code en te at".split(), rows)
    # 3. everything with a Telugu label and a position in and around the state
    rows = {}
    for x in range(int(AREA[0]), int(AREA[2]) + 1):
        for y in range(int(AREA[1]), int(AREA[3]) + 1):
            if (x < 79 and y > 16) or (x > 80 and y < 15) or (x > 82 and y < 16): continue
            for dx in (0, .5):
                got = run(f"cell {x + dx} {y}", f'''SELECT ?i ?en ?te ?at ?k ?m WHERE {{ SERVICE wikibase:box {{ ?i wdt:P625 ?at . bd:serviceParam wikibase:cornerWest "Point({x + dx} {y})"^^geo:wktLiteral ; wikibase:cornerEast "Point({x + dx + .5} {y + 1})"^^geo:wktLiteral . }}
                    ?i rdfs:label ?te . FILTER(LANG(?te)="te") OPTIONAL {{ ?i rdfs:label ?en . FILTER(LANG(?en)="en") }} OPTIONAL {{ ?i wdt:P31 ?k }} OPTIONAL {{ ?i wdt:P131 ?p . ?p rdfs:label ?m . FILTER(LANG(?m)="en") }} }}''')
                for b in got:
                    if ok(val(b, "en"), val(b, "te")): rows.setdefault(q(b, "i"), [q(b, "i"), val(b, "en"), val(b, "te"), val(b, "at"), set(), val(b, "m")])[4].add(q(b, "k"))
    table(hand / "wd_box.tsv", "item en te at kind mandal".split(), [[*r[:4], "|".join(sorted(r[4])), r[5]] for r in rows.values()])
    # 4. villages by census code with a Telugu alias or an article but perhaps no label; and by mandal
    rows = []
    for prop in ("P5578", "P12745"):
        for head in ["57", "58", "59", "6", "9"]:
            for b in run(f"{prop} {head}", f'''SELECT ?i ?c ?te ?en ?w WHERE {{ ?i wdt:{prop} ?c . FILTER(STRSTARTS(STR(?c), "{head}") && STRLEN(STR(?c)) = 6) {{ ?i skos:altLabel ?te . FILTER(LANG(?te)="te") BIND("alias" AS ?w) }}
                    UNION {{ ?a schema:about ?i ; schema:isPartOf <https://te.wikipedia.org/> ; schema:name ?te . BIND("article" AS ?w) }} OPTIONAL {{ ?i rdfs:label ?en . FILTER(LANG(?en)="en") }} }}'''):
                if ok(val(b, "en"), val(b, "te")): rows.append([prop, val(b, "c"), q(b, "i"), val(b, "te"), val(b, "en"), val(b, "w")])
    table(hand / "wd_codes_more.tsv", "prop code item te en way".split(), rows)
    rows = []
    for d in {(q(b, "d"), val(b, "en")) for b in run("districts", 'SELECT ?d ?en WHERE { ?d wdt:P31/wdt:P279* wd:Q1149652 ; wdt:P131 wd:Q1159 ; rdfs:label ?en . FILTER(LANG(?en)="en") }')}:
        for b in run(f"district {d[1]}", f'''SELECT ?i ?en ?te ?m ?mt WHERE {{ ?p wdt:P131 wd:{d[0]} ; rdfs:label ?m . FILTER(LANG(?m)="en") ?i wdt:P131 ?p ; rdfs:label ?te . FILTER(LANG(?te)="te") OPTIONAL {{ ?p rdfs:label ?mt . FILTER(LANG(?mt)="te") }} OPTIONAL {{ ?i rdfs:label ?en . FILTER(LANG(?en)="en") }} }}'''):
            if ok(val(b, "en"), val(b, "te")): rows.append([q(b, "i"), val(b, "en"), val(b, "te"), val(b, "m"), val(b, "mt"), d[1]])
    table(hand / "wd_mandals.tsv", "item en te mandal mandal_te district".split(), rows)


LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]*))?\]\]")


def tewiki(dump: str, props: str, hand: Path) -> None:
    item = {}
    for line in gzip.open(props, "rt", encoding="utf-8", errors="replace"):
        for p, v in re.findall(r"\((\d+),'wikibase_item','(Q\d+)'", line): item[p] = v
    print("articles with an item", len(item), flush=True)
    pages, lists, n, refused = [], [], 0, 0
    for _, e in ET.iterparse(bz2.open(dump)):
        if not e.tag.endswith("}page"): continue
        ns = e.tag[:-4]
        if e.findtext(ns + "ns") == "0":
            n += 1
            title, pid, text = e.findtext(ns + "title"), e.findtext(ns + "id"), e.findtext(f"{ns}revision/{ns}text") or ""
            to = re.match(r"\s*#(?:REDIRECT|దారిమార్పు)\s*:?\s*\[\[([^\]|#]+)", text, re.I)
            if not to and not ok(title): refused += 1
            elif not to:
                codes = sorted(set(re.findall(r"కోడ్[^0-9\n]{0,40}(\d{6})(?!\d)", text)))
                station = sorted(set(re.findall(r"\|\s*(?:code|station_code|స్టేషన్ కోడ్)\s*=\s*(?:\{\{[^|}]*\|)?\s*([A-Z]{2,5})\b", text)))
                at = re.search(r"\{\{\s*[Cc]oord\s*\|([^}]{5,80})\}\}", text)
                intro = re.sub(r"\{\{[^{}]*\}\}", " ", re.sub(r"\{\{[^{}]*\}\}", " ", re.sub(r"<ref.*?(?:</ref>|/>)", " ", text[:9000], flags=re.S))).strip()
                intro = re.sub(r"\{\|.*?\|\}", " ", intro, flags=re.S)
                latin = [x for x in re.findall(r"[A-Za-z][A-Za-z .\-()']{2,60}", re.sub(r"\[\[(?:File|Image|దస్త్రం|బొమ్మ)[^\]]*\]\]|https?:\S+|'''?", " ", intro)[:500]) if ok(x)][:3]
                mandal = re.findall(r"([\u0c00-\u0c7f][\u0c00-\u0c7f. \-()]{1,40}?)\s*మండల(?:ం|ాని|ంలో|పు)", re.sub(r"\[\[|\]\]|'''?", "", intro)[:600])[:3]
                name = re.findall(r"\|\s*(?:name|official_name|native_name|పేరు)\s*=\s*([^\n|{}<]{2,60})", text[:4000])[:3]
                if codes or station or "ఆంధ్ర" in text[:6000] or pid in item and at:
                    pages.append([title, item.get(pid, ""), "|".join(codes), "|".join(station), at[1] if at else "", "|".join(latin), "|".join(m.strip() for m in mandal), "|".join(x.strip() for x in name if ok(x)), "|".join(c for c in re.findall(r"\[\[వర్గం:([^\]|]+)", text)[:12] if ok(c))])
                if re.search(r"మండలం(?: \(.*\))?$", title) or re.search(r"మండలం లోని|మండలంలోని (?:రెవిన్యూ |రెవెన్యూ )?గ్రామాలు|రెవ[ిె]న్యూ గ్రామాలు", text):
                    sec = ""
                    for k, line in enumerate(text.split("\n")):
                        if h := re.match(r"\s*=+\s*(.*?)\s*=+\s*$", line): sec = h[1]
                        elif re.match(r"\s*[#*]", line) or line.startswith("|"):
                            clean = LINK.sub(lambda m: f"[{m[1].strip()}|{(m[2] or m[1]).strip()}]", re.sub(r"<ref.*?(?:</ref>|/>|$)|\{\{[^{}]*\}\}", "", line))
                            if len(clean) < 1500 and re.search(r"[\u0c00-\u0c7f]", clean) and "గ్రామ" in sec and ok(clean): lists.append([title, k, sec, clean.strip()])
            elif ok(title, to[1]) and len(title) < 60: pages.append([title, "->" + to[1].strip(), "", "", "", "", "", "", ""])
        e.clear()
    print("articles", n, "refused", refused, flush=True)
    table(hand / "te_pages.tsv", "title item codes station at latin mandal name cats".split(), pages)
    table(hand / "te_lists.tsv", "title line section text".split(), lists)


if __name__ == "__main__":
    csv.field_size_limit(10 ** 9)
    if sys.argv[1] == "osm": osm(sys.argv[2], Path(sys.argv[3]))
    if sys.argv[1] == "wikidata": wikidata(Path(sys.argv[2]))
    if sys.argv[1] == "tewiki": tewiki(sys.argv[2], sys.argv[3], Path(sys.argv[4]))
