"""Which places of each town have free pictures? Lists only titles, positions and licences (Wikimedia Commons) and pages (Wikipedia) around a point.
One request at a time with a pause. Everything passes the no-label filter.
python -m pipelines.landmarks.survey POINTS.json OUT      POINTS: [{id, name, at, r}]"""
import json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
from pipelines.common.no_label import NoLabel

rules = NoLabel(); bad = re.compile(r"sailor|soldier|armed forces|defen[cs]e|command\b|missile|warship|garrison|naval|navy", re.I)
points = json.load(open(sys.argv[1])); out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)


def api(host, **q):
    url = f"https://{host}/w/api.php?" + urllib.parse.urlencode({"format": "json", "formatversion": 2, "maxlag": 5, **q})
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bharat-atlas-reader/0.1"}), timeout=40) as r: b = json.loads(r.read())
            time.sleep(0.8); return b
        except urllib.error.HTTPError as e:
            print("again", e.code, flush=True); time.sleep(30 if e.code == 429 else 5)
        except Exception as e:  # noqa: BLE001
            print("again", type(e).__name__, flush=True); time.sleep(5)
    return {}


def files(pages):
    rows = []
    for p in sorted(pages, key=lambda p: p.get("index", 0)):
        i = (p.get("imageinfo") or [{}])[0]; m = i.get("extmetadata", {}); text = re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", m.get("ImageDescription", {}).get("value", "")))[:140]
        if not rules.name_ok(p["title"]) or bad.search(p["title"] + " " + text): continue
        c = (p.get("coordinates") or [{}])[0]
        rows.append({"f": p["title"][5:], "at": [c["lon"], c["lat"]] if "lon" in c else None, "text": text, "lic": m.get("LicenseShortName", {}).get("value"), "w": i.get("width"), "h": i.get("height")})
    return rows


INFO = dict(action="query", prop="imageinfo|coordinates", iiprop="size|extmetadata", iiextmetadatafilter="ImageDescription|LicenseShortName", colimit=50)
for n, p in enumerate(points):
    lon, lat = p["at"]; row = {"id": p["id"], "name": p["name"]}
    g = api("commons.wikimedia.org", generator="geosearch", ggscoord=f"{lat}|{lon}", ggsradius=p.get("r", 6000), ggslimit=50, ggsnamespace=6, **INFO)
    row["near"] = files(g.get("query", {}).get("pages", []))
    row["search"] = []
    for s in p.get("search") or [f'"{p["name"]}" temple', f'"{p["name"]}" andhra']:
        r = api("commons.wikimedia.org", generator="search", gsrsearch=f"{s} filetype:bitmap", gsrnamespace=6, gsrlimit=25, **INFO)
        row["search"] += [x for x in files(r.get("query", {}).get("pages", [])) if x["f"] not in {y["f"] for y in row["near"] + row["search"]}]
    w = api("en.wikipedia.org", action="query", list="geosearch", gscoord=f"{lat}|{lon}", gsradius=min(10000, p.get("r", 6000)), gslimit=60)
    row["wiki"] = [[x["title"], round(x["lon"], 5), round(x["lat"], 5)] for x in w.get("query", {}).get("geosearch", []) if rules.name_ok(x["title"]) and not bad.search(x["title"])]
    (out / f"{p['id'].replace(':', '-')}.json").write_text(json.dumps(row, ensure_ascii=False, indent=0), "utf-8")
    print(n, p["id"], len(row["near"]), len(row["search"]), len(row["wiki"]), flush=True)
