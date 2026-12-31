"""Telugu names into an OpenStreetMap extract, so that they stand in the tile files.

    python -m pipelines.base.osm_telugu IN.osm.pbf OUT.osm.pbf [SAMPLE.tsv]

IN is the cleaned extract (osm.sh). Every named object without `name:te` is looked at; four ways, nothing else:
  units  a settlement, station or stop that has the name AND the position of a town, mandal or village of out/units, or the Wikidata id of one
  osm    the same object elsewhere in OpenStreetMap has a Telugu name (pieces of one road, two points of one station)
  table  names_te.json beside this file, if it exists: {"<exact English name>|<kind>": "<Telugu>", "n123" or "w123" or "r123": "<Telugu>"};
         kind = road, stop, rail, place, water, poi, or a kind of places.py. A value may be [Telugu, source]; without a source it counts as made by us
  rule   generic words only (osm_telugu.psv: "Bus Stand"), or generic words beside a settlement with a known Telugu name ("Guntur - Chirala Road")
Names made by `rule`, and by `table` without source, carry the tag `name:te:by=rule`. Names of persons, brands and unknown words get nothing.
Outside Andhra Pradesh no name is composed: only `osm`, `table` and whole generic names.

For other builders: `t = Telugu(); t.learn("ap.osm.pbf"); t.te_for("Tenali Bus Station", "bus", 80.64, 16.24)` -> (text, how) or None,
or the function te_for(name, kind, lon, lat), which knows out/units only.
"""
from __future__ import annotations
import difflib, json, math, re, sys, unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import NamedTuple
import osmium, osmium.filter
import shapely
from shapely.geometry import shape
from pipelines.base.fold import fold
from pipelines.base.telugu_names import bones
from pipelines.common.no_label import NoLabel

HERE, ROOT = Path(__file__).parent, Path(__file__).resolve().parents[2]
TELUGU = re.compile(r"[\u0c00-\u0c7f]")
LATIN = re.compile(r"[A-Za-z]")
ALL_TELUGU = re.compile(r"[\u0c00-\u0c7f\u200c\u200d\s.,()\-–/0-9]+")
SETTLED = {"city": "town", "town": "town", "village": "village", "suburb": "small", "neighbourhood": "small", "quarter": "small", "hamlet": "small", "isolated_dwelling": "small", "locality": "small"}
# How far away a thing may stand and still be named after a settlement, in degrees (0.01 = 1.1 km).
REACH = {"road": {"town": 2.0, "mandal": 1.0, "village": 0.3, "small": 0.12}, "rail": {"town": 2.0, "mandal": 0.3, "village": 0.12, "small": 0.05},
         "stop": {"town": 0.3, "mandal": 0.2, "village": 0.08, "small": 0.04}, "poi": {"town": 0.25, "mandal": 0.2, "village": 0.06, "small": 0.03}}
AT_IT = {"town": 0.05, "mandal": 0.0, "village": 0.045, "small": 0.03}      # the thing is called exactly like the settlement
ORDINAL = {w: str(i) for i, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth".split(), 1)}
STREETS = {"street": "వీధి", "lane": "లైన్", "line": "లైన్", "cross": "క్రాస్", "cross road": "క్రాస్ రోడ్డు", "cross street": "క్రాస్ వీధి", "main road": "మెయిన్ రోడ్డు", "road": "రోడ్డు"}
WORDS = {"rd": "road", "raod": "road", "govt": "government", "gov": "government", "govenment": "government", "goverment": "government", "jn": "junction", "jnc": "junction", "juction": "junction", "junc": "junction",
         "center": "centre", "theater": "theatre", "stn": "station", "rly": "railway", "railyway": "railway", "apsrtc": "rtc", "tsrtc": "rtc", "busstop": "bus stop", "busstand": "bus stand", "bustand": "bus stand", "bustop": "bus stop",
         "swami": "swamy", "jr": "junior", "zphs": "zp high school", "mpps": "mpp school", "mpups": "mpup school", "zpph": "zp high school", "ghs": "government high school", "stores": "store", "shops": "shop", "harbor": "harbour", "harbar": "harbour",
         "bazaar": "bazar", "bajar": "bazar", "venkateshwara": "venkateswara", "highschool": "high school", "expwy": "expressway", "muncipal": "municipal", "anganavadi": "anganwadi", "anganwady": "anganwadi", "crossroads": "cross roads",
         "crossroad": "cross road", "tollgate": "toll gate", "checkpost": "check post", "zph": "zp high", "raithu": "rythu", "raitu": "rythu", "bipass": "bypass", "bpass": "bypass", "phc": "primary health centre", "supermarket": "super market", "parlor": "parlour"}
PHRASES = [(r"\bfly over\b", "flyover"), (r"\b(?:zilla|zila|jilla) (?:parishad|praja parishad)\b", "zp"), (r"\bzp high school(?: school)+\b", "zp high school"), (r"\bjunior college college\b", "junior college"),
           (r"\bmandal praja parishad\b", "mandal parishad"), (r"\bby pass\b", "bypass"), (r"\bunder pass\b", "underpass")]
OLD_NH = re.compile(r"^(.+?)\s*(?:-|\()\s*old nh[- ]?(\d+[a-z]?)(?: road)?\s*\)?$", re.I)
NOT_A_PLACE = {fold(w).replace(" ", "") for w in "main old new sri shri road temple church school market center centre park lake river canal bus auto city town rural urban high ring port beach station college hospital east west north south "
               "rama krishna lakshmi sai durga siva shiva ganesh gandhi nehru raja rani devi surya vijaya balaji narayana srinivasa venkateswara hanuman saraswathi gayatri sita ravi indira rajiv ambedkar kota pata kotha pedda chinna gopal nagar palem palli colony centre junction mandal gate bridge town area sector ghat fort dam port mandir".split()}


class Known(NamedTuple):
    lon: float
    lat: float
    te: str
    tier: str
    unit: bool                                   # from out/units (True) or from a place in OpenStreetMap
    box: tuple | None = None
    reach: float | None = None


def key(name: str) -> str:
    """The sound key of the app without blanks; the English endings -palli/-palle and -pet/-peta are the same."""
    return re.sub(r"pal[ei]$", "pali", re.sub(r"pet$", "peta", fold(name).replace(" ", "")))
def stem(k: str) -> str: return re.sub(r"[aeiou]+$", "", k)


def tidy(name: str) -> str:
    """Small letters, usual short forms written out, only '-' and ',' left as signs."""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode() if not re.search("[–—’&]", name) else unicodedata.normalize("NFKD", re.sub("[–—]", "-", name.replace("’", "'"))).encode("ascii", "ignore").decode()
    s = re.sub(r"\s*[&+]\s*", " and ", s.lower())
    s = re.sub(r"[^a-z0-9',\-/]+", " ", s.replace("/", " - "))
    s = re.sub(r"\b(\d+) (st|nd|rd|th)\b", r"\1\2", s)
    s = re.sub(r"\s*([,\-])[\s,\-]*", r" \1 ", s)
    s = re.sub(r"\b([a-z])((?: [a-z]\b)+)", lambda m: (m[1] + m[2].replace(" ", "")) if m[0] != "x" else m[0], s)       # "Z P", "B. C."
    s = " ".join(WORDS.get(w, w) for w in s.split())
    for a, b in PHRASES: s = re.sub(a, b, s)
    return s.strip(" -,")


class Glossary:
    def __init__(self, path: Path = HERE / "osm_telugu.psv"):
        self.rows: dict[str, list[tuple[str, str, frozenset]]] = defaultdict(list)
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip() or line.startswith("#"): continue
            en, te, use, kinds = line.split("|")
            assert use in ("a", "p", "ap") and TELUGU.search(te) and not LATIN.search(te), f"{path.name}:{n}"
            for e in en.split(";"): self.rows[tidy(e)].append((te, use, frozenset(kinds.split())))

    def get(self, phrase: str, use: str, groups: set[str]) -> str | None:
        fit = [(bool(k), te) for te, u, k in self.rows.get(phrase, ()) if use in u and (not k or k & groups)]
        return max(fit, key=lambda x: x[0])[1] if fit else None


GROUPS = {"road": {"road"}, "stop": {"stop"}, "bus": {"stop"}, "rail": {"rail"}, "place": {"place"}, "water": {"water"}, "health": {"poi", "health"}}


def kind_of(tags: dict[str, str]) -> str:
    """The group of an object of OpenStreetMap: road, stop, rail, place, water, health or poi."""
    if "place" in tags: return "place"
    if "highway" in tags: return "stop" if tags["highway"] in ("bus_stop", "platform") else "road"
    if "railway" in tags: return "rail"
    if tags.get("amenity") == "bus_station" or "public_transport" in tags: return "stop"
    if "healthcare" in tags or tags.get("amenity") in ("hospital", "clinic", "doctors", "health_post"): return "health"
    if "waterway" in tags or tags.get("natural") in ("water", "spring") or tags.get("landuse") == "reservoir": return "water"
    if tags.get("man_made") == "bridge": return "road"
    if tags.get("boundary") == "administrative" or tags.get("landuse") == "residential": return "place"
    return "poi"


def english(tags: dict[str, str]) -> list[str]:
    return list(dict.fromkeys(re.sub(r"\s+", " ", tags[k]).strip() for k in ("name:en", "name") if LATIN.search(tags.get(k, "")) and not TELUGU.search(tags[k])))


def alike(en: str, te: str) -> bool:
    """The Telugu spells this English name at least roughly; a wrong Telugu name of one piece must not spread to the others."""
    return difflib.SequenceMatcher(None, bones(en), bones(te), autojunk=False).ratio() >= 0.75


def trusted(en: str, te: str) -> bool:
    """A few Telugu names in the lists and in OpenStreetMap belong to another village, or have a part more or less than the English name. They do not spread.
    All consonants must be the same: of 868 pairs with other consonants (read in part on 2026-12-31) about half were another word."""
    en = re.sub(r"\([^)]*\)", "", en)
    return bool(bones(en)) and bones(en) == bones(te) and bool(re.match(r"\s*\w{1,2}\s*[. ]", en)) == bool(re.match(r"\s*[\u0c00-\u0c7f]{1,5}\s*\.", te))


class Telugu:
    def __init__(self, units: Path = ROOT / "out/units", table: Path = HERE / "names_te.json"):
        self.words, self.rules = Glossary(), NoLabel()
        self.known: dict[str, list[Known]] = defaultdict(list)
        self.stems: dict[str, list[Known]] = defaultdict(list)          # towns only: "Nandyala" and "Nandyal"
        self.doubtful: list[tuple[str, str]] = []
        self.by_wikidata: dict[str, tuple[str, str]] = {}
        self.same: dict[tuple[str, str], list[tuple[float, float, str]]] = defaultdict(list)
        self.table = json.loads(table.read_text(encoding="utf-8")) if table.exists() else {}
        read = lambda p: json.loads(p.read_text(encoding="utf-8"))
        for u in read(units / "towns.json")["units"]: self._add(u, "town")
        for u in read(units / "mandals.json")["units"]:
            if "outline" not in u: self._add(u, "mandal")
        village = {}
        for f in sorted((units / "villages").glob("*.json")):
            for u in read(f)["units"]:
                village[u["id"]] = u
                if not u.get("approximate"): self._add(u, "village")
        more = HERE / "telugu_villages.json"
        for i, (te, source) in (read(more)["names"] if more.exists() else {}).items():
            if (q := re.search(r"\bQ\d+", source)) and i in village: self.by_wikidata[q[0]] = (village[i]["name"]["en"], te)
        for line in (HERE / "osm_telugu_places.psv").read_text(encoding="utf-8").splitlines():
            if not line or line.startswith("#"): continue
            en, te, lon, lat, reach = line.split("|")
            for e in en.split(";"): self.known[key(e)].insert(0, Known(float(lon), float(lat), te, "town", True, None, float(reach)))
        g = read(units / "ap.geojson")
        self.state = shapely.union_all([shape(f["geometry"]) for f in g.get("features", [g])])
        shapely.prepare(self.state)

    def _add(self, u: dict, tier: str) -> None:
        te = u["name"].get("te")
        if not te: return
        k = Known(*u["centre"], te, tier, True, tuple(u["bbox"]) if tier == "mandal" else None, max(0.015, 1.3 * math.sqrt(u["area_km2"] / math.pi) / 111) if tier == "village" and "area_km2" in u else None)
        for en in re.split(r"\s*/\s*", u["name"]["en"]):                                # "Orupalle / Turimerla": each name with its own Telugu
            fit = [t for t in re.split(r"\s*/\s*", te) if tier != "village" or trusted(en, t)]
            if not fit: self.doubtful.append((en, te))
            elif key(en):
                self.known[key(en)].append(k._replace(te=fit[0]))
                if tier == "town": self.stems[stem(key(en))].append(k)

    # ---- what OpenStreetMap itself knows ----
    def learn(self, path: str | Path) -> dict[tuple[str, int], tuple[float, float]]:
        """Reads the Telugu names of the extract. Gives the position of every named object back."""
        where: dict[tuple[str, int], tuple[float, float]] = {}
        for o in osmium.FileProcessor(str(path), osmium.osm.NODE | osmium.osm.WAY).with_locations().with_filter(osmium.filter.KeyFilter("name", "name:en", "name:te")):
            if o.is_node(): at = (o.lon, o.lat)
            else:
                pts = [n for n in o.nodes if n.location.valid()]
                if not pts: continue
                at = (pts[len(pts) // 2].lon, pts[len(pts) // 2].lat)
            where[o.type_str(), o.id] = at
            t = {x.k: x.v for x in o.tags}
            te = t.get("name:te") or (t.get("name", "") if ALL_TELUGU.fullmatch(t.get("name", "")) else "")
            te = re.sub(r"\s+", " ", te).strip()
            if not TELUGU.search(te) or not ALL_TELUGU.fullmatch(te) or t.get("name:te:by") == "rule": continue
            group = kind_of(t)
            for en in english(t):
                if not alike(en, te): continue
                if group in ("road", "rail", "water"): self.same[group, key(en)].append((*at, te))
                if o.is_node() and t.get("place") in SETTLED and not re.search(r"[;/(,\d]", te) and trusted(en, te) and self.rules.name_ok(te, place=t["place"]):
                    self.known[key(en)].append(Known(*at, te, SETTLED[t["place"]], False))
        return where

    # ---- settlements ----
    def settlement(self, name: str, at: tuple[float, float]) -> str | None:
        """The thing is the settlement: same name and same place, as in the app (telugu.ts)."""
        k, best = key(name), []
        if not k: return None
        far = lambda c: max(abs(c.lon - at[0]), abs(c.lat - at[1]))
        for c in self.stems.get(stem(k), ()):
            if far(c) < AT_IT["town"]: best.append((0, far(c), c))
        for c in self.known.get(k, ()):
            if c.tier == "mandal": ok = c.box[0] < at[0] < c.box[2] and c.box[1] < at[1] < c.box[3]
            else: ok = far(c) < (c.reach if c.reach and c.tier == "village" else AT_IT[c.tier])
            if ok: best.append(({"town": 0, "village": 1, "small": 2, "mandal": 3}[c.tier], far(c), c))
        return min(best, key=lambda x: x[:2])[2].te if best else None

    def beside(self, name: str, at: tuple[float, float], group: str, only_towns: bool = False) -> str | None:
        """The Telugu name of the settlement of this name that a road, a school or a shop near it is named after."""
        k = key(name)
        if len(k) < 3 or k in NOT_A_PLACE: return None
        reach = REACH.get(group, REACH["poi"])
        got = []
        for c in {*self.known.get(k, ()), *self.stems.get(stem(k), ())}:
            if only_towns and c.tier not in ("town", "mandal"): continue
            if len(k) < 4 and c.tier not in ("town", "mandal"): continue
            limit = c.reach if c.reach and c.tier == "town" and group in ("road", "rail") else reach[c.tier]
            d = math.dist((c.lon, c.lat), at)
            if d <= limit: got.append((d, not c.unit, c))
        if not got: return None
        towns = [g for g in got if g[2].tier == "town"]
        d, _, first = min(got, key=lambda g: g[:2])
        for e, _, other in got:
            if other.te == first.te: continue
            if math.dist((first.lon, first.lat), (other.lon, other.lat)) < 0.04:      # one place, two spellings: our list first
                if other.unit and not first.unit: first = other
                continue
            if e < 2 * d + 0.01 and first.tier != "town":
                if group == "road" and towns: return min(towns, key=lambda g: g[:2])[2].te if d > 0.03 else None
                return None                                                             # two settlements could be meant
        return first.te

    def _places(self, text: str, at, group: str) -> str | None:
        """"guntur - chirala", "narasaraopet guntur": every part a settlement with a known name."""
        parts, out = [p.strip() for p in re.split(r" [-,] | to ", f" {text} ") if p.strip(" -,")], []
        for p in parts:
            p = re.sub(r"^the ", "", p)
            te = self.beside(p, at, group)
            if te: out.append(te); continue
            if p.endswith(" port") and (te := self.beside(p[:-5], at, group)): out.append(te + " పోర్టు"); continue
            words = p.split()
            if group not in ("road", "rail") or len(words) < 2: return None
            ways: list[list[str] | None] = [[]] + [None] * len(words)                   # towns without a dash between them
            for j in range(1, len(words) + 1):
                for i in range(max(0, j - 3), j):
                    if ways[i] is not None and ways[j] is None and len(key(" ".join(words[i:j]))) >= 4 and (te := self.beside(" ".join(words[i:j]), at, group, True)): ways[j] = ways[i] + [te]
            if not ways[-1]: return None
            out += ways[-1]
        if not out or (len(out) > 1 and group not in ("road", "rail")): return None
        return "–".join(out) if len(set(out)) == len(out) else None

    # ---- generic words ----
    def _numbers(self, s: str, group: str) -> str | None:
        if group == "road":
            if m := re.fullmatch(r"(old )?(?:nh|national highway)(?: no| -)? ?(\d+[a-z]?)( road| highway)?", s): return ("పాత " if m[1] else "") + f"జాతీయ రహదారి {m[2].upper()}"
            if m := re.fullmatch(r"(?:nh|national highway) ?(\d+[a-z]{0,2}) service road", s): return f"జాతీయ రహదారి {m[1].upper()} సర్వీస్ రోడ్డు"
            if m := re.fullmatch(r"(old )?(?:sh|state highway)(?: no| -)? ?(\d+[a-z]?)( road| highway)?", s): return ("పాత " if m[1] else "") + f"రాష్ట్ర రహదారి {m[2].upper()}"
            if m := re.fullmatch(r"(\d+) (?:feet|ft|foot|feets) road", s): return f"{m[1]} అడుగుల రోడ్డు"
            s = re.sub(r"^(\w+)", lambda m: ORDINAL[m[1]] + "th" if m[1] in ORDINAL else m[1], s)
            if (m := re.fullmatch(r"(\d+)(?:st|nd|rd|th) (.+)", s)) and m[2] in STREETS: return f"{m[1]}వ {STREETS[m[2]]}"
            if m := re.fullmatch(r"(road|street) (?:no|number)(?: -)? ?(\d+)", s): return f"{STREETS[m[1]]} నంబర్ {m[2]}"
        if group == "rail" and (m := re.fullmatch(r"platform(?: no| number)?(?: -)? ?(\d+)", s)): return f"ప్లాట్‌ఫాం {m[1]}"
        return None

    def generic(self, name: str, kind: str, at: tuple[float, float] | None, deep: int = 0) -> str | None:
        groups = GROUPS.get(kind, {"poi"}); group = "poi" if kind == "health" else min(groups)
        if deep == 0 and group == "road" and (m := OLD_NH.match(re.sub("[–—]", "-", name))):
            first = self.generic(m[1], kind, at, 1)
            return f"{first} (పాత ఎన్‌హెచ్ {m[2]})" if first else None
        if re.search(r"[()\[\]:#@\"]", name): return None
        s = tidy(name)
        if not s: return None
        flat = " ".join(re.sub(" [-,] ", " ", s).split())
        if te := self.words.get(flat, "a", groups) or self._numbers(flat, group): return te
        if at is None or not self.state.contains(shapely.Point(at)): return None
        w = s.split()
        for i in range(1, len(w)):                                                      # the longest known ending first
            te = self.words.get(" ".join(w[i:]), "p", groups)
            if not te: continue
            rest = " ".join(w[:i]).strip(" -,")
            if p := self._places(rest, at, group): return f"{p} {te}"
            if group in ("road", "stop", "rail") and (m := re.fullmatch(r"(old|new) (.+)", rest)) and (p := self._places(m[2], at, group)):
                return f"{'పాత' if m[1] == 'old' else 'న్యూ' if group == 'rail' else 'కొత్త'} {p} {te}"
            if group in ("road", "stop") and deep < 2 and i > 1 and (p := self.generic(rest, kind, at, deep + 1)): return f"{p} {te}"
        if group in ("poi", "stop", "water"):
            for i in range(len(w) - 1, 0, -1):                                          # "Primary Health Centre, Kavuru"
                te = self.words.get(" ".join(w[:i]).strip(" -,"), "p", groups)
                rest = re.sub(r"^(?:of|at|in) ", "", " ".join(w[i:]).strip(" -,"))
                if te and (p := self._places(rest, at, group)): return f"{p} {te}"
        if group == "road" and " - " in s and (p := self._places(s, at, group)) and "–" in p: return p      # "Kodad-Khammam"
        return None

    # ---- all together ----
    def te_for(self, name: str, kind: str, lon: float | None, lat: float | None, osm_id: str | None = None, wikidata: str | None = None) -> tuple[str, str] | None:
        """Telugu for a thing without a Telugu name -> (text, how), how = units, osm, table:<source>, rule. None: it stays as it is."""
        at = None if lon is None or lat is None else (lon, lat)
        group = min(GROUPS.get(kind, {"poi"})) if kind != "health" else "poi"
        hit = self.table.get(osm_id or "") or self.table.get(f"{name}|{kind}") or self.table.get(f"{name}|{group}")
        if hit: return (hit, "rule") if isinstance(hit, str) else (hit[0], f"table:{hit[1]}")
        if wikidata in self.by_wikidata and group in ("place", "rail") and key(self.by_wikidata[wikidata][0]) == key(name): return self.by_wikidata[wikidata][1], "units"
        if at and group in ("place", "stop", "rail") and self.state.contains(shapely.Point(at)):
            if te := self.settlement(name, at): return te, "units"
        whole = [self.generic(p, kind, at) for p in name.split(";") if p.strip()]
        if whole and all(whole): return ";".join(whole), "rule"
        if at and (known := self.same.get((group, key(name)))):
            near = {te for x, y, te in known if math.dist((x, y), at) < (0.05 if group == "rail" else 0.5)}
            if len(near) == 1: return near.pop(), "osm"
        return None

    def for_tags(self, tags: dict[str, str], at, osm_id: str | None = None) -> tuple[str, str] | None:
        """For an object of OpenStreetMap; the result has passed the no-label rules together with its tags."""
        if TELUGU.search(tags.get("name:te", "")): return None
        name = tags.get("name", "")
        got = (name, "osm") if TELUGU.search(name) and ALL_TELUGU.fullmatch(name) else None
        for en in english(tags)[:1]:
            got = got or self.te_for(en, kind_of(tags), *(at or (None, None)), osm_id, tags.get("wikidata"))
        if not got: return None
        before, after = self.rules.verdict(tags), self.rules.verdict({**tags, "name:te": got[0]})
        return None if after.drop or after.strip != before.strip else got


_units: Telugu | None = None


def te_for(name: str, kind: str, lon: float, lat: float) -> tuple[str, str] | None:
    global _units
    _units = _units or Telugu()
    return _units.te_for(name, kind, lon, lat)


BOX = (80.60, 16.49, 80.68, 16.54)


def run(source: str, target: str, sample: str | None = None) -> Counter:
    telugu, count, new = Telugu(), Counter(), {}
    where = telugu.learn(source)
    Path(target).unlink(missing_ok=True)
    shown = {"place": "settlements", "road": "roads", "rail": "stations and railways", "stop": "bus stops and stations", "water": "waters", "poi": "shops and services", "health": "shops and services"}
    with osmium.SimpleWriter(target) as out:
        # what has no name goes straight to the file, without Python
        for o in osmium.FileProcessor(source).with_filter(osmium.filter.KeyFilter("name", "name:en")).handler_for_filtered(out):
            tags = {t.k: t.v for t in o.tags}
            if "name:te:by" in tags:      # made by an earlier run: made again, so that a better glossary shows
                tags = {k: v for k, v in tags.items() if k not in ("name:te", "name:te:by")}
            at = where.get((o.type_str(), o.id))
            group = shown[kind_of(tags)]
            had = bool(TELUGU.search(tags.get("name:te", "")))
            got = None if had else telugu.for_tags(tags, at, f"{o.type_str()}{o.id}")
            areas = ["all"] + (["state"] if at and telugu.state.contains(shapely.Point(at)) else []) + (["Vijayawada"] if at and BOX[0] <= at[0] <= BOX[2] and BOX[1] <= at[1] <= BOX[3] else [])
            for a in areas:
                count[a, group, "named"] += 1; count[a, group, "before"] += had; count[a, group, "after"] += had or got is not None
            if got is None: out.add(o if len(tags) == len(o.tags) else o.replace(tags=tags)); continue
            te, how = got
            count["how", how.split(":")[0], ""] += 1
            tags = {k: v for k, v in tags.items() if k != "name:te:by"} | {"name:te": te} | ({"name:te:by": "rule"} if how == "rule" else {})
            out.add(o.replace(tags=tags))
            if sample: new.setdefault((group, (english(tags) or [tags.get("name", "")])[0], te, how), at)
    if sample:
        with open(sample, "w", encoding="utf-8") as f:
            for (group, en, te, how), at in new.items(): f.write("\t".join([group, en, te, how, f"{at[0]:.4f},{at[1]:.4f}" if at else ""]) + "\n")
    return count


if __name__ == "__main__":
    c = run(*sys.argv[1:4])
    for area in ("all", "state", "Vijayawada"):
        for g in sorted({k[1] for k in c if k[0] == area}): print(f"{area}: {g}: {c[area, g, 'named']} named, Telugu before {c[area, g, 'before']}, after {c[area, g, 'after']}")
    print("new names by", {k[1]: n for k, n in c.items() if k[0] == "how"})
