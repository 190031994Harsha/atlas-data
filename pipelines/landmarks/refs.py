"""Collects what a model maker needs to look at: size lines of Wikipedia, a few small
pictures with free licences from Wikimedia Commons (with author and licence). One request at a time, robots and limits respected.
Everything passes the no-label filter. Nothing here is published with the app.

python -m pipelines.landmarks.refs CANDIDATES.json OUT
"""
import json, math, os, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from pipelines.common.no_label import NoLabel

AGENT = "bharat-atlas-reader/0.1"
rules = NoLabel()
cands = json.load(open(sys.argv[1])); out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
only = [x for x in os.environ.get("ONLY", "").split("|") if x]
if only: cands = [c for c in cands if c["id"] in only]


def get(url, binary=False):
    """One request at a time with a pause; when the server says "too many" we wait as long as it asks."""
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=40) as r: b = r.read(8_000_000)
            time.sleep(1.2); return b if binary else json.loads(b)
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get("Retry-After") or 0) if (e.headers.get("Retry-After") or "0").isdigit() else 0
            print("again", e.code, "wait", wait, url[:90], flush=True)
            if e.code != 429: return None
            time.sleep(max(20, min(wait, 90)))
        except Exception as e:  # noqa: BLE001
            print("again", type(e).__name__, str(e)[:80], flush=True); time.sleep(5)
    return None


def api(host, **q):
    return get(f"https://{host}/w/api.php?" + urllib.parse.urlencode({"format": "json", "formatversion": 2, **q})) or {}


SIZE = re.compile(r"\b\d[\d.,]*\s*(?:-|to)?\s*(?:m\b|met(?:er|re)s?|ft\b|feet|foot|storey|stor(?:y|ies)|tier|floor|inch|km\b|acres?|gates?|spans?|pillars?|steps?|caves?)|built|constructed|centur|height|tall\b", re.I)
bad = re.compile(r"sailor|soldier|armed forces|defen[cs]e|command\b|missile|warship|garrison|naval|navy", re.I)
for c in cands:
    d = out / c["id"]; d.mkdir(exist_ok=True)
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
    print(c["id"], len(lines), "lines", flush=True)


def hand():
    subprocess.run(["bash", "pipelines/common/handover.sh", str(out), f"try/{os.environ['NAME']}"], check=False, stdout=subprocess.DEVNULL)


hand()
sights = {s["id"]: s for s in json.load(open("out/travel/sights.json"))["items"]}
for n, c in enumerate(cands):
    credit, seen, d = [], set(), out / c["id"]
    d.mkdir(exist_ok=True)
    known = [s["picture"]["file"] for s in sights.values() if s.get("picture") and c["at"] and abs(s["at"][0] - c["at"][0]) < 0.002 and abs(s["at"][1] - c["at"][1]) < 0.002]
    pages = []
    ask = dict(action="query", prop="imageinfo", iiprop="url|extmetadata", iiurlwidth=960)
    if c.get("files"):  # chosen by hand after the survey: exactly these
        for k in range(0, len(c["files"]), 10): pages += api("commons.wikimedia.org", titles="|".join("File:" + x for x in c["files"][k:k + 10]), **ask).get("query", {}).get("pages", [])
        order = {x.replace("_", " "): i for i, x in enumerate(c["files"])}; pages.sort(key=lambda p: order.get(p["title"][5:], 99)); known = []
    if known: pages += api("commons.wikimedia.org", titles="|".join("File:" + k for k in known[:1]), **ask).get("query", {}).get("pages", [])
    for s in ([] if c.get("files") else c["commons"]):
        r = api("commons.wikimedia.org", generator="search", gsrsearch=f"{s} filetype:bitmap", gsrnamespace=6, gsrlimit=8, **ask).get("query", {}).get("pages", [])
        pages += sorted(r, key=lambda p: p.get("index", 0))[: 6 if len(c["commons"]) == 1 else 3]
    print(c["id"], "found", len(pages), flush=True)
    for p in pages:
        if len(credit) >= (8 if c.get("files") else 5) or not p.get("imageinfo"): continue
        i = p["imageinfo"][0]; m = i.get("extmetadata", {}); t = p["title"]
        if t in seen or not rules.name_ok(t) or bad.search(t) or bad.search(re.sub("<[^>]+>", " ", m.get("ImageDescription", {}).get("value", ""))): continue
        seen.add(t); b = get(i.get("thumburl") or i["url"], True)
        if not b: continue
        f = f"{len(credit):02d}.jpg"; (d / f).write_bytes(b)
        credit.append({"file": f, "title": t, "licence": m.get("LicenseShortName", {}).get("value"), "by": re.sub("<[^>]+>", "", m.get("Artist", {}).get("value", "")).strip()[:80], "page": i.get("descriptionurl"), "text": re.sub("<[^>]+>", " ", m.get("ImageDescription", {}).get("value", ""))[:200]})
    (d / "pictures.json").write_text(json.dumps(credit, ensure_ascii=False, indent=0), "utf-8")
    print(c["id"], len(credit), "pictures", flush=True)
    if n % 6 == 5: hand()
hand()
