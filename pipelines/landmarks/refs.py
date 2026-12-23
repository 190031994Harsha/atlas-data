"""Collects what a model maker needs to look at: size lines of Wikipedia, OpenStreetMap outlines around the place, a few small
pictures with free licences from Wikimedia Commons (with author and licence). One request at a time, robots and limits respected.
Everything passes the no-label filter. Nothing here is published with the app.

python -m pipelines.landmarks.refs CANDIDATES.json AP.osm.pbf OUT
"""
import json, math, os, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
import osmium
from pipelines.common.no_label import NoLabel

AGENT = "bharat-atlas-reader/0.1"
rules = NoLabel()
cands = json.load(open(sys.argv[1])); out = Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
only = [x for x in os.environ.get("ONLY", "").split("|") if x]
if only: cands = [c for c in cands if c["id"] in only]


def get(url, binary=False):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=40) as r: b = r.read(8_000_000)
            time.sleep(0.4); return b if binary else json.loads(b)
        except Exception as e:  # noqa: BLE001
            print("again", type(e).__name__, str(e)[:80]); time.sleep(4 * (k + 1))
    return None


def api(host, **q):
    return get(f"https://{host}/w/api.php?" + urllib.parse.urlencode({"format": "json", "formatversion": 2, **q})) or {}


# 1. outlines: two passes, first names anywhere, then everything around the places
class Names(osmium.SimpleHandler):
    def __init__(self):
        super().__init__(); self.hit = {c["id"]: [] for c in cands}; self.rx = [(c["id"], re.compile(c["osm"], re.I)) for c in cands]
    def see(self, o, kind, at):
        n = " ".join(filter(None, (o.tags.get("name"), o.tags.get("name:en"), o.tags.get("alt_name"))))
        if not n or not at: return
        for i, rx in self.rx:
            if rx.search(n) and len(self.hit[i]) < 60 and not (o.tags.get("highway") and "bridge" not in o.tags): self.hit[i].append({"id": f"{kind}{o.id}", "at": at, "tags": dict(o.tags)})
    def node(self, o): self.see(o, "n", [round(o.location.lon, 6), round(o.location.lat, 6)] if o.tags else None)
    def way(self, o):
        if not o.tags.get("name"): return
        p = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
        self.see(o, "w", [round(sum(a) / len(p), 6) for a in zip(*p)] if p else None)


names = Names(); names.apply_file(sys.argv[2], locations=True)
KEEP = ("building", "building:part", "historic", "amenity", "barrier", "man_made", "tourism", "bridge", "waterway", "natural", "leisure", "tower:type", "heritage", "religion", "highway", "railway", "landuse", "water")
spots = []
for c in cands:
    pts = [c["at"]] if c["at"] else [h["at"] for h in names.hit[c["id"]][:6]]
    spots += [(c, p) for p in pts]
grid = {}
for k, (c, p) in enumerate(spots):
    r = c["radius"] / 111000
    for i in range(math.floor((p[0] - r) * 50), math.floor((p[0] + r) * 50) + 1):
        for j in range(math.floor((p[1] - r) * 50), math.floor((p[1] + r) * 50) + 1): grid.setdefault((i, j), []).append(k)
near = [[] for _ in spots]


class Around(osmium.SimpleHandler):
    def put(self, o, kind, p):
        if not any(k in o.tags for k in KEEP): return
        done = set()
        for q in p:
            for k in grid.get((math.floor(q[0] * 50), math.floor(q[1] * 50)), ()):
                if k in done: continue
                c, at = spots[k]; mx = 111320 * math.cos(math.radians(at[1]))
                if math.hypot((q[0] - at[0]) * mx, (q[1] - at[1]) * 110600) <= c["radius"]:
                    done.add(k)
                    near[k].append({"id": f"{kind}{o.id}", "tags": {a: b for a, b in dict(o.tags).items() if not a.startswith(("addr", "source", "contact", "wiki"))},
                                    "xy": [[round((v[0] - at[0]) * mx, 1), round((v[1] - at[1]) * 110600, 1)] for v in p[:80]]})
    def node(self, o):
        if o.tags: self.put(o, "n", [(o.location.lon, o.location.lat)])
    def way(self, o):
        if o.tags: self.put(o, "w", [(n.lon, n.lat) for n in o.nodes if n.location.valid()])


Around().apply_file(sys.argv[2], locations=True)

SIZE = re.compile(r"\b\d[\d.,]*\s*(?:-|to)?\s*(?:m\b|met(?:er|re)s?|ft\b|feet|foot|storey|stor(?:y|ies)|tier|floor|inch|km\b|acres?|gates?|spans?|pillars?|steps?|caves?)|built|constructed|centur|height|tall\b", re.I)
bad = re.compile(r"sailor|soldier|armed forces|defen[cs]e|command\b|missile|warship|garrison|naval|navy", re.I)
for c in cands:
    d = out / c["id"]; d.mkdir(exist_ok=True)
    json.dump({"names": names.hit[c["id"]], "around": [{"origin": p, "features": near[k]} for k, (x, p) in enumerate(spots) if x is c]}, open(d / "osm.json", "w"), ensure_ascii=False, separators=(",", ":"))
    lines = []
    for t in c["wiki"]:
        r = api("en.wikipedia.org", action="query", prop="extracts|pageprops|coordinates|langlinks", explaintext=1, titles=t, redirects=1, lllang="te")
        for p in r.get("query", {}).get("pages", []):
            if p.get("missing"): lines.append(f"## no page: {t}"); continue
            lines.append(f"## {p['title']}  https://en.wikipedia.org/wiki/{p['title'].replace(' ', '_')}  te: {[x['title'] for x in p.get('langlinks', [])]}  at: {[(x['lon'], x['lat']) for x in p.get('coordinates', [])]}")
            s = [x for x in re.split(r"(?<=[.!?])\s+|\n", p.get("extract", "")) if x.strip()]
            for k, x in enumerate(s):
                if (k < 5 or SIZE.search(x)) and rules.name_ok(x) and not bad.search(x) and len(lines) < 70: lines.append(x[:400])
            q = p.get("pageprops", {}).get("wikibase_item")
            if q:
                e = api("www.wikidata.org", action="wbgetentities", ids=q, props="claims").get("entities", {}).get(q, {}).get("claims", {})
                for prop, label in (("P2048", "height"), ("P2043", "length"), ("P2049", "width"), ("P571", "inception"), ("P1101", "floors"), ("P625", "place")):
                    for s_ in e.get(prop, []): lines.append(f"wikidata {q} {label}: {json.dumps(s_['mainsnak'].get('datavalue', {}).get('value'))[:200]}")
    (d / "wiki.txt").write_text("\n".join(lines) + "\n", "utf-8")
    credit, seen = [], set()
    for s in c["commons"]:
        r = api("commons.wikimedia.org", action="query", generator="search", gsrsearch=f"{s} filetype:bitmap", gsrnamespace=6, gsrlimit=8 if len(c["commons"]) == 1 else 5, prop="imageinfo", iiprop="url|extmetadata|size", iiurlwidth=960)
        for p in sorted(r.get("query", {}).get("pages", []), key=lambda p: p.get("index", 0)):
            i = p["imageinfo"][0]; m = i.get("extmetadata", {}); t = p["title"]
            if t in seen or not rules.name_ok(t) or bad.search(t) or bad.search(re.sub("<[^>]+>", " ", m.get("ImageDescription", {}).get("value", ""))): continue
            seen.add(t); b = get(i.get("thumburl") or i["url"], True)
            if not b or len(b) > 1_500_000: continue
            f = f"{len(credit):02d}.jpg"; (d / f).write_bytes(b)
            credit.append({"file": f, "title": t, "licence": m.get("LicenseShortName", {}).get("value"), "by": re.sub("<[^>]+>", "", m.get("Artist", {}).get("value", "")).strip()[:80], "page": i.get("descriptionurl"), "text": re.sub("<[^>]+>", " ", m.get("ImageDescription", {}).get("value", ""))[:200]})
    json.dump(credit, open(d / "pictures.json", "w"), ensure_ascii=False, indent=0)
    print(c["id"], len(lines), "lines", len(credit), "pictures", len(names.hit[c["id"]]), "names")
