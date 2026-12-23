"""Sights candidates: Wikidata items in Andhra Pradesh that have coordinates and a picture. One query at a time."""
import json, time, urllib.parse, urllib.request
from pathlib import Path
OUT = Path("work/out"); AGENT = "bharat-atlas-travel/0.1"
Q = """SELECT ?i ?c ?img ?en ?te ?links ?wen ?wte (GROUP_CONCAT(DISTINCT ?tl;separator="|") AS ?types) WHERE {
 ?i wdt:P131* wd:Q1159 ; wdt:P625 ?c ; wdt:P18 ?img ; wikibase:sitelinks ?links .
 OPTIONAL { ?i rdfs:label ?en FILTER(LANG(?en)="en") } OPTIONAL { ?i rdfs:label ?te FILTER(LANG(?te)="te") }
 OPTIONAL { ?i wdt:P31 ?t . ?t rdfs:label ?tl FILTER(LANG(?tl)="en") }
 OPTIONAL { ?wen schema:about ?i ; schema:isPartOf <https://en.wikipedia.org/> }
 OPTIONAL { ?wte schema:about ?i ; schema:isPartOf <https://te.wikipedia.org/> }
} GROUP BY ?i ?c ?img ?en ?te ?links ?wen ?wte"""
for attempt in range(4):
    try:
        req = urllib.request.Request("https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": Q, "format": "json"}), headers={"User-Agent": AGENT})
        body = urllib.request.urlopen(req, timeout=90).read(); break
    except Exception as e:  # noqa: BLE001
        print("try", attempt, e); time.sleep(20)
rows = [{k: v["value"] for k, v in r.items()} for r in json.loads(body)["results"]["bindings"]]
print(len(rows), "items")
(OUT / "wikidata.json").write_text(json.dumps(rows, ensure_ascii=False), "utf-8")
