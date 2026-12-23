"""Raw facts for the sights: Wikidata (names, place), the first lines of the Wikipedia articles in English and Telugu (only read, never copied), and
author and licence of the picture on Wikimedia Commons. One request at a time."""
import html, json, re, time, urllib.parse, urllib.request
from pathlib import Path
OUT = Path("work/out"); D = Path("pipelines/travel"); AGENT = "bharat-atlas-travel/0.1"


def api(host, **q):
    q |= {"format": "json", "formatversion": "2"}      # few reads, one at a time; `maxlag` would wait for the query service, which reads do not touch
    for i in range(4):
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(f"https://{host}/w/api.php?" + urllib.parse.urlencode(q), headers={"User-Agent": AGENT}), timeout=60))
            time.sleep(1)
            if "error" not in r: return r
            print(host, r["error"].get("code"))
        except Exception as e:  # noqa: BLE001
            print(host, e)
        time.sleep(6)
    return {}


def parts(l, n): return [l[i:i + n] for i in range(0, len(l), n)]


ids = (D / "sights_ids.txt").read_text().split(); titles = [t for t in (D / "sights_titles.txt").read_text().split("\n") if t]
for p in parts(titles, 40):
    r = api("en.wikipedia.org", action="query", prop="pageprops", ppprop="wikibase_item", redirects="1", titles="|".join(p)).get("query", {})
    for x in r.get("pages", []):
        q = x.get("pageprops", {}).get("wikibase_item"); print(x.get("title"), q)
        if q and q not in ids: ids.append(q)
items = {}
for p in parts(ids, 40):
    for q, e in api("www.wikidata.org", action="wbgetentities", ids="|".join(p), props="labels|claims|sitelinks|descriptions", languages="en|te").get("entities", {}).items():
        c = e.get("claims", {}); v = lambda k: next((s["mainsnak"]["datavalue"]["value"] for s in c.get(k, []) if s.get("rank") != "deprecated" and s["mainsnak"].get("datavalue")), None)
        g = v("P625"); lab = lambda l: e.get("labels", {}).get(l, {}).get("value")
        items[q] = {"id": q, "en": lab("en"), "te": lab("te"), "about": e.get("descriptions", {}).get("en", {}).get("value"), "at": g and [round(g["longitude"], 5), round(g["latitude"], 5)], "image": v("P18"),
                    "enwiki": e.get("sitelinks", {}).get("enwiki", {}).get("title"), "tewiki": e.get("sitelinks", {}).get("tewiki", {}).get("title")}
for lang, n in (("en", 900), ("te", 500)):
    by = {i[f"{lang}wiki"]: i for i in items.values() if i.get(f"{lang}wiki")}
    for p in parts(list(by), 20):
        r = api(f"{lang}.wikipedia.org", action="query", prop="extracts|coordinates", exintro="1", explaintext="1", exlimit="20", colimit="max", titles="|".join(p)).get("query", {})
        for x in r.get("pages", []):
            i = by.get(x["title"])
            if i: i[f"{lang}_text"] = (x.get("extract") or "")[:n]; i["wiki_at"] = i.get("wiki_at") or (x.get("coordinates") and [round(x["coordinates"][0]["lon"], 5), round(x["coordinates"][0]["lat"], 5)])
strip = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()
def info(files):
    for p in parts(files, 40):
        r = api("commons.wikimedia.org", action="query", prop="imageinfo", iiprop="extmetadata|size|mime", titles="|".join("File:" + f for f in p)).get("query", {})
        back = {n["to"]: n["from"] for n in r.get("normalized", [])}
        for x in r.get("pages", []):
            ii = (x.get("imageinfo") or [None])[0]
            if ii: yield back.get(x["title"], x["title"]).removeprefix("File:"), {"author": strip(ii["extmetadata"].get("Artist", {}).get("value"))[:80], "licence": ii["extmetadata"].get("LicenseShortName", {}).get("value"),
                "licence_url": ii["extmetadata"].get("LicenseUrl", {}).get("value"), "size": [ii["width"], ii["height"]], "mime": ii["mime"], "text": strip(ii["extmetadata"].get("ImageDescription", {}).get("value"))[:120]}
got = dict(info([i["image"] for i in items.values() if i.get("image")]))
for i in items.values():
    if i.get("image") in got: i["picture"] = got[i["image"]]
print(len(items), "items", sum("picture" in i for i in items.values()), "with a picture")
(OUT / "sights-raw.json").write_text(json.dumps(list(items.values()), ensure_ascii=False, indent=0), "utf-8")
