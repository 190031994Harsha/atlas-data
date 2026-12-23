"""Small files for "nearest beach, temple, airport ..." and other names of places, for "ask the atlas".

    python -m pipelines.ask.near PLACES.pmtiles [AP.osm.pbf]

PLACES.pmtiles and AP.osm.pbf come from the release `tiles` (tools/release.py). Both are already cleaned by the no-label
filter; every name runs through it once more here. The extract is used only for the tags behind a place (religion, kind of
school, cash machine). Needs: pmtiles, mapbox-vector-tile, osmium, pyyaml. Prints totals only, never a name that was left out.
"""
from __future__ import annotations
import csv, gzip, json, math, re, shutil, sys
from collections import Counter, defaultdict
from pathlib import Path
from pipelines.base.fold import fold
from pipelines.common.no_label import CONTACT, NoLabel

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "out" / "ask"
MAX_FILE = 250_000
KIND = {"beach": "beach", "worship": "temple", "airport": "airport", "port": "port", "school": "school", "college": "college", "bank": "bank",
        "post": "post", "hotel": "hotel", "market": "market", "shop": "shop", "park": "park", "museum": "museum"}
# Two entries with the same sound key closer than this (km) are one place.
SAME_KM = {"beach": 4, "airport": 5, "port": 6, "museum": 1, "park": 0.4, "market": 0.4, "college": 0.4, "temple": 0.15, "school": 0.15}


def words(text: str, flags=re.I) -> re.Pattern:
    """English words at a word border, Telugu ones anywhere."""
    parts = text.split("|")
    latin = [p for p in parts if p.isascii()]; other = [p for p in parts if not p.isascii()]
    return re.compile("|".join(([r"\b(?:" + "|".join(latin) + ")"] if latin else []) + other), flags)


# The six public airports of Andhra Pradesh with an IATA code, chosen one by one. Private strips, heliports, strips without
# flights and the old airport of Visakhapatnam (OpenStreetMap: its code went to the new airport at Bhogapuram, opened 2026-08-17) are not listed.
AIRPORTS = {"o:r20949062", "o:w82611242", "o:w824636558", "o:w135670403", "o:r17250056", "o:w1433987827"}
# Sea ports that handle cargo today. Ports under construction are projects, fishing harbours and shipyards are not trade ports.
PORTS = {"o:r14724956", "o:r14718755", "o:r14279766", "o:w136146085", "o:w684512907", "o:w369454724", "o:w369458014"}

HINDU = words(r"temple|\w*kov[ei]+la?\b|kovil|koil|gudi\b|\w*alayam\b|\w*aalayam\b|\w*devasth?an\w*|mandir\w*|\w*swamy|\w*peeth?am\b|\w*swami\b|devalay\w*|\w*ammavari|\w*eshwara\b|\w*eswara\b|"
              r"shivalay\w*|sivalay\w*|ramalay\w*|ayyappa\w*|hanuman|anjaneya\w*|vinayaka|ganesh|sai ?baba|venkateswara|iskcon|ఆలయం|దేవాలయ|కోవెల|గుడి|మందిరం|దేవస్థాన|స్వామి|అమ్మవారి|రామాలయ|శివాలయ|ఆంజనేయ")
NOT_HINDU = words(r"church\w*|chruch|chirch|cathedral|chapel|christ\w*|kristu\w*|krist\w*|jesus|yesu\w*|yehova\w*|kr[ei]+s[th]+u\w*|siyon\w*|calav\w*|suvar[td]\w*|krupa\w*|premalaya\w*|evang\w*|blood|bel[ie]+vers?|lou?rdh?u\w*|lourdes|velankanni|velangan\w*|gospel|baptist|luther\w*|pentecost\w*|bethel|beth\w*|zion|sion|"
                  r"hebron|cal[vu]a?ry|emm?anuel|immanuel|csi\b|rcm\b|lef\b|assembly|ministr\w*|prayer|prard?h?ana|prarthana|fellowship|trinity|st\b|saint|holy|mary\b|mariya\w*|our lady|shrine|salvation|"
                  r"gethsem\w*|philadelphia|bible|catholic|parish|manna|nirikshana|mandasangham|sangham\b|mas[jzs]e?e?[idt]+\w*|mosque|dargah?\w*|durgah|eid ?gah?\w*|idgah|idga|makka|madina|jamia|madar\w*|islam\w*|"
                  r"jain|buddh\w*|boudh\w*|vihar\b|vihara|stupa|gurud?wara|sikh|chaitya|pagoda|kingdom hall|jehovah|agape|గురుద్వారా|చర్చి|యేసు|క్రీస్తు|క్రైస్తవ|మసీదు|మస్జిద్|ప్రార్థన|ప్రార్ధన|దర్గా|బౌద్ధ|జైన|లూర్దు|సంఘం|మేరీ")
NOT_TEMPLE = words(r"arch\b|plant\b|function|kalyana ?mandapam|parking|entrance|ticket|counter|bus ?stop|circle|hostel|college|school")
SCHOOL = words(r"\w*school|vidya\w*|high ?sch\w*|zphs?\b|z\.? ?p|mpps?\b|mpups?\b|\w*patasala|\w*pathshala|convent|kendriya|navodaya|gurukul\w*|kasturba|kgbv|kinder\w*|play ?school|montessori|e\.?m\.?\b|public|"
               r"anganwadi|పాఠశాల|విద్యా|స్కూల్|బడి\b|గురుకుల")
NOT_SCHOOL = words(r"driving|dance|music|tuition\w*|tutor\w*|coaching|computer|spoken|yoga|karate|swim\w*|beauty|tailor\w*|cooking|cricket|abacus|training|ground|hostel|bus\b|canteen|gate\b|motor|training|art school|consult\w*|"
                   r"library|toilet|statue|kitchen|parking|uniform|office\b|block\b|defen[cs]e|academy of|infotech|overseas")
COLLEGE = words(r"\w*college|university|\w*institut\w*|polytechnic|iti\b|i\.t\.i|academy|vidya\w*|iiit|iit\b|iim\b|nit\b|iiser|kalasala|jntu\w*|rgukt|campus|school of|junior|degree|b\.?ed\b|కళాశాల|విశ్వవిద్యాల|కాలేజ")
NOT_COLLEGE = words(r"hostel|canteen|block\b|department|dept|depart\w*|gate\b|ground|parking|library|statue|bus\b|coaching|driving|beauty|computer|spoken|consult\w*|overseas|tuition\w*|dance|software|(?<!industrial )training|office\b|defen[cs]e|police|school of beauty|mess\b|store")
BANK = words(r"\w*bank\w*|sbi\b|co-?operative|credit|society|grameena|vikas|boi\b|pnb\b|hdfc|icici|బ్యాంక్|బ్యాంకు")
NOT_BANK = words(r"atm\b|\w*atm\b|a\.t\.m|cash ?point|blood|csp\b|customer service|service point|mitra|kiosk|colony|loan\w*|agent|consult\w*|eye|food bank|insurance|mutual|bc point|financial|gold|బ్లడ్|ఏటీఎం|ఎటిఎం")
POST = words(r"post\b|post ?office\w*|\w*postal|postoffice|s\.?o\b|b\.?o\b|h\.?o\b|gpo|india post|తపాలా|పోస్ట|అంచె")
NOT_POST = words(r"courier|check ?post|dtdc|blue ?dart|express")
HOTEL = words(r"\w*hotel\w*|lodg\w*|\w*resort\w*|inn\b|residency|guest ?house|\w*stay\w*|suites?|dormitory|hostel|palace|grand|oyo\b|haritha|deluxe|cottages?|villas?|rooms?|tourism|choultry|satram|nilayam|sadan\w*|"
              r"retreat|regency|continental|international|park|plaza|residence|comforts?|towers?|heritage|bhavan|camp|హోటల్|లాడ్జి|రిసార్ట్|అతిథి|సత్రం|నిలయం")
NOT_HOTEL = words(r"boys|girls|ladies|gents|men'?s|womens?|working|student\w*|pg\b|p\.g|paying|bc\b|sc\b|st\b|college|tiffin\w*|mess\b|curry|restaurant only|biryani|function hall|apartments?|hostels?|institute|project|quarters|college")
MARKET = words(r"\w*market\w*|\w*bazaa?r\w*|santha\b|shandy|sandhai|mandi\b|rythu|raitu|మార్కెట్|బజార్|సంత|రైతు")
NOT_MARKET = words(r"marketing|super ?market|hyper ?market|stock|share|digital|market ?yard office|supermarket|mini ?market|committee|office\b|agency|agencies|road\b|street\b")
PARK = words(r"\w*park\b|garden\w*|udyan\w*|vanam\b|\w*vanam\b|sanctuary|wls\b|wild ?life|tiger reserve|biosphere|పార్క|ఉద్యాన|వనం|అభయారణ్యం")
NOT_PARK = words(r"mango|coconut|nurser\w*|farms?\b|function|convention|hotel|lodge|residen\w*|apartment\w*|layout|it park|software|industrial|apparel|food park|textile|tech\w*|business|parking|police|school|restaurant|palm|"
                 r"wedding|marriage|kalyana\w*|banquet|estate|venture\w*|villa\w*|\w*water ?park|street|under prep\w*|ketcric|solar|bus|rose garden function|family|dhaba|bar\b|agro|cashew|private|house|event\w*|fruit")
# "Garden" alone is often a private orchard or a wedding hall
GARDEN = words(r"\w*park\b|public|municipal|botanical|rose|fountain|zoological|children\w*|city|gandhi|nehru|ambedkar|herbal|rock")
MUSEUM = words(r"\w*museum|science cent\w*|planetarium|మ్యూజియం|ప్రదర్శనశాల")
NOT_MUSEUM = words(r"canteen|store|shop|gallery")
BEACH = words(r"\w*beach\b|బీచ్|సముద్ర తీర")
NOT_BEACH = words(r"resort|market|view ?point|park\b|hotel|restaurant|road\b|harbour|cottages?|house|villa\w*|police")
# A shop is shown only if its name says what it is: a bare name of a person never passes.
SHOP = words(r"\w*stores?\b|\w*mart\b|\w*shop\w*|\w*mall\b|\w*market\w*|bazaa?r|kirana\w*|general|provision\w*|textiles?|sarees?|silks?|cloth\w*|garments?|fashions?|dress\w*|readymades?|\w*wears?\b|collections?|boutique|"
             r"jewell?\w*|gold\b|mobiles?|cell\b|phones?|electronics?|electricals?|computers?|home needs|furnitures?|hardware|sanitary|paints?|tiles|steels?|cements?|traders?|trading|enterprises?|agenc\w*|book\w*|stationer\w*|"
             r"foot ?wear|shoes?|bata\b|sweets?|baker\w*|dairy|milk|fruits?|vegetables?|flowers?|gifts?|toys?|sports?|optic\w*|opticals?|watch\w*|motors?|automobiles?|auto\w*|tyres?|cycles?|spares?|batter\w*|honda|hero|tvs|bajaj|"
             r"suzuki|yamaha|hyundai|tata|toyota|mahindra|kia|maruti|showroom|emporium|outlet|centre|center|digital|xerox|studio|photo\w*|fertili[sz]ers?|seeds?|pesticides|plywoods?|glass|granites?|marbles?|wines?|"
             r"reliance|trends|d-?mart|more\b|spencer\w*|vishal|ratnadeep|croma|bajaj|big ?bazaar|zudio|max\b|lenskart|samsung|vivo\b|oppo\b|lg\b|sony|mi\b|apple|poorvika|sangeetha|lot\b|big ?c\b|heritage fresh|"
             r"supplies|services?|sales|world|foods?|organics?|handlooms?|khadi|apco|lepakshi handicrafts|దుకాణం|స్టోర్|కిరాణా|మార్ట్|షాప్|టెక్స్‌టైల్|జ్యువెలర్|సూపర్")
NOT_SHOP = words(r"consult\w*|real ?estate|office\b|astrolog\w*|finance|loan\w*|tuition\w*|service center for|massage|spa\b|escort\w*|temple|church|college|school\b|hospital|clinic|police|bank\b")
KEEP = {"temple": (HINDU, NOT_HINDU), "school": (SCHOOL, NOT_SCHOOL), "college": (COLLEGE, NOT_COLLEGE), "bank": (BANK, NOT_BANK), "post": (POST, NOT_POST), "hotel": (HOTEL, NOT_HOTEL),
        "market": (MARKET, NOT_MARKET), "park": (PARK, NOT_PARK), "museum": (MUSEUM, NOT_MUSEUM), "beach": (BEACH, NOT_BEACH), "shop": (SHOP, NOT_SHOP)}
# Points that lie at the wrong place on the map (looked at on 2026-12-23): "RK beach" at Rushikonda, "Bheemunipatnam Beach" in the harbour of Visakhapatnam.
WRONG = {"o:n13204634107", "ov:3c3644a7-9c7f-4fb1-a96a-a8d3228c9d66"}
# Names that say only what the thing is: as good as no name.
BARE = {fold(w) for w in "beach|sea beach|temple|hindu temple|gudi|mandir|kovil|school|college|bank|atm|hotel|lodge|shop|store|garden|museum|playground|children park|childrens park|"
        "shops|new shop|గుడి|ఆలయం|దేవాలయం|పాఠశాల|స్కూల్|బ్యాంక్|హోటల్|బీచ్".split("|")}
PERSON = re.compile(r"^\s*(dr|adv|advocate|prof|mr|mrs|ms|smt)\b[.\s]", re.I)


def fits(what: str, en: str, te: str, oid: str, tags: dict[str, str]) -> bool:
    """Does this row belong into the file `what`? Tags are those of OpenStreetMap, {} for Overture or when unknown."""
    name = f"{en} | {te}".strip(" |")
    if oid in WRONG or not name or all(fold(n) in BARE or not fold(n) for n in (en, te) if n): return False
    if CONTACT.search(name) or PERSON.search(en) and what in ("shop", "hotel", "bank", "market"): return False
    if what == "airport": return oid in AIRPORTS
    if what == "port": return oid in PORTS
    yes, no = KEEP[what]
    if what == "bank": name = re.sub(r"\bbranch\s*(?:&|and)\s*atm\b", "branch", name, flags=re.I)
    if no.search(name): return False
    if what == "temple":
        if NOT_TEMPLE.search(name): return False
        religion = tags.get("religion", "").lower()
        return religion.startswith("hindu") or (not religion and bool(yes.search(name)))
    if what == "bank" and tags.get("amenity") == "atm": return False
    # for these a tag of OpenStreetMap is enough; Overture must say it in the name
    if what in ("school", "college", "bank") and tags.get("amenity") in ("school", "kindergarten", "college", "university", "bank"): return True
    if what == "shop" and tags.get("shop") in ("supermarket", "mall", "department_store") : return True
    if what == "park" and re.search(r"garden", name, re.I) and not GARDEN.search(name): return False
    return bool(yes.search(name))


def read_tiles(path: str) -> dict[str, dict]:
    from pmtiles.reader import MmapSource, Reader, all_tiles
    import mapbox_vector_tile
    got = {}
    with open(path, "rb") as f:
        src = MmapSource(f); top = Reader(src).header()["max_zoom"]
        for (z, x, y), raw in all_tiles(src):
            if z != top: continue
            layer = mapbox_vector_tile.decode(gzip.decompress(raw), default_options={"y_coord_down": True}).get("p")
            if not layer: continue
            size, n = layer["extent"], 2 ** z
            for ft in layer["features"]:
                p, (px, py) = ft["properties"], ft["geometry"]["coordinates"]
                if p["k"] not in KIND: continue
                inside = 0 <= px < size and 0 <= py < size       # the copy in the rim of the next tile is the same point
                if p["id"] in got and not inside: continue
                lon = (x + px / size) / n * 360 - 180
                lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + py / size) / n))))
                got[p["id"]] = {"id": p["id"], "k": p["k"], "r": p["r"], "en": p.get("en", ""), "te": p.get("te", ""), "at": (round(lon, 4), round(lat, 4))}
    return got


def read_tags(path: str, wanted: set[str]) -> dict[str, dict[str, str]]:
    import osmium
    got = {}
    for o in osmium.FileProcessor(path).with_filter(osmium.filter.KeyFilter("amenity", "shop", "tourism", "leisure", "natural")):
        oid = f"o:{'n' if o.is_node() else 'w' if o.is_way() else 'r'}{o.id}"
        if oid in wanted: got[oid] = {k: o.tags[k] for k in ("amenity", "religion", "shop") if k in o.tags}
    return got


def km(a, b) -> float:
    return math.hypot((a[0] - b[0]) * 111.32 * math.cos(math.radians((a[1] + b[1]) / 2)), (a[1] - b[1]) * 110.57)


def once(rows: list[dict], what: str) -> list[dict]:
    """The same place from two maps, or as point and as area: keep the more important one, OpenStreetMap first."""
    limit, by_name, out = SAME_KM.get(what, 0.1), defaultdict(list), []
    for r in sorted(rows, key=lambda r: ("src" not in r, not r["id"].startswith("o:"), r["r"], not r["te"], r["id"])):
        keys = {fold(n) for n in (r["en"], r["te"]) if n}
        if what == "beach" and any(km(r["at"], o["at"]) < 1 for o in out): continue      # one stretch of sand, several spellings
        if any(km(r["at"], o["at"]) < limit for k in keys for o in by_name[k]): continue
        for k in keys: by_name[k].append(r)
        out.append(r)
    return out


def add_sights(rows: list[dict], what: str) -> list[dict]:
    """Beaches and museums of the hand-checked list out/travel/sights.json: better names, and those missing on the map."""
    kind = {"beach": "beach", "museum": "museum"}.get(what)
    if not kind: return rows
    for s in json.loads((ROOT / "out/travel/sights.json").read_text(encoding="utf-8"))["items"]:
        if s["kind"] != kind: continue
        new = {"id": s["id"], "r": 0, "en": s["name"]["en"], "te": s["name"].get("te", ""), "at": tuple(round(x, 4) for x in s["at"]), "src": "src:wikidata" if s["id"].startswith("wd:") else "src:osm"}
        first = lambda n: (fold(n).split() or [""])[0]
        rows = [r for r in rows if r["id"] != s["id"] and not (first(r["en"]) == first(new["en"]) and km(r["at"], new["at"]) < SAME_KM[what])] + [new]
    return rows


def cell(at) -> str: return f"{math.floor(at[0])}_{math.floor(at[1])}"


def dump(path: Path, data) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    path.write_bytes(raw)
    return len(raw)


def write(what: str, rows: list[dict], dates: dict[str, str]) -> tuple[dict, int]:
    def body(part):
        src = sorted({r.get("src") or ("src:osm" if r["id"].startswith("o:") else "src:overture-places") for r in part}, key=lambda s: (s != "src:osm", s))
        head = {"source": src[0], **({"sources": src} if len(src) > 1 else {}), "as_of": max(dates[s] for s in src)}
        return head, {**head, "rows": [[*r["at"], r["en"], r["te"], r["id"]] for r in part]}
    rows = sorted(rows, key=lambda r: (r["at"], r["id"]))
    head, whole = body(rows)
    if len(json.dumps(whole, ensure_ascii=False, separators=(",", ":")).encode()) <= MAX_FILE:
        size, cells = dump(OUT / "near" / f"{what}.json", whole), None
    else:
        parts = defaultdict(list)
        for r in rows: parts[cell(r["at"])].append(r)
        size, cells = 0, sorted(parts)
        for c in cells: size += dump(OUT / "near" / what / f"{c}.json", body(parts[c])[1])
    return {"cells": cells, "count": len(rows), **head}, size


def main(tiles: str, extract: str | None = None) -> None:
    rules = NoLabel()
    with (ROOT / "sources.csv").open(encoding="utf-8", newline="") as f: dates = {r["id"]: r["retrieved_at"] for r in csv.DictReader(f)}
    places = read_tiles(tiles)
    tags = read_tags(extract, set(places)) if extract else {}
    print(len(places), "places of the kinds used,", len(tags), "with tags from the extract")
    shutil.rmtree(OUT / "near", ignore_errors=True)
    index, total = {}, 0
    for k, what in KIND.items():
        all_rows = [r for r in places.values() if r["k"] == k]
        rows = [r for r in all_rows if fits(what, r["en"], r["te"], r["id"], tags.get(r["id"], {})) and rules.name_ok(r["en"], k=k) and rules.name_ok(r["te"], k=k)]
        fit = len(rows)
        rows = [r for r in once(add_sights(rows, what), what) if rules.name_ok(r["en"], k=k) and rules.name_ok(r["te"], k=k)]
        index[what], size = write(what, rows, dates); total += size
        print(f"{what:8} {len(all_rows):6} on the map {fit:6} fit {len(rows):6} written {size // 1000:5} KB", f"{len(index[what]['cells'])} cells" if index[what]["cells"] else "")
    total += dump(OUT / "near" / "index.json", index)
    print("near together", total // 1000, "KB")
    from pipelines.ask.alias import build
    build(OUT / "alias.json")
    used = sorted({s for h in index.values() for s in h.get("sources", [h["source"]])})
    entry = lambda i, name, sources: {"id": i, "type": "json", "path": f"data/ask/{name}", "bytes": (OUT / name).stat().st_size, "attribution": "OpenStreetMap contributors (ODbL 1.0); Overture Maps Foundation; Wikidata" if sources else "Bharat Atlas", "sources": sources, "built_at": max(h["as_of"] for h in index.values())}
    dump(ROOT / "out/catalog.d/ask.json", [entry("ask-near", "near/index.json", used), entry("ask-alias", "alias.json", [])])      # the index names the other files


if __name__ == "__main__":
    main(*sys.argv[1:3])
