"""Reference photos for the miniatures: pictures that stand in the Wikipedia article of a landmark, then a search in Commons. Free licences only, with author.
One request at a time with a pause; a refused answer (also one with status 200 and an `error` inside) is asked again after a rest. python -m pipelines.india.photos CANDIDATES.json OUT"""
import json, os, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from pipelines.common.no_label import NoLabel

rules, out = NoLabel(), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
only = [x for x in os.environ.get("ONLY", "").split("|") if x]
cands = [c for c in json.load(open(sys.argv[1])) if not only or c["id"] in only]
bad = re.compile(r"sailor|soldier|armed forces|defen[cs]e|missile|warship|garrison|naval|navy|army|military", re.I)
dull = re.compile(r"\b(map|plan|logo|flag|icon|seal|coin|stamp|portrait|painting|drawing|sketch|inscription|location|emblem|interior|inside)\b|\.(svg|gif|ogg|pdf|webm|tiff?)$", re.I)


def get(url, binary=False):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bharat-atlas-reader/0.1"}), timeout=40) as r: b = r.read(8_000_000)
            time.sleep(1.5)
            if binary: return b
            j = json.loads(b)
            if "error" not in j: return j
            print("refused inside:", str(j["error"])[:140], flush=True); time.sleep(15)
        except urllib.error.HTTPError as e:
            w = e.headers.get("Retry-After") or "0"; print("again", e.code, w, flush=True)
            if e.code != 429: return None
            time.sleep(max(20, min(int(w) if w.isdigit() else 0, 90)))
        except Exception as e:  # noqa: BLE001
            print("again", type(e).__name__, flush=True); time.sleep(6)
    return None


def api(host, **q): return (get(f"https://{host}/w/api.php?" + urllib.parse.urlencode({"format": "json", "formatversion": 2, **q})) or {}).get("query", {}).get("pages", [])
def hand(): subprocess.run(["bash", "pipelines/common/handover.sh", str(out), f"try/{os.environ['NAME']}"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


ASK = dict(action="query", prop="imageinfo", iiprop="url|extmetadata", iiurlwidth=960)
for n, c in enumerate(cands):
    d, credit, names = out / c["id"], [], []
    d.mkdir(exist_ok=True)
    for p in api("en.wikipedia.org", action="query", prop="images|pageimages", piprop="name", imlimit=60, redirects=1, titles="|".join(c["wiki"])):
        if p.get("pageimage"): names.insert(0, "File:" + p["pageimage"].replace("_", " "))
        names += [i["title"] for i in p.get("images", [])]
    names = [x for x in dict.fromkeys(names) if not dull.search(x) and rules.name_ok(x) and not bad.search(x)][:8]
    names = c.get("files", []) + names
    pages = api("commons.wikimedia.org", titles="|".join(names), **ASK) if names else []
    pages.sort(key=lambda p: names.index(p["title"]) if p["title"] in names else 99)
    if len([p for p in pages if p.get("imageinfo")]) < 5:
        for s in c["commons"]: pages += sorted(api("commons.wikimedia.org", generator="search", gsrsearch=s, gsrnamespace=6, gsrlimit=8, **ASK), key=lambda p: p.get("index", 0))
    seen = set()
    for p in pages:
        if len(credit) >= 6 or not p.get("imageinfo") or p["title"] in seen: continue
        seen.add(p["title"]); i = p["imageinfo"][0]; m = i.get("extmetadata", {}); text = re.sub("<[^>]+>", " ", m.get("ImageDescription", {}).get("value", ""))
        if dull.search(p["title"]) or not rules.name_ok(p["title"]) or bad.search(p["title"] + text): continue
        b = get(i.get("thumburl") or i["url"], True)
        if not b: continue
        f = f"{len(credit):02d}.jpg"; (d / f).write_bytes(b)
        credit.append({"file": f, "title": p["title"], "licence": m.get("LicenseShortName", {}).get("value"), "by": re.sub("<[^>]+>", "", m.get("Artist", {}).get("value", "")).strip()[:80], "page": i.get("descriptionurl"), "text": text[:200]})
    (d / "pictures.json").write_text(json.dumps(credit, ensure_ascii=False, indent=0), "utf-8")
    print(c["id"], len(names), "names", len(pages), "pages", len(credit), "pictures", flush=True)
    if n % 4 == 3: hand()
hand()
