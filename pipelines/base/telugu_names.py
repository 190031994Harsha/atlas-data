"""Telugu names of villages from Wikidata (CC0) and the titles of Telugu Wikipedia, joined by census code or exact name in the same mandal.

    python -m pipelines.base.telugu_names fetch HAND            on a GitHub machine (workflow spare-3.yml): raw rows into the folder HAND
"""
from __future__ import annotations
import json, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

AGENT = "bharat-atlas/0.1 (open map project)"
TEWIKI, WIKIDATA, SPARQL = "https://te.wikipedia.org/w/api.php", "https://www.wikidata.org/w/api.php", "https://query.wikidata.org/sparql"


# ---- fetching (GitHub machine) ---------------------------------------------------------------------------------------------------------
def ask(url: str, data: dict, pause: float = 1.0) -> dict:
    """One request at a time; waits and tries again when the server is busy."""
    for n in range(6):
        time.sleep(pause)
        try:
            req = urllib.request.Request(url, urllib.parse.urlencode(data).encode(), {"User-Agent": AGENT, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=90) as r: j = json.load(r)
            if "error" not in j: return j
            print("  answer:", str(j["error"])[:200], flush=True)
        except urllib.error.HTTPError as e:
            print("  HTTP", e.code, e.read()[:200], flush=True)
            time.sleep(min(120, int(e.headers.get("Retry-After") or 0) if str(e.headers.get("Retry-After") or "0").isdigit() else 0))
        except (OSError, ValueError) as e: print("  ", type(e).__name__, str(e)[:120], flush=True)
        time.sleep(5 * 2 ** n)
    raise RuntimeError("no answer after six tries")


def pages(data: dict):
    """All parts of a long MediaWiki answer."""
    more: dict = {}
    while True:
        j = ask(TEWIKI, {"format": "json", "formatversion": 2, "maxlag": 5, **data, **more})
        yield j.get("query", {})
        if "continue" not in j: return
        more = j["continue"]


def fetch(hand: Path) -> None:
    hand.mkdir(exist_ok=True)
    dump = lambda name, x: ((hand / name).write_text(json.dumps(x, ensure_ascii=False, indent=0), encoding="utf-8"), print(name, len(x), flush=True))
    props = {w: [(p["id"], p.get("label"), p.get("description")) for p in ask(WIKIDATA, {"action": "wbsearchentities", "type": "property", "language": "en", "limit": 10, "format": "json", "search": w})["search"]]
             for w in ("Indian census area code", "Local Government Directory", "LGD")}
    dump("properties.json", props)
    use = {p[0]: p[1] for v in props.values() for p in v if re.search(r"census area code \(2011\)|local government directory|\bLGD\b", p[1] or "", re.I)}
    print("properties used:", use, flush=True)
    rows = []
    for prop in use:
        # six-digit census codes of undivided Andhra Pradesh begin with 56 to 59; LGD village codes likewise, newer ones with 6 and 9
        for head in ["56", "57", "580", "581", "582", "583", "584", "585", "586", "587", "588", "589", "59", "6", "9"]:
            q = f'''SELECT ?i ?c ?te ?en ?m WHERE {{ ?i wdt:{prop} ?c . FILTER(STRSTARTS(STR(?c), "{head}") && STRLEN(STR(?c)) = 6) ?i rdfs:label ?te . FILTER(LANG(?te) = "te")
                OPTIONAL {{ ?i rdfs:label ?en . FILTER(LANG(?en) = "en") }} OPTIONAL {{ ?i wdt:P131 ?p . ?p rdfs:label ?m . FILTER(LANG(?m) = "en") }} }}'''
            try: got = ask(SPARQL, {"query": q, "format": "json"}, 3)["results"]["bindings"]
            except RuntimeError as e: print(prop, head, "FAILED", e, flush=True); continue
            rows += [[prop, b["c"]["value"], b["i"]["value"].rsplit("/", 1)[1], b["te"]["value"], b.get("en", {}).get("value", ""), b.get("m", {}).get("value", "")] for b in got]
            print(prop, head, len(got), flush=True)
    dump("wikidata.json", rows)
    cats = sorted({p["title"] for q in pages({"action": "query", "list": "search", "srnamespace": 14, "srlimit": 500, "srprop": "", "srsearch": "intitle:గ్రామాలు"}) for p in q.get("search", [])})
    dump("categories.json", cats)
    inside: dict[str, list[str]] = {}
    for n, c in enumerate(c for c in cats if "మండల" in c):
        for q in pages({"action": "query", "list": "categorymembers", "cmtitle": c, "cmnamespace": 0, "cmlimit": 500, "cmprop": "title"}):
            for p in q.get("categorymembers", []): inside.setdefault(p["title"], []).append(c)
        if n % 100 == 0: print("category", n, len(inside), "pages", flush=True)
    titles, out = sorted(inside), []
    for k in range(0, len(titles), 50):
        got: dict = {}
        for q in pages({"action": "query", "titles": "|".join(titles[k:k + 50]), "prop": "revisions|pageprops|langlinks", "rvprop": "content", "rvslots": "main", "ppprop": "wikibase_item", "lllang": "en", "lllimit": 500}):
            for p in q.get("pages", []):
                g = got.setdefault(p["title"], {"title": p["title"], "in": inside.get(p["title"], [])})
                if "langlinks" in p: g["en"] = p["langlinks"][0]["title"]
                if "pageprops" in p: g["item"] = p["pageprops"].get("wikibase_item")
                if "revisions" in p:
                    t = p["revisions"][0]["slots"]["main"]["content"]
                    g["codes"] = sorted(set(re.findall(r"(?:లొకేషన్|లోకేషన్|జనగణన)[^\d\n]{0,40}కోడ్[^\d\n]{0,25}(\d{6})\b", t)))
                    g["box"] = re.findall(r"^\s*\|\s*((?:native_name|name|mandal\w*|subdivision_name\d?|settlement_type|english_name|latin_name)\s*=[^\n]{1,120})", t, re.M)[:12]
                    m = re.search(r"'''", t)
                    g["start"] = t[m.start():m.start() + 350] if m else ""
        out += got.values()
        if k % 1000 == 0: print("pages", k, "of", len(titles), "with code", sum(bool(g.get("codes")) for g in out), flush=True)
    dump("pages.json", out)


if __name__ == "__main__":
    if sys.argv[1] == "fetch": fetch(Path(sys.argv[2]))
