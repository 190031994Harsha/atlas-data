"""Telugu names of villages from Wikidata (labels, CC0), joined by code, or by the exact name in the same mandal.

    python -m pipelines.base.telugu_names fetch HAND            on a GitHub machine (workflow spare-3.yml): raw rows into the folder HAND
    python -m pipelines.base.telugu_names join HAND/wikidata.json    writes telugu_villages.json: id -> [name, source]
    python -m pipelines.base.telugu_names apply                 puts these names into out/units/villages and out/search

The code of a village in the Local Government Directory is its census code of 2011 (17,487 of 17,957 in the list of 2026-12-08; 469 have
no census code, 1 differs). Wikidata: P5578 = Indian census area code (2011), P12745 = LGD Village Code.
Nothing is transliterated. A label is refused if it does not sound like the English name (see sounds_like).
"""
from __future__ import annotations
import difflib, json, re, sys, time, urllib.error, urllib.parse, urllib.request
from collections import defaultdict
from pathlib import Path
from pipelines.base.fold import fold
from pipelines.common.no_label import NoLabel

AGENT = "bharat-atlas/0.1 (open map project)"
WIKIDATA, SPARQL = "https://www.wikidata.org/w/api.php", "https://query.wikidata.org/sparql"
ROOT = Path(__file__).resolve().parents[2]
DATA = Path(__file__).with_name("telugu_villages.json")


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


def fetch(hand: Path) -> None:
    hand.mkdir(exist_ok=True)
    dump = lambda name, x: ((hand / name).write_text(json.dumps(x, ensure_ascii=False, indent=0), encoding="utf-8"), print(name, len(x), flush=True))
    props = {w: [(p["id"], p.get("label"), p.get("description")) for p in ask(WIKIDATA, {"action": "wbsearchentities", "type": "property", "language": "en", "limit": 10, "format": "json", "search": w})["search"]]
             for w in ("Indian census area code", "Local Government Directory", "LGD")}
    dump("properties.json", props)
    use = {p[0]: p[1] for v in props.values() for p in v if p[1] in ("Indian census area code (2011)", "LGD Village Code")}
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


# ---- joining ---------------------------------------------------------------------------------------------------------------------------
def tidy_te(label: str) -> str | None:
    """The label without its bracket part; None if it is not a plain Telugu name of a village."""
    t = re.sub(r"\s*@\s*", " / ", re.sub(r"\s*\([^)]*\)", "", label).replace("\u200d", ""))
    t = re.sub(r",[^,]*మండలం$", "", t)
    t = re.sub(r"\s+", " ", t).strip(" -,/.")
    if not re.fullmatch(r"[\u0c00-\u0c63\u200c ./\-]+", t) or not re.search(r"[\u0c05-\u0c39]", t): return None      # digits, Latin letters, commas
    if re.search(r"(?:^|[ ./\-])[\u0c00-\u0c04\u0c3e-\u0c56]|[\u0c3e-\u0c4c]{2}", t): return None                    # broken spelling
    return None if re.search(r"మండలం|జిల్లా|నియోజకవర్గం|పురపాలక|నగరపాలక", t) else t


def plain(name: str) -> str:
    """Light folding for the exact join: spaces, punctuation, case and suffixes like (m). No change of letters."""
    return re.sub(r"[^a-z0-9]+", "", re.sub(r"\((?:ct|og|r|u|m|nm|part)\)", " ", name.lower()))


# Words that tell two villages apart and are translated, not spelled: they must stand on both sides.
SIDES = [("east", r"\beast|\bturpu\b", r"తూర్పు"), ("west", r"\bwest|\bpadamara\b", r"పశ్చిమ|పడమర(?![\u0c00-\u0c7f])"), ("north", r"\bnorth", r"ఉత్తరం?"), ("south", r"\bsouth", r"దక్షి[ణన]ం?"),
         ("rural", r"\brural\b", r"గ్రామీణ|రూరల్"), ("urban", r"\burban\b", r"అర్బన్|పట్టణ")]
PIECE = re.compile(r"\bbit\b|\bpart\b|\d|\b(?:i{1,3}|iv|vi{0,3}|ix)\b(?!\.)", re.I)      # "Bit - II": Telugu labels without the number would say too little


LETTER = {t: e for e, ts in {"a": "ఏ", "b": "బి బీ", "c": "సి సీ", "d": "డి డీ", "e": "ఇ ఈ", "f": "ఎఫ్", "g": "జి జీ", "h": "హెచ్", "i": "ఐ", "j": "జె జే", "k": "కె కే", "l": "ఎల్", "m": "ఎం ఎమ్", "n": "ఎన్",
          "o": "ఓ", "p": "పి పీ", "r": "ఆర్", "s": "ఎస్", "t": "టి టీ", "u": "యు యూ", "v": "వి వీ", "w": "డబ్ల్యు డబ్ల్యూ", "y": "వై", "z": "జెడ్ జడ్"}.items() for t in ts.split()}
# The kind of place at the end of a name must be the same on both sides.
ENDS = [(r"pall?[ei]|pally", r"పల్లె|పల్లి|పళ్ళి|పళ్లి|పళ్లె|పళ్ళె"), (r"palem|palyam", r"పాలెం|పాళెం|పాళ్యం|పాలేం"), (r"peta?", r"పేట|పేట్|పెట|పెట్ట"), (r"puram?", r"పురం|పూర్|పురము"), (r"valasa", r"వలస"), (r"gudem", r"గూడెం"), (r"guda", r"గూడ|గుడ"),
        (r"padu", r"పాడు"), (r"gunta", r"గుంట"), (r"kunta", r"కుంట"), (r"khand?ri[kg]a", r"[ఖక]ండ్రి[కగ]"), (r"agraharam", r"అగ్రహారం"), (r"puttu", r"పుట్టు"), (r"konda", r"కొండ"), (r"gedda", r"గెడ్డ|గడ్డ"), (r"banda", r"బండ"), (r"vada", r"వాడ"), (r"gudaba", r"గుడబ|గూడబ")]


def initials(name: str) -> tuple[str, str]:
    """"K.G.Madugula" -> ("kg", "Madugula"), the same for Telugu letter names."""
    got = ""
    while m := re.match(r"\s*([^\s.]+)(?:\s*\.\s*|\s+)(?=\S)", name):
        letter = m[1].lower() if re.fullmatch("[A-Za-z]", m[1]) else LETTER.get(m[1])
        if not letter: break
        got, name = got + letter, name[m.end():]
    return got, name


def same_end(en: str, te: str) -> bool:
    for e, t in ENDS:
        if re.search(rf"(?:{e})$", en.strip(), re.I): return bool(re.search(rf"(?:{t})$", te.strip()))
    return not any(re.search(rf"(?:{t})$", te.strip()) for _, t in ENDS[:3])


def sound(name: str) -> str:
    """The sound key, with a few habits of English spelling of Telugu names undone: tch, ow, rao, vo."""
    n = re.sub(r"tch", "ch", name, flags=re.I)
    n = re.sub(r"ow(?=[^aeiou]|$)", "ou", re.sub(r"rao(?=[^aeiou]|$)", "ravu", n, flags=re.I), flags=re.I)
    return re.sub(r"^v(?=o)", "", fold(n)).replace(" ", "")


def bones(name: str) -> str:
    """Consonants of the sound key; the nasal before a consonant is written m or n."""
    return re.sub(r"[aeiou]", "", sound(name)).replace("m", "n")


def other_vowel(en: str, te: str) -> bool:
    """True if one vowel stands for another ("Galagonda", గొలగొండ). Missing vowels, e for i, ai for e and "kri" for క్రు are only spelling."""
    a, b = sound(en), sound(te)
    for op, i, j, p, q in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        x, y = a[i:j], b[p:q]
        if op == "replace" and re.fullmatch("[aeiou]", x) and re.fullmatch("[aeiou]", y) and {x, y} != {"e", "i"} and not (x + y == "iu" and a[i - 1:i] == "r"): return True
    return False


def other_t(en: str, te: str) -> bool:
    """True if an English "th" (always త or థ) stands where the Telugu has ట or ఠ ("Kothuru", కొటూరు)."""
    a = re.findall(r"t+h|t+(?!c)", re.sub(r"tch|ts", "c", en, flags=re.I), re.I)
    b = re.findall(r"[తథటఠ](?:్[తథటఠ])?", te)
    return len(a) == len(b) and any("h" in x.lower() and y[0] in "టఠ" for x, y in zip(a, b))


def sounds_like(en: str, te: str) -> float:
    """0 to 1: how well the Telugu spells the English name. The better of the whole name and the name without the part in brackets or before the stroke."""
    (first, en), (second, te) = initials(en), initials(te)
    if first != second or PIECE.search(en): return 0.0
    for _, e, t in SIDES:
        if bool(re.search(e, en, re.I)) != bool(re.search(t, te)): return 0.0
        en, te = re.sub(e, " ", en, flags=re.I), re.sub(t, " ", te)
    best = 0.0
    for x in {en, re.sub(r"\s*[(\[].*", "", en), re.sub(r"\s*[(\[].*", "", en.split("/")[0])}:
        ratio = lambda a, b: difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
        a, b = sound(x), sound(te)
        if a and b and same_end(x, te) and not other_vowel(x, te) and not other_t(x, te) and ratio(a, b) >= 0.7: best = max(best, ratio(bones(x), bones(te)))
    return best


def load() -> dict[str, tuple[Path, dict]]:
    return {u["id"]: (f, u) for f in sorted((ROOT / "out/units/villages").glob("*.json")) for u in json.loads(f.read_text(encoding="utf-8"))["units"]}


LIMIT = 1.0      # all consonants the same. Between 0.9 and 1 every seventh label was another word (74 read on 2026-12-23), so the whole class is left out.


def choose(units: list[dict], mandal: dict[str, str], rows: list[list[str]], limit: float = LIMIT) -> tuple[dict[str, list[str]], dict[str, list]]:
    """units without Telugu, English names of mandals, rows [property, code, item, te, en, mandal] -> names, and what was refused and why."""
    rules, by_code, by_name, here = NoLabel(), defaultdict(dict), defaultdict(dict), defaultdict(list)
    for prop, code, item, te, en, m in rows:
        by_code[code].setdefault(item, (te, prop))
        if en and m: by_name[plain(m), plain(en)].setdefault(item, te)
    for u in units: here[plain(mandal[u["parent"]]), plain(u["name"]["en"])].append(u["id"])
    good, bad = {}, defaultdict(list)
    for u in units:
        if "te" in u["name"]: continue
        key = plain(mandal[u["parent"]]), plain(u["name"]["en"])
        found, way = by_code.get(u["id"][2:], {}), "code"
        if not found: found, way = {i: (te, "name") for i, te in by_name.get(key, {}).items()}, "name"
        if not found: bad["not in the source"].append(u["id"]); continue
        if len(found) > 1 or (way == "name" and len(here[key]) > 1): bad["not unique"].append(u["id"]); continue
        (item, (label, prop)), = found.items()
        te = tidy_te(label)
        if not te: bad["no plain Telugu name"].append([u["id"], u["name"]["en"], label])
        elif not (rules.name_ok(te, place="village") and rules.name_ok(u["name"]["en"], place="village")): bad["rules"].append(u["id"])
        elif sounds_like(u["name"]["en"], te) < limit: bad["does not sound like it"].append([u["id"], u["name"]["en"], te])
        else: good[u["id"]] = [te, f"wikidata:{item} {prop}"]
    # two villages of a mandal with different English names must not get the same Telugu name ("Kodur (East)", "Kodur (West)")
    same = defaultdict(list)
    for u in units: same[u["parent"], good.get(u["id"], [u["name"].get("te")])[0]].append(u)
    for (_, te), us in same.items():
        if te and len({plain(u["name"]["en"]) for u in us}) > 1:
            for u in us:
                if good.pop(u["id"], None): bad["same as a neighbour"].append([u["id"], u["name"]["en"], te])
    return good, bad


def join(raw: Path) -> None:
    old = json.loads(DATA.read_text(encoding="utf-8"))["names"] if DATA.exists() else {}
    units = [u for _, u in load().values()]
    for u in units:
        if u["id"] in old: u["name"].pop("te", None)      # filled by an earlier run
    mandal = {m["id"]: m["name"]["en"] for m in json.loads((ROOT / "out/units/mandals.json").read_text(encoding="utf-8"))["units"]}
    good, bad = choose(units, mandal, json.loads(raw.read_text(encoding="utf-8")))
    head = {"about": "Telugu names of villages: id -> [name, source]. Labels of Wikidata, CC0. The last word of the source is the way of joining: P5578 census code 2011, P12745 LGD code, name = same name in the same mandal.",
            "retrieved": "2026-12-23"}
    lines = ",\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in sorted(good.items()))
    DATA.write_text(json.dumps(head, ensure_ascii=False)[:-1] + ', "names": {\n' + lines + "\n}}\n", encoding="utf-8")
    print("filled", len(good), {k: len(v) for k, v in bad.items()})


# ---- applying --------------------------------------------------------------------------------------------------------------------------
def names() -> dict[str, str]:
    """For units.py: id -> Telugu name, only used where the directory and OpenStreetMap have none."""
    return {k: v[0] for k, v in json.loads(DATA.read_text(encoding="utf-8"))["names"].items()}


def word_lists() -> dict[str, set[str]]:
    """WEAK and COMMON of search_index.py, read from its text: that file is a script and cannot be imported."""
    src = Path(__file__).with_name("search_index.py").read_text(encoding="utf-8")
    space = {"fold": fold}
    for name in ("WEAK", "COMMON"): exec(re.search(rf"^{name} = .*$", src, re.M)[0], space)      # our own file
    return {k: space[k] for k in ("WEAK", "COMMON")}


LISTS = word_lists()


def shard_keys(row: list) -> set[str]:
    """The search files in which a row stands: the same rule as in search_index.py."""
    keys = set()
    for name in row[1:3]:
        words = fold(name).split()
        keys |= {w[:2] for i, w in enumerate(words[:4]) if len(w) >= 2 and (i == 0 or w not in LISTS["COMMON"]) and (w not in LISTS["WEAK"] or len(words) == 1)}
    return keys


def apply() -> None:
    te, L = names(), load()
    files: dict[Path, dict] = {f: json.loads(f.read_text(encoding="utf-8")) for f in {f for f, _ in L.values()}}
    write = lambda f, x: f.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    n, now = 0, {}
    for f, d in files.items():
        for u in d["units"]:
            if u["id"] in te and "te" not in u["name"]: u["name"]["te"] = te[u["id"]]; n += 1
            now[u["id"]] = u["name"].get("te", "")
        write(f, d)
    search, changed, shards = ROOT / "out/search", {}, {}
    for f in sorted((search / "id").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for r in d["rows"]:
            if r[0] in now and r[2] != now[r[0]]: r[2] = now[r[0]]; changed[r[0]] = r
        d["rows"].sort(); write(f, d)
    for f in search.glob("??.json"): shards[f.stem] = [r for r in json.loads(f.read_text(encoding="utf-8"))["rows"] if r[0] not in changed]
    for r in changed.values():
        for k in shard_keys(r): shards.setdefault(k, []).append(r)
    for k, rows in shards.items(): write(search / f"{k}.json", {"rows": sorted(rows, key=lambda x: (x[5], x[1]))})
    print("villages named", n, "| rows changed", len(changed), "| search files", len(shards), "| villages without Telugu", sum(not t for t in now.values()))


if __name__ == "__main__":
    if sys.argv[1] == "fetch": fetch(Path(sys.argv[2]))
    if sys.argv[1] == "join": join(Path(sys.argv[2]))
    if sys.argv[1] == "apply": apply()
