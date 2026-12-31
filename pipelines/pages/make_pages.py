"""Plain pages for every village, mandal, district and town of Andhra Pradesh: no scripts, Telugu and English, below 12 KB each.

    python pipelines/pages/make_pages.py OUT_FOLDER --base-url https://example.org/atlas [--data out] [--previews FOLDER] [--public]

Writes v/<code>/, m/<code>/, d/<code>/, t/<code>/ and places/ into OUT_FOLDER (beside the app). Standard library only, except that
names of projects and problems pass pipelines/common/no_label.py, which needs PyYAML (present on GitHub machines).
Rules: a missing value has no row; tap water is always "reported"; census figures say 2011; statuses of projects are never merged;
an approximate village has no distances; a village without people in 2011 has no shares. See README.md in this folder.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, re, shutil, sys, time
from collections import Counter, defaultdict
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
LIMIT = 12_000          # bytes of one page: the aim, a page above it is reported
STOP = 25_000           # bytes of one page: above this nothing is published
STOP_LIST = 60_000      # the one page with the list of all sources; it is opened only on demand
NEAR_KM = 10
CSS = (":root{color-scheme:light dark}body{max-width:42em;margin:auto;padding:0 9px;font:16px/1.4 sans-serif}h2{font-size:1.1em}i,p[lang]{font:.85em sans-serif;margin:0}"
       "table{width:100%;border-collapse:collapse}tr{border-top:1px solid #999}td{padding:4px 0}td+td{text-align:right;vertical-align:top;padding-left:6px}.g{padding-top:1em;font-size:.85em}"
       # Numbers of village and mandal pages: the words of a row stand in the style file (`Atlas.label`), :before = label, :after = date, source and kind of the
       # group that begins with it. Without the file `hidden` holds, so a number never stands there without its words.
       "#n{display:block!important}#n p{display:flex;flex-wrap:wrap;column-gap:9px;border-top:1px solid #999;padding:4px 0;margin:0}#n p:before{flex:1;white-space:pre-line}"
       "#n p:after{order:-1;font-size:.85em;white-space:pre-line}#n i{font:inherit;min-width:5em;text-align:right}#n:before{font-weight:bold;font-size:1.1em;content:'సంఖ్యలు Numbers'}"
       "li{margin:.4em 0}.b,a[href*='#s=']{display:block;padding:.6em;border:2px solid;text-align:center;font-weight:bold}")
# Village pages come 17,957 times: shorter heads for the groups of their table, same content.
VILLAGE_HEAD = {
    "tap_water": ("Jal Jeevan Mission, 22 డిసెంబర్ 2026: రాష్ట్రం తెలిపినది, కొలిచినది కాదు", "Reported by the state, not measured"),
    "km_station": ("OpenStreetMap, నేరుగా కొలిస్తే, అంచనా", "In a straight line, estimated"),
    "km_highway": ("OpenStreetMap, నేరుగా కొలిస్తే, అంచనా", "In a straight line, estimated")}
STATUS = {
    "announced": ("ప్రకటించారు", "announced"), "approved": ("ఆమోదించారు", "approved"), "preparation": ("సన్నాహాల్లో", "preparation"),
    "construction": ("నిర్మాణంలో", "under construction"), "partly_operating": ("కొంత భాగం పనిచేస్తోంది", "partly working"),
    "operating": ("పనిచేస్తోంది", "working"), "stalled": ("ఆగిపోయింది", "stopped"), "cancelled": ("రద్దయింది", "cancelled")}
KIND = {"official": ("అధికారికం", "official"), "estimated": ("అంచనా", "estimated"), "measured": ("కొలిచినది", "measured"),
        "reported": ("తెలిపిన సమాచారం", "reported"), "planned": ("ప్రణాళిక", "planned")}
REPORTED = ("రాష్ట్రం తెలిపినది, కొలిచినది కాదు", "as reported by the state, not measured")
LEVEL = {"v": ("గ్రామం", "Village"), "m": ("మండలం", "Mandal"), "d": ("జిల్లా", "District"), "t": ("పట్టణం", "Town")}
SOURCE = {   # short names; every other source shows its publisher
    "src:osm": "OpenStreetMap", "src:census-2011": "Census of India 2011", "src:jjm": "Jal Jeevan Mission", "src:lgd": "Local Government Directory",
    "src:des-handbooks-2024": "District Handbooks 2024, DES", "src:des-abstract-2024": "Statistical Abstract 2024, DES", "src:des-ddp-2025": "District domestic product, DES",
    "src:google-buildings-2023": "Google Open Buildings", "src:worldpop-r2025a": "WorldPop", "src:nfhs-6": "NFHS-6 health survey", "src:wikipedia-units": "Wikipedia",
    "src:ap-projects-2026-11": "State project report, 11/2026", "src:mospi-2026-10": "MoSPI, 10/2026", "src:nhai-2026-12": "NHAI, 12/2026", "src:ap-ses-2024-25": "Socio Economic Survey 2024-25"}
PROJECT_SOURCE = {"central": "src:mospi-2026-10", "road": "src:nhai-2026-12", "list": "src:ap-projects-2026-11"}
CASTE = ("sc_2011", "st_2011")
LIST_AT = "@list@"              # in the text above: the link to the list, on the same page or on page 2
LEAN = {*CASTE, "sex_ratio_2011", "literacy_women_2011", "workers_2011", "farm_workers_2011", "households_2011"}  # left out of village pages with --lean
# Figures that can be compared between a small and a large place.
RATES = {"%", "women", "girls", "per 10,000", "people/km2", "kWh", "km/100 km2", "mm", "m", "INR", "min"}
UNIT = {"%": "%", "km": " కి.మీ. km", "mm": " మి.మీ. mm", "m": " మీ. m", "ha": " హెక్టార్లు ha", "kWh": " kWh", "km2": " చ.కి.మీ. km²", "min": " ని. min",
        "°C": " °C", "years": " ఏళ్లు years", "nW/cm2/sr": " nW/cm²/sr", "MW": " MW", "million kWh": " మిలియన్ kWh million kWh"}      # every other unit stands in the label: "Schools", "per 10,000 people"
MONTHS = [("జనవరి", "January"), ("ఫిబ్రవరి", "February"), ("మార్చి", "March"), ("ఏప్రిల్", "April"), ("మే", "May"), ("జూన్", "June"), ("జూలై", "July"),
          ("ఆగస్టు", "August"), ("సెప్టెంబర్", "September"), ("అక్టోబర్", "October"), ("నవంబర్", "November"), ("డిసెంబర్", "December")]


def load(path: Path, fallback=None):
    """A file of another builder may be missing or half written: then the fallback counts."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        if fallback is None:
            raise
        return fallback


def group(n: float) -> str:
    """1234567 -> 12,34,567"""
    s = str(abs(int(round(n)))); head, tail = s[:-3], s[-3:]
    while head:
        tail = head[-2:] + "," + tail; head = head[:-2]
    return ("-" if n < 0 else "") + tail


def number(v: float, form: str = "0") -> str:
    if form == "0.00":
        whole = f"{abs(v):.2f}"
        return ("-" if v < 0 and float(whole) else "") + group(int(whole[:-3])) + whole[-3:]
    if form == "0.0":
        whole = round(abs(v), 1)
        return ("-" if v < 0 and whole else "") + group(math.floor(whole)) + ("" if whole == int(whole) else f"{whole:.1f}"[-2:])
    return group(v)


def date(iso: str) -> tuple[str, str]:
    p = str(iso).split("-")
    if len(p) == 1 or not p[1].isdigit() or not 1 <= int(p[1]) <= 12:
        return str(iso), str(iso)
    day = f"{int(p[2])} " if len(p) > 2 else ""
    te, en = MONTHS[int(p[1]) - 1]
    return f"{day}{te} {p[0]}", f"{day}{en} {p[0]}"


def value(v, unit: str, form: str, key: str = "") -> str:
    if unit == "INR":
        return "₹" + group(v)
    if unit == "crore INR":
        return f"₹{group(v)} కోట్లు crore"
    if key.startswith("km_"):
        return "1 కి.మీ. లోపు, under 1 km" if v < 1 else f"{int(v + .5)}{UNIT['km']}"
    sign = "+" if key.endswith("_change") and v > 0 else ""
    return sign + number(v, form) + UNIT.get(unit, "")


def km(a, b) -> float:
    x = (a[0] - b[0]) * math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot(x, a[1] - b[1]) * 111.2


def en(text: str) -> str:
    return f"<i lang=en>{text}</i>"


def two(te: str, english: str, sep: str = " ") -> str:
    return f"{te}{sep}{en(english)}"


def num(uid: str) -> str:
    return uid[2:]


class Atlas:
    def __init__(self, data: Path, base: str, public: bool, previews: Path | None, lean: bool = False):
        self.lean = lean
        self.base, self.public, self.previews = base.rstrip("/"), public, previews
        self.pages: dict[str, int] = {}
        self.labels: dict[str, dict[str, tuple]] = {"v": {}, "m": {}, "d": {}}
        self.village_sources: set[str] = set()
        self.have = {p.stem for p in previews.glob("*.jpg")} if previews else set()
        self.sources = {r["id"]: r for r in csv.DictReader((ROOT / "sources.csv").open(encoding="utf-8"))}
        self.D = {u["id"]: u for u in load(data / "units/districts.json")["units"]}
        self.M = {u["id"]: u for u in load(data / "units/mandals.json")["units"]}
        self.T = {u["id"]: u for u in load(data / "units/towns.json")["units"]}
        self.V = {u["id"]: u for d in self.D for u in load(data / f"units/villages/{num(d)}.json")["units"]}
        for v in self.V.values():       # drawn far outside its own mandal: a mismatch in the outlines, so its place, area and buildings are not its own
            if not v.get("approximate") and self.outside(v) > 4.5:
                v["approximate"] = v["doubtful"] = True
        for t in load(data / "towns/index.json", []):       # the capital city and the temple town have no municipal body
            if t["id"] not in self.T and t["id"].startswith("t:x-"):
                self.T[t["id"]] = {"id": t["id"], "name": t["name"], "parent": t["district"], "centre": t["at"], "facts": t.get("facts", []), "own_area": True}
        table = load(data / "stats/metrics.json")
        self.metrics = {m["key"]: m for m in (table["metrics"] if isinstance(table, dict) else table)}
        self.order = {k: i for i, k in enumerate(self.metrics)}
        self.facts: dict[str, dict[str, dict]] = defaultdict(dict)
        for level, units in (("district", self.D), ("mandal", self.M), ("town", self.T)):
            for uid in units:
                for f in units[uid].get("facts") or load(data / f"stats/unit/{level}/{num(uid)}.json", {}).get("facts", []):
                    if f.get("value") is not None and f["key"] in self.metrics:
                        self.facts[uid][f["key"]] = f
        self.extra(data)
        for mid in self.M:
            table = load(data / f"stats/unit/village/{num(mid)}.json", {})
            for code, vals in table.get("villages", {}).items():
                for k, v in zip(table["village_metrics"], vals):
                    if v is not None and k in self.metrics:
                        self.facts["v:" + code].setdefault(k, {"key": k, "value": v})
        self.houses = {r[0]: r for f in (data / "towns/houses").glob("*.json") for r in load(f, {}).get("rows", [])}
        large = [v for v in self.V.values() if self.too_large(v)]
        self.odd = {uid for uid, r in self.houses.items() if r[3] and uid[0] in "vm" and uid in (self.V if uid[0] == "v" else self.M) and self.misfit(uid, r[3])}
        for uid in self.odd: del self.houses[uid]
        for v in large: v.pop("area_km2")       # an outline larger than the whole mandal is not that of the village
        self.children: dict[str, list] = defaultdict(list)
        for units in (self.V, self.M, self.T):
            for u in units.values():
                self.children[u["parent"] + ("t" if u["id"][0] == "t" else "")].append(u)
        for c in self.children.values():
            c.sort(key=lambda u: u["name"]["en"])
        self.reach_of(data)
        self.load_projects(data)
        self.grid = defaultdict(list)
        for u in self.V.values():
            if not u.get("approximate"):
                self.grid[(int(u["centre"][0] * 20), int(u["centre"][1] * 20))].append(u)

    def outside(self, v: dict) -> float:
        """Kilometres between the middle of a village and the box around its mandal; 0 or less = inside."""
        b, (x, y) = self.M[v["parent"]]["bbox"], v["centre"]
        return max((b[0] - x) * 106, (x - b[2]) * 106, (b[1] - y) * 111, (y - b[3]) * 111)

    # ---- what other builders may add tonight ----
    def extra(self, data: Path) -> None:
        folder = data / "stats/extra"
        names = load(folder / "index.json", [])
        for name in names if isinstance(names, list) else []:
            x = load(folder / str(name), {})
            try:
                new = {m["key"]: m for m in x.get("metrics", []) if {"key", "label", "unit", "as_of", "source"} <= m.keys()}
                rows = [(level, uid, key, val) for level, t in x.get("matrix", {}).items() if level.split(":")[0] in ("village", "mandal", "district", "town")
                        for uid, vals in zip(t["units"], t["values"]) for key, val in zip(t.get("metrics") or list(new), vals)]
            except (KeyError, TypeError, AttributeError):
                print(f"extra file skipped, unknown form: {name}", file=sys.stderr); continue
            for k, m in new.items():
                self.metrics.setdefault(k, m); self.order.setdefault(k, len(self.order))
            for level, uid, key, val in rows:
                uid = str(uid) if ":" in str(uid) else f"{level[0]}:{uid}"
                if key in new and isinstance(val, (int, float)):
                    self.facts[uid].setdefault(key, {"key": key, "value": val})

    def reach_of(self, data: Path) -> None:
        """out/reach/villages-<district>.json, form {"as_of", "source", "kinds": {kind: {en, te}}, "villages": {code: {kind: [minutes, km, name]}}}."""
        self.reach, self.reach_head = {}, {}
        index = load(data / "reach/index.json", {})
        for d in self.D:
            x = load(data / f"reach/villages-{num(d)}.json", {})
            x = self.reach_table(x, index)
            if isinstance(x, dict) and isinstance(x.get("villages"), dict) and isinstance(x.get("kinds"), dict) and x.get("as_of"):
                self.reach_head[d] = x
                for code, row in x["villages"].items():
                    self.reach[code if ":" in code else "v:" + code] = row

    @staticmethod
    def reach_table(x, index):
        """The form of the builder `reach`: rows[id] = [metres to a road, flags, then minutes, km, place for each of `kinds`]; words and date in index.json."""
        if not (isinstance(x, dict) and isinstance(x.get("rows"), dict) and isinstance(x.get("kinds"), list) and isinstance(index, dict) and index.get("as_of")):
            return x
        label = {k["id"]: k["label"] for k in index.get("kinds", [])}
        rows = {}
        for uid, r in x["rows"].items():
            if uid.startswith("v:") and not (r[1] or 0) & 1:        # flag 1: no road of our map comes near
                rows[uid] = {k: [r[2 + 3 * i], r[3 + 3 * i], None] for i, k in enumerate(x["kinds"]) if r[2 + 3 * i] is not None}
        return {"as_of": index["as_of"], "source": (index.get("sources") or ["src:osm"])[0], "kinds": {k: label[k] for k in x["kinds"] if k in label}, "villages": rows}

    def load_projects(self, data: Path) -> None:
        from pipelines.common.no_label import NoLabel
        rules = NoLabel()
        ok = lambda row: all(rules.name_ok(n) for n in row["name"].values())
        self.near_pins, self.by_district = [], defaultdict(list)
        for p in load(data / "projects/index.json", []):
            if not ok(p) or p["status"] not in STATUS:
                continue
            p["source"] = PROJECT_SOURCE.get(p.get("sec")) or self.source_of(data, p["id"])
            if not p["source"]:
                continue
            if p.get("at") and p["position"] in ("exact", "approximate"):
                self.near_pins.append(p)
            if p.get("district"):
                self.by_district[p["district"]].append(p)
        self.problems = defaultdict(list)
        for x in load(data / "problems/index.json", []):
            if ok(x):
                for uid in x.get("area") or []:
                    if uid[0] in "dmv":
                        self.problems[uid].append(x)

    @staticmethod
    def source_of(data: Path, pid: str) -> str | None:
        try:
            found = re.findall(r'"(src:[\w-]+)"', (data / f"projects/item/{pid[2:]}.json").read_text(encoding="utf-8"))
        except OSError:
            return None
        return Counter(found).most_common(1)[0][0] if found else None

    # ---- parts of a page ----
    def name(self, u: dict) -> tuple[str, str]:
        return escape(u["name"].get("te") or "", quote=False), escape(u["name"]["en"], quote=False)

    def both(self, u: dict) -> str:
        te, e = self.name(u)
        return f"{te} <i>{e}</i>" if te else f"<i>{e}</i>"      # a name needs no language mark

    def short(self, u: dict) -> str:
        te, e = self.name(u)
        return te or f"<i>{e}</i>"

    def src(self, sid: str) -> str:
        r = self.sources.get(sid)
        return escape(SOURCE.get(sid) or (r and r["publisher"]) or sid[4:], quote=False)

    def source_list(self, ids: list[str]) -> str:
        links = []
        for sid in dict.fromkeys(ids):
            r = self.sources.get(sid)
            links.append(f'<a href="{escape(r["url"])}">{self.src(sid)}</a>' if r and r["url"].startswith("http") else self.src(sid))
        return f"<h2>{two('ఆధారాలు', 'Sources')}</h2><p>{' · '.join(links)}"

    def source_page(self) -> str:
        out = (f"<p><a href=../>ఆంధ్రప్రదేశ్</a><h1>ఆధారాలు {en('Sources')}</h1><p>అంచనా: ఆధారంలోని సంఖ్యల నుంచి మేము లెక్కించినది. అధికారికం: ప్రభుత్వం ప్రచురించినది.<p lang=en>Estimated: worked out by us from the figures of the source. Official: published by a government body.<p>అక్షరాస్యత: 7 ఏళ్లు నిండినవారిలో. వ్యవసాయంలో పని చేసేవారు: మొత్తం పనిచేసేవారిలో రైతులు, వ్యవసాయ కూలీలు. మొదట ఏ ఏడాది కనిపించాయో స్పష్టంగా లేని భవనాలను అన్ని సంవత్సరాల్లో లెక్కించాం. కుళాయి: నీరు ఎన్నిసార్లు వస్తుందో ఈ లెక్కతో తెలియదు."
               "<p lang=en>Literacy: of people aged 7 and older. Workers in farming: farmers and farm labourers, of all workers. Buildings whose first year is not clear count in every year. Tap: the figure does not say how often water comes.<ul lang=en>")
        for sid in sorted(self.village_sources, key=self.src):
            r = self.sources.get(sid)
            if r:
                title = f"<a href=\"{escape(r['url'])}\">{escape(r['title'], quote=False)}</a>" if r["url"].startswith("http") else escape(r["title"], quote=False)
                by = "" if self.src(sid) == escape(r["publisher"], quote=False) else f" {escape(r['publisher'], quote=False)}."
                out += f"<li><b>{self.src(sid)}</b>: {title}.{by} {escape(r['licence'], quote=False)}. Opened {r['retrieved_at']}"
        return out + "</ul>"

    def head_of(self, m: dict, f: dict, sids: list[str], k: str) -> tuple[str, str]:
        """Date, sources and kind of a figure `f` of the metric `m`."""
        period = m.get("period") if f.get("as_of", m["as_of"]) == m["as_of"] else None
        te, e = (period["te"], period["en"]) if period and period.get("te") else date(f.get("as_of") or m["as_of"])
        kind = f.get("kind") or m.get("kind") or "official"
        kte, ken = REPORTED if k == "tap_water" else KIND.get(kind, (kind, kind))
        names = " + ".join(n for n in map(self.src, sids) if n not in te and n not in e)
        return " · ".join(filter(None, (escape(te, quote=False), names, kte))), f"{escape(e, quote=False)} · {ken}"

    def rows(self, uid: str, up: str | None, used: list[str]) -> tuple[str, list[str]]:
        """All figures of a mandal, district or town in groups of the same date, source and kind; and the notes the source makes on them."""
        groups: dict[tuple, list] = {}; notes: list[str] = []
        facts = self.facts.get(uid, {})
        census = lambda k: k.endswith("_2011")
        for k in sorted(facts, key=lambda k: (census(k), k in CASTE, self.order[k])):
            f, m = facts[k], self.metrics[k]
            level = {"m": "mandal", "d": "district", "t": "town"}[uid[0]]
            sids = [f["source"]] if f.get("source") else (m.get("sources_by_level") or {}).get(level) or [m["source"]]
            head = self.head_of(m, f, sids, k)
            used += sids
            mark = ""
            note = f.get("note")
            if note and k != "tap_water":
                text = " ".join(filter(None, (escape(note.get("te") or "", quote=False), en(escape(note["en"], quote=False)))))
                if text not in notes:
                    notes.append(text)
                mark = f"<sup>{notes.index(text) + 1}</sup>"
            unit, form = m["unit"], m.get("format", "0")
            other = self.facts.get(up, {}).get(k) if up and unit in RATES else None
            cmp = value(other["value"], unit, form, k).split(" ")[0] if other else ""
            label = m["label"]
            groups.setdefault(head, []).append((label.get("te") or "", label["en"], value(f["value"], unit, form, k) + mark, cmp))
        return self.flat("m" if uid[0] == "m" else "d", self.house_group(uid, used) + list(groups.items())), notes

    def no_houses(self, uid: str) -> tuple[str, str]:
        return ("భవనాలు (మ్యాప్‌లోని సరిహద్దు ఈ చోటికి సరిపోలేదు)", "buildings (the outline on the map does not fit this place)") if uid in self.odd else ("భవనాలు", "buildings")

    def misfit(self, uid: str, n: int) -> bool:
        """The number of roofs cannot belong to this place; the same rule as `misfit` in the story of the app."""
        f = self.facts.get(uid, {}); people, homes = (f.get(k, {}).get("value") or 0 for k in ("population_2011", "households_2011"))
        if uid[0] == "v":
            return self.too_large(self.V[uid]) or (homes >= 20 and n < homes / 2) or (people >= 20 and n > 3 * people)
        if uid[0] == "m":
            return bool(self.M[uid].get("outline")) or (people > 0 and (n > people or n < people / 10))
        return False

    def too_large(self, v: dict) -> bool:
        m = self.M[v["parent"]]
        return not m.get("outline") and bool(m.get("area_km2")) and (v.get("area_km2") or 0) > m["area_km2"]

    def project(self, p: dict, dist: float | None, used: list[str]) -> str:
        used.append(p["source"])
        te, e = p["name"].get("te"), escape(p["name"]["en"], quote=False)
        when = lambda iso: "/".join(str(iso).split("-")[1::-1]) if "-" in str(iso) else str(iso)       # 2026-10 -> 10/2026
        bits = [f"{two(*STATUS[p['status']])} ({when(p['as_of'])})"]
        if p.get("crore"):
            bits.append(f"₹{group(p['crore']) if p['crore'] >= 1 else format(p['crore'], '.2f')} కోట్లు crore")
        if p.get("target") and p["status"] not in ("operating", "cancelled"):
            bits.append(f"{two('చెప్పిన గడువు', 'target')} {when(p['target'])}" + (f" ({two('గడువు దాటింది', 'date has passed')})" if p.get("passed") or str(p["target"]) < str(p["as_of"])[:len(str(p["target"]))] else ""))
        if dist is not None:
            bits.append(f"{'' if p['position'] == 'exact' else '≈ '}{'&lt;1' if dist < 1 else int(dist + .5)}{UNIT['km']}")
        title = f"{escape(te, quote=False)} {en(e)}" if te else en(e)
        return f"<li><b>{title}</b><br>{' · '.join(bits)}"

    def near(self, at, most: int, used: list[str], mandal: bool = False) -> str:
        found = sorted(((km(at, p["at"]), p) for p in self.near_pins if abs(p["at"][1] - at[1]) < .1), key=lambda x: x[0])
        found = [x for x in found if x[0] <= NEAR_KM]
        if not found:
            return ""
        where = ("మండలం మధ్య నుంచి ", ", from the middle of the mandal") if mandal else ("", "")
        head = f"<h2>{two(f'ప్రాజెక్టులు: {where[0]}10 కి.మీ. లోపు (నేరుగా కొలిస్తే)', f'Projects within 10 km, straight line{where[1]}')}</h2><ul>"
        rest = f"<p>{two(f'మొత్తం {len(found)}; వాటిలో అన్నిటికంటే దగ్గరి {most} మాత్రమే ఇక్కడ ఉన్నాయి.', f'{len(found)} in all; the nearest {most} are shown.')}" if len(found) > most else ""
        return head + "".join(self.project(p, d, used) for d, p in found[:most]) + "</ul>" + rest

    def in_district(self, did: str, most: int, used: list[str]) -> str:
        rows = self.by_district.get(did, [])
        if not rows:
            return ""
        n = Counter(p["status"] for p in rows)
        order = [s for s in STATUS if n[s]]
        top = sorted(rows, key=lambda p: -(p.get("crore") or 0))[:most]
        return (f"<h2>{two('జిల్లాలో ప్రాజెక్టులు', 'Projects in the district')}</h2><p>" + ", ".join(f"{STATUS[s][0]}: {n[s]}" for s in order)
                + f"<br>{en(', '.join(f'{STATUS[s][1]}: {n[s]}' for s in order))}<p>" + two("అంచనా వ్యయం ప్రకారం పెద్దవి:", "Largest by cost:") + "<ul>"
                + "".join(self.project(p, None, used) for p in top) + "</ul>")

    def problem_part(self, uid: str, used: list[str], full: bool = True) -> str:
        rows = self.problems.get(uid, [])[:6]
        if not rows:
            return ""
        out = f"<h2>{two('సమస్యలు', 'Problems')}</h2><ul>"
        for x in rows:
            used += x["sources"][:2]
            dates = sorted({f["as_of"] for f in x["facts"]})
            when = f" ({dates[-1]})" if dates else ""
            text = x.get("text") or {}
            te, e = x["name"].get("te") or "", x["name"]["en"]
            out += f"<li><b>{escape(te, quote=False)} {en(escape(e, quote=False))}</b>{when}"
            if full:
                out += "".join(f"<br>{t}" for t in (escape(text.get("te") or "", quote=False), en(escape(text.get("en") or "", quote=False))) if t and t != en(""))
        return out + "</ul>"

    def neighbours(self, u: dict) -> str:
        x, y = int(u["centre"][0] * 20), int(u["centre"][1] * 20)
        for r in (1, 2, 4, 8):
            c = [v for i in range(x - r, x + r + 1) for j in range(y - r, y + r + 1) for v in self.grid.get((i, j), ()) if v is not u]
            near = sorted((km(u["centre"], v["centre"]), v["id"], v) for v in c)[:6]
            if len(near) == 6 and near[-1][0] <= r * 5.2:
                break
        return ("<h2 id=near>దగ్గరి గ్రామాలు, కి.మీ.</h2><p>"
                + " · ".join(f"<a href=../{num(i)}/>{self.short(v)}</a>\u00a0{'&lt;1' if d < 1 else int(d + .5)}" for d, i, v in near))

    def big_link(self, uid: str, up: str) -> str:
        return f"<p><a class=b href=\"{up}#s={uid}&amp;lang=te\">3D మ్యాప్‌లో చూడండి</a><p><a class=b lang=en href={up}#s={uid}>See it in the 3D world</a>"

    def label(self, kind: str, te: str, english: str, head: tuple[str, str] | None = None) -> str:
        """The words of a row that comes thousands of times stand once, in the style file of `kind`. The mark is made from the words, so an old style
        file in the memory of a phone can lack a label but never show a wrong one."""
        words = (f"{te}\n{english}", "\n".join(head) if head else "")
        n = int(hashlib.sha1("|".join(words).encode()).hexdigest(), 16); abc = "0123456789abcdefghijklmnopqrstuvwxyz"
        mark = "abcdefghijklmopqrstuvwxyz"[n % 25]; n //= 25        # no n: `n` is the box itself
        while len(mark) < 3 or mark == "near" or self.labels[kind].get(mark, words) != words:      # two texts with the same mark: one character more
            mark += abc[n % 36]; n //= 36
        self.labels[kind][mark] = words
        return mark

    def flat(self, kind: str, groups: list[tuple]) -> str:
        """Groups (head, [(te, en, value, value of the unit above)]) as rows `<p id=mark>value<i>value above</i>`."""
        out = ""
        for head, rows in groups:
            for i, (te, english, v, other) in enumerate(rows):
                out += f"<p id={self.label(kind, te, english, head if i == 0 else None)}>{v}" + (f"<i>{other}</i>" if other else "")
        return out

    def style(self, kind: str) -> str:
        words = lambda t: re.sub(r'(["\\\\])', r"\\\1", t).replace("\n", "\\a ")
        above = {"v": "మండలం mandal", "m": "జిల్లా district"}.get(kind, "")
        village = "a[href*='/d/']:before{content:'జిల్లా '}a[href*='/m/']:before{content:'మండలం '}#v:after{content:'గ్రామం Village';display:block;font:1rem sans-serif;margin-top:.6em}#near:after{content:' నేరుగా కొలిస్తే. Nearest villages, km in a straight line';font:.85em sans-serif}" if kind == "v" else ""
        return CSS + village + f'#n i:before{{content:"{above}";display:block;font-size:.8em}}' + "".join(
            f'#{k}:before{{content:"{words(t)}"}}' + (f'#{k}:after{{content:"{words(h)}";flex:0 0 100%;padding-top:1em}}' if h else "") for k, (t, h) in sorted(self.labels[kind].items()))

    def write(self, out: Path, rel: str, titles: list[str], line: str, picture: str | None, body: str, short: bool = False) -> None:
        """`short`: the head of a village page, which comes 17,957 times: what messengers and browsers need, no more."""
        title = escape(" · ".join(titles))
        img = f'<meta property=og:image content="{self.base}/{picture}"><meta property=og:image:width content=600><meta property=og:image:height content=315><meta name=twitter:card content=summary_large_image>' if picture else "<meta name=twitter:card content=summary>"
        if short:
            of = lambda name, text: f'<meta property=og:{name} content="{escape(text)}">'
            html = ("<!DOCTYPE html><html lang=te><meta charset=utf-8><meta name=viewport content=width=device-width>" + ("" if self.public else "<meta name=robots content=noindex>")
                    + f"<title>{escape(' · '.join(titles[:2]))}</title>{of('title', ' · '.join(titles[:2]))}{of('description', line)}"
                    + (of("image", f"{self.base}/{picture}") if picture else "") + f"<link rel=stylesheet href=../../places/p.css>{body}\n")
        else: html = ("<!DOCTYPE html><html lang=te><meta charset=utf-8><meta name=viewport content=\"width=device-width\">"
                + ("" if self.public else "<meta name=robots content=noindex>") + f"<title>{title}</title><link rel=canonical href=\"{escape(self.base)}/{rel}/\">"
                f'<meta property=og:title content="{title}"><meta property=og:description content="{escape(line)}">{img}<link rel=stylesheet href={'../' * (rel.count('/') + 1)}places/{rel[0] if rel[0] in 'md' else 'd' if rel[0] == 't' else 'p'}.css>{body}\n')
        raw = html.encode()
        folder = out / rel; folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.html").write_bytes(raw)
        self.pages[rel] = len(raw)

    # ---- the pages ----
    def crumbs(self, uid: str, chain: list[dict], up: str) -> str:
        links = [f"<a href={up}places/>ఆంధ్రప్రదేశ్</a>"] + [f"{LEVEL[c['id'][0]][0]}: <a href={up}{c['id'][0]}/{num(c['id'])}/>{self.both(c)}</a>" for c in chain]
        return "<p>" + " › ".join(links)

    def headline(self, u: dict) -> str:
        te, e = self.name(u); lt, le = LEVEL[u["id"][0]]
        return (f"<h1>{te}<br>{en(e)}</h1>" if te else f"<h1 lang=en>{e}</h1>") + f"<p>{two(lt, le)}"

    def titles(self, u: dict, chain: list[dict]) -> list[str]:
        te, e = u["name"].get("te"), u["name"]["en"]
        return ([f"{te} ({e})"] if te else [e]) + [c["name"].get("te") or c["name"]["en"] for c in reversed(chain)]

    def picture(self, uid: str | None) -> str | None:
        return f"{uid[0]}/{num(uid)}/p.jpg" if uid and num(uid) in self.have else None

    def story(self, u: dict) -> tuple[list[str], list[str]]:
        """People, buildings and tap water in the words of the app (app/src/modules/village/story/rules.ts). `story.json` holds texts of the app; a test compares."""
        uid = u["id"]; te, e = [], []
        val = lambda k, x=uid: self.facts.get(x, {}).get(k, {}).get("value")
        people, homes, tap = val("population_2011"), val("households_2011") or 0, val("tap_water")
        if people == 0:
            te.append("2011 జనాభా లెక్కల్లో ఇక్కడ ఎవరూ నమోదు కాలేదు."); e.append("The 2011 census counted nobody here.")
        elif people is not None:
            te.append(f"2011 జనాభా లెక్కల నాటికి ఈ ఊళ్లో {f'{group(homes)} కుటుంబాలు, మొత్తం ' if homes >= 20 else ''}{'ఒక్కరే' if people == 1 else f'{group(people)} మంది'} ఉండేవారు.")
            e.append(f"At the last census, in 2011, {'one person' if people == 1 else f'{group(people)} people'} lived here{f' in {group(homes)} homes' if homes >= 20 else ''}.")
        h = None if u.get("approximate") else self.houses.get(uid)
        if h and h[3]:
            first, last, unsure = h[1], h[3], h[4]; change = h[6] != 1 and unsure <= .35 and last > 1
            nte, nen = (("2023 ఉపగ్రహ చిత్రాల్లో ఒక భవనం కనిపిస్తుంది (షెడ్లు కూడా లెక్కలోకి వస్తాయి)", "satellite pictures of 2023 show one building (sheds count too)") if last == 1 else
                        (f"2023 ఉపగ్రహ చిత్రాల్లో {group(last)} భవనాలు (షెడ్లతో కలిపి) కనిపిస్తాయి", f"satellite pictures of 2023 show {group(last)} buildings (sheds too)"))
            if not change or first == last:
                te.append(nte + ("; అవన్నీ 2016 చిత్రాల్లోనూ ఉన్నాయి." if change else ".")); e.append("S" + nen[1:] + (", and all of them could already be seen in 2016." if change else "."))
            elif first == 0:
                te.append(f"ఇక్కడున్నవన్నీ కొత్తవే: {nte}; 2016 చిత్రాల్లో ఒక్కటీ లేదు."); e.append(f"All that stands here is new: {nen}, none of them could be seen in 2016.")
            else:
                te.append(f"కొత్త కట్టడాలు వచ్చాయి: {nte}; వాటిలో 2016 నాటికే కనిపించినవి {'గరిష్ఠంగా ' if unsure >= .05 else ''}{group(first)}.")
                e.append(f"Building has gone on: {nen}, and {'at most ' if unsure >= .05 else ''}{group(first)} of them could already be seen in 2016.")
        if people and homes >= 20 and tap is not None:
            tens = lambda p: "all" if p >= 99.95 else "almost" if p >= 95 else "none" if p <= 0 else "few" if p < 5 else min(9, max(1, math.floor(p / 10 + .5)))
            x = tens(tap); m = u["parent"]
            over = next(((n, v) for n, v in (("mandal", val("tap_water", m)), ("district", val("tap_water", self.M[m]["parent"]))) if v is not None), None)
            t = {"all": "అన్ని ఇళ్లకూ కుళాయి కనెక్షన్ ఉందని", "almost": "దాదాపు అన్ని ఇళ్లకూ కుళాయి కనెక్షన్ ఉందని", "none": "ఏ ఇంటికీ కుళాయి కనెక్షన్ లేదని", "few": "ప్రతి 100 ఇళ్లలో 5 కంటే తక్కువ ఇళ్లకు కుళాయి కనెక్షన్ ఉందని"}.get(
                x, f"ప్రతి 10 ఇళ్లలో {'ఒక ఇంటికి' if x == 1 else f'{x} ఇళ్లకు'} కుళాయి కనెక్షన్ ఉందని") + " రాష్ట్ర ప్రభుత్వం తెలిపింది"
            n = "the state reports " + {"all": "a tap connection in every home", "almost": "a tap connection in almost every home", "none": "that no home has a tap connection", "few": "a tap connection in fewer than 5 of 100 homes"}.get(x, f"a tap connection in {x} of 10 homes")
            if over and tap >= over[1] and tens(over[1]) != x:
                y = tens(over[1])
                t += f"; {'మండలం' if over[0] == 'mandal' else 'జిల్లా'} మొత్తం మీద " + {"all": "అన్ని ఇళ్లకూ", "almost": "దాదాపు అన్ని ఇళ్లకూ", "none": "ఏ ఇంటికీ లేదు", "few": "ప్రతి 100లో 5 కంటే తక్కువ ఇళ్లకు", 1: "ప్రతి 10లో ఒక ఇంటికి"}.get(y, f"ప్రతి 10లో {y} ఇళ్లకు")
                n += f"; in the whole {over[0]} it is " + {"all": "all", "almost": "almost all", "none": "none", "few": "fewer than 1 of 20"}.get(y, f"{y} of 10")
            linked = bool(h and h[3])
            te.append(("నీటి సంగతికొస్తే, " if linked else "") + t + "."); e.append(("As for water, " + n if linked else "T" + n[1:]) + ".")
        return te, e

    def village(self, out: Path, u: dict) -> None:
        uid, used, up = u["id"], ["src:lgd"], "../../"
        m = self.M[u["parent"]]; d = self.D[m["parent"]]; vague = bool(u.get("approximate"))
        f = self.facts.get(uid, {}); val = lambda k: f[k]["value"] if k in f else None
        people, tap = val("population_2011"), val("tap_water")
        empty = people == 0
        skip = [k for k in f if (vague and self.metrics[k]["unit"] in ("km", "min")) or (empty and (self.metrics[k]["unit"] in RATES - {"min"} or k == "households_2011"))]
        if self.lean: skip += [k for k in f if k in LEAN]
        h = None if vague else self.houses.get(uid)
        if h and not h[3]: h = None
        brief = []                  # for the message: people and buildings, never a share
        if people: brief.append(f"2011లో {group(people)} మంది")
        if h: brief.append(f"2023లో {group(h[3])} భవనాలు, షెడ్లతో సహా")
        te, e = self.story(u)
        if not te:
            te.append("ఈ గ్రామం గురించి ఇంకా లెక్కలు లేవు."); e.append("No figures about this village yet.")
        body = (f"<p><a href={up}places/>ఆంధ్రప్రదేశ్</a>" + "".join(f" › <a href={up}{c['id'][0]}/{num(c['id'])}/>{self.both(c)}</a>" for c in (d, m))
                + self.headline(u).replace("<h1", "<h1 id=v", 1).rsplit("<p>", 1)[0] + f"<p>{' '.join(te)}<p lang=en>{' '.join(e)}")
        if u.get("doubtful"):       # the map shows it at a wrong place: do not say that it shows the middle of the mandal
            body += "<p>" + two("ఈ గ్రామం ఖచ్చితమైన స్థానం మాకు తెలియదు; మ్యాప్‌లో చూపే చోటు తప్పు కావచ్చు.", "We do not know the exact position of this village; the place shown on the map may be wrong.")
        elif vague:
            body += "<p>" + two("ఈ గ్రామం ఖచ్చితమైన స్థానం మాకు తెలియదు; మ్యాప్‌లో మండలం మధ్య భాగాన్ని చూపిస్తున్నాం.", "We do not know the exact position of this village; the map shows the middle of the mandal.")
        body += f"<p><a href={up}#s={uid}&lang=te>3D మ్యాప్‌లో చూడండి</a><p><a lang=en href={up}#s={uid}>See it in 3D</a>"
        gone = [("2011 జనాభా లెక్కలు", "census 2011")] if people is None else []
        if tap is None and not empty: gone.append(("కుళాయి నీరు", "tap water"))
        if not h and not vague: gone.append(self.no_houses(uid))
        if "km_station" not in f and not vague: gone.append(("దూరం (స్టేషన్, రహదారి)", "distance to station and highway"))
        if people and "literacy_2011" not in f: gone.append(("అక్షరాస్యత, పని", "literacy, work"))
        body += "<div id=n hidden>" + self.numbers(u, skip, vague, used)
        if gone:
            body += f"<p id={self.label('v', 'సమాచారం లేదు: ' + ', '.join(g[0] for g in gone), 'No data: ' + ', '.join(g[1] for g in gone))}>"
        body += "</div>"
        body += self.near(m["centre"] if vague else u["centre"], 6, used, vague)
        body += "".join(self.problem_part(x, used) for x in (uid, m["id"]))
        if not vague:
            body += self.neighbours(u)
        self.village_sources.update(used)
        # The links of the sources stand on one common page: repeated 17,957 times they would take 8 MB.
        self.write(out, f"v/{num(uid)}", self.titles(u, [d, m]), "; ".join(brief) + "." if brief else te[0], self.picture(m["id"]), body + f"<p><a href={up}places/sources/>{two('ఆధారాలు', 'Sources')}</a>", True)

    def house_group(self, uid: str, used: list[str]) -> list[tuple]:
        r = self.houses.get(uid)
        if not r or not r[3]: return []
        used.append("src:google-buildings-2023"); name = self.src("src:google-buildings-2023")
        rows = [("2016 నాటికి", "By 2016", group(r[1]), ""), ("2019 నాటికి", "By 2019", group(r[2]), "")] if r[6] != 1 else []
        rows.append(("2023 నాటికి", "By 2023", group(r[3]), "")); unclear = round(r[4] * 100)
        if r[6] != 1 and unclear >= (5 if uid[0] == "v" else 1):
            rows.append(("మొదటి సంవత్సరం స్పష్టంగా లేనివి; అన్ని సంవత్సరాల్లో లెక్కించాం", "First year not clear, counted in every year", f"{unclear}%", ""))
        return [((f"ఉపగ్రహ చిత్రాల్లో కనిపించిన భవనాలు, షెడ్లతో సహా · {name} 2023 · {KIND['estimated'][0]}", f"Buildings, sheds too, seen in satellite pictures · {KIND['estimated'][1]}"), rows)]

    def numbers(self, u: dict, skip: list[str], vague: bool, used: list[str]) -> str:
        """All figures of a village."""
        uid = u["id"]; f = self.facts.get(uid, {}); groups: list[tuple] = []
        near = lambda v: "&lt;1" if v < 1 else str(int(v + .5))
        if not vague:
            top, mine = self.reach_head.get(self.M[u["parent"]]["parent"]), self.reach.get(uid)
            rows = [(label.get("te") or "", label["en"], round(mine[kind][0]), "") for kind, label in top["kinds"].items() if isinstance(mine.get(kind), list) and mine[kind] and isinstance(mine[kind][0], (int, float)) and isinstance(label, dict) and label.get("en")] if top and isinstance(mine, dict) else []
            if rows:
                used.append(top.get("source", "src:osm")); te, e = date(top["as_of"])
                groups.append(((f"కారులో ఎన్ని నిమిషాలు; ట్రాఫిక్ లేనప్పుడు; మా మ్యాప్‌కు తెలిసిన వాటిలో అన్నిటికంటే దగ్గరిది · {te} · {KIND['estimated'][0]}. అత్యవసరమైతే 108కి లేదా 112కి ఫోన్ చేయండి", f"Minutes by car, no traffic; nearest known to our map · {e} · {KIND['estimated'][1]}. In an emergency call 108 or 112"), rows))
            if u.get("area_km2"):
                used.append("src:osm"); groups.append((None, [("విస్తీర్ణం, చ.కి.మీ. (OpenStreetMap 2026, అంచనా)", "Area on the map, km², estimated", number(u["area_km2"], "0.0"), "")]))
            groups += self.house_group(uid, used)
        for k in sorted(f, key=lambda k: (k.endswith("_2011"), k in CASTE, self.order[k])):
            if k in skip: continue
            m = self.metrics[k]; sids = (m.get("sources_by_level") or {}).get("village") or [m["source"]]; used += sids
            head = VILLAGE_HEAD[k] if k in VILLAGE_HEAD and (k != "tap_water" or m["as_of"] == "2026-12-22") else self.head_of(m, {}, sids, k)
            if not groups or groups[-1][0] != head: groups.append((head, []))
            unit, form = m["unit"], m.get("format", "0"); other = self.facts.get(u["parent"], {}).get(k) if unit in RATES else None
            show = near if k.startswith("km_") else lambda v: value(v, unit, form, k).split(" ")[0]
            ute, uen = (", కి.మీ.", ", km") if k.startswith("km_") else (", నిమిషాలు", ", minutes") if unit == "min" else ("", "")
            groups[-1][1].append(((m["label"].get("te") or "") + ute, m["label"]["en"] + uen, show(f[k]["value"]), show(other["value"]) if other else ""))
        return self.flat("v", groups)

    def link_list(self, units: list[dict], up: str) -> list[str]:
        return [f"<li><a href={up}{u['id'][0]}/{num(u['id'])}/>{self.both(u)}</a>" for u in units]

    def with_list(self, out: Path, u: dict, chain: list[dict], line: str, pic: str | None, body: str, tail: str, head: str, units: list[dict]) -> None:
        """The list stands on the page if there is room, otherwise on pages of its own: <code>/2/, <code>/3/ ..."""
        rel = f"{u['id'][0]}/{num(u['id'])}"; titles = self.titles(u, chain)
        items = self.link_list(units, "../../")
        room = LIMIT - 200 - len((body + tail + head + CSS + line + " ".join(titles) * 2).encode()) - 1100
        if sum(len(i.encode()) for i in items) <= room:
            self.write(out, rel, titles, line, pic, body.replace(LIST_AT, "#list") + head.replace("<h2>", "<h2 id=list>", 1) + "<ul>" + "".join(items) + "</ul>" + tail); return
        parts: list[list] = [[]]; size = 0
        for x, i in zip(units, self.link_list(units, "../../../")):
            n = len(i.encode())
            if size + n > LIMIT - 3400:
                parts.append([]); size = 0
            parts[-1].append((x, i)); size += n
        span = lambda p: f"{self.name(p[0][0])[1]} – {self.name(p[-1][0])[1]}"
        body = body.replace(LIST_AT, "2/" if len(parts) == 1 else "#list") + head.replace("<h2>", "<h2 id=list>", 1) + "<ul>" + "".join(f"<li><a href={k}/>{two('జాబితా', 'List')}: <span lang=en>{span(p)}</span></a>" for k, p in enumerate(parts, 2)) + "</ul>"
        self.write(out, rel, titles, line, pic, body + tail)
        for k, p in enumerate(parts, 2):
            more = " · ".join(f"<a lang=en href=../{j}/>{span(q)}</a>" for j, q in enumerate(parts, 2) if j != k)
            self.write(out, f"{rel}/{k}", [titles[0] + f" {k}"] + titles[1:], line, pic,
                       self.crumbs(u["id"], chain + [u], "../../../") + head + "<ul>" + "".join(i for _, i in p) + "</ul><p>" + more)

    def note_part(self, notes: list[str]) -> str:
        return "<p>" + "<br>".join(f"<sup>{i}</sup> {n}" for i, n in enumerate(notes, 1)) if notes else ""

    def mandal(self, out: Path, u: dict) -> None:
        uid, used, up = u["id"], ["src:lgd"], "../../"
        d = self.D[u["parent"]]; f = self.facts.get(uid, {}); kids = self.children[uid]; h = self.houses.get(uid)
        te, e = [], []
        if "population_estimate" in f:
            n = group(f["population_estimate"]["value"]); te.append(f"సుమారు {n} మంది (2025, మా అంచనా)"); e.append(f"about {n} people (2025, our estimate)")
        elif "population_2011" in f:
            n = group(f["population_2011"]["value"]); te.append(f"2011 జనాభా లెక్కల ప్రకారం {n} మంది"); e.append(f"{n} people in the census of 2011")
        te.append(f"గ్రామాలు: {len(kids)}"); e.append(f"villages: {len(kids)}")
        if h and h[3]:
            te.append(f"2023 ఉపగ్రహ చిత్రాల్లో {group(h[3])} భవనాలు (షెడ్లతో సహా)"); e.append(f"{group(h[3])} buildings, sheds too, in satellite pictures of 2023")
        line_te, line_en = "; ".join(te) + ".", "; ".join(e) + "."
        body = self.crumbs(uid, [d], up) + self.headline(u) + f"<p>{line_te}<p lang=en>{line_en[0].upper() + line_en[1:]}" + self.big_link(uid, up) + f"<p><a href={LIST_AT}>{two('ఈ మండలంలోని గ్రామాలు', 'Villages of this mandal')}: {len(kids)}</a>"
        numbers, notes = self.rows(uid, d["id"], used)
        body += (f"<div id=n hidden>{numbers}</div>" if numbers else "") + self.note_part(notes)
        body += self.none_line(uid, f, h)
        towns = [t for t in self.children[d["id"] + "t"] if t.get("mandal") == uid]
        town = f"<p>{LEVEL['t'][0]} {en('Town')}: " + ", ".join(f"<a href={up}t/{num(t['id'])}/>{self.both(t)}</a>" for t in towns) if towns else ""
        for most in (6, 3, 1):                  # fewer projects only where the page would grow too large
            here = list(used)
            rest = self.near(u["centre"], most, here, True) + self.problem_part(uid, here) + town
            self.with_list(out, u, [d], line_te, self.picture(uid), body + rest, self.source_list(here), f"<h2>{two('గ్రామాలు', 'Villages')}: {len(kids)}</h2>", kids)
            if self.pages[f"m/{num(uid)}"] <= LIMIT:
                break

    def none_line(self, uid: str, f: dict, h) -> str:
        gone = [(m["label"].get("te") or m["label"]["en"], m["label"]["en"]) for k, m in self.metrics.items() if k in ("population_2011", "literacy_2011", "tap_water", "schools", "health_centres") and k not in f]
        if not h: gone.append(self.no_houses(uid))
        return "<p>" + two("సమాచారం లేదు: " + ", ".join(g[0] for g in gone), "No data: " + ", ".join(g[1] for g in gone)) if gone else ""

    def district(self, out: Path, u: dict) -> None:
        uid, used, up = u["id"], ["src:lgd"], "../../"
        f = self.facts.get(uid, {}); kids = self.children[uid]; towns = self.children[uid + "t"]
        villages = sum(len(self.children[m["id"]]) for m in kids)
        te, e = [], []
        if "population" in f:
            n = group(f["population"]["value"]); te.append(f"సుమారు {n} మంది (అక్టోబర్ 2025, రాష్ట్రం వేసిన అంచనా)"); e.append(f"about {n} people (October 2025, projection of the state)")
        te += [f"మండలాలు: {len(kids)}", f"గ్రామాలు: {group(villages)}"]; e += [f"mandals: {len(kids)}", f"villages: {group(villages)}"]
        if "income_per_person" in f:
            n = group(f["income_per_person"]["value"]); te.append(f"తలసరి వార్షిక ఆదాయం: ₹{n} (2025-26, ముందస్తు అంచనా)"); e.append(f"income per person and year: ₹{n} (2025-26, advance estimate)")
        line_te, line_en = "; ".join(te) + ".", "; ".join(e) + "."
        body = self.crumbs(uid, [], up) + self.headline(u)
        if u.get("headquarters"):
            used.append("src:wikipedia-units"); hq = u["headquarters"]
            body += f"<br>{two('జిల్లా కేంద్రం', 'Headquarters')}: {escape(hq.get('te') or '', quote=False)} {en(escape(hq['en'], quote=False))}"
        body += f"<p>{line_te}<p lang=en>{line_en[0].upper() + line_en[1:]}" + self.big_link(uid, up)
        part, mine = self.rows(uid, None, used)
        lists = f"<h2>{two('మండలాలు', 'Mandals')}: {len(kids)}</h2><p>" + " · ".join(f"<a href={up}m/{num(x['id'])}/>{self.both(x)}</a>" for x in kids)
        if towns:
            lists += f"<h2>{two('పట్టణాలు', 'Towns')}: {len(towns)}</h2><p>" + " · ".join(f"<a href={up}t/{num(x['id'])}/>{self.both(x)}</a>" for x in towns)
        # All numbers of a district do not fit beside its lists: they stand on a page of their own.
        mine_used: list[str] = ["src:lgd"] + (["src:wikipedia-units"] if u.get("headquarters") else [])
        link = f"<p><a class=b href=2/>{two('జిల్లా లెక్కలన్నీ ఒకే పట్టికలో', 'All numbers of the district: table')}</a>"
        pic = self.picture(uid)
        for most in (6, 5, 4):                  # fewer projects only where the page would grow too large
            here = list(mine_used); rest = self.in_district(uid, most, here) + self.problem_part(uid, here)
            self.write(out, f"d/{num(uid)}", self.titles(u, []), line_te, pic, body + link + lists + rest + self.source_list(here + ["src:des-ddp-2025"]))
            if self.pages[f"d/{num(uid)}"] <= LIMIT: break
        self.write(out, f"d/{num(uid)}/2", self.titles(u, []) + ["లెక్కలు"], line_te, pic, self.crumbs(uid, [u], "../../../") + (f"<div id=n hidden>{part}</div>" if part else "") + self.note_part(mine)
                   + self.none_line(uid, f, self.houses.get(uid)) + self.source_list(used))

    def town(self, out: Path, u: dict) -> None:
        uid, used, up = u["id"], ["src:lgd"], "../../"
        d = self.D[u["parent"]]; m = self.M.get(u.get("mandal")); f = self.facts.get(uid, {}); h = self.houses.get(uid)
        te, e = [], []
        if "population_2011" in f:
            n = group(f["population_2011"]["value"]); te.append(f"2011 జనాభా లెక్కల ప్రకారం {n} మంది"); e.append(f"{n} people in the census of 2011")
        if h and h[3]:
            te.append(f"2023 ఉపగ్రహ చిత్రాల్లో {group(h[3])} భవనాలు (షెడ్లతో సహా)"); e.append(f"{group(h[3])} buildings, sheds too, in satellite pictures of 2023")
        if not te:
            te.append("ఈ పట్టణం గురించి ఇంకా లెక్కలు లేవు"); e.append("No figures about this town yet")
        line_te, line_en = "; ".join(te) + ".", "; ".join(e) + "."
        chain = [d] + ([m] if m else [])
        body = self.crumbs(uid, chain, up) + self.headline(u)
        if isinstance(u.get("type"), dict):
            body += f" · {two(escape(u['type'].get('te') or '', quote=False), escape(u['type']['en'], quote=False))}"
        body += f"<p>{line_te}<p lang=en>{line_en}" + self.big_link(uid, up)
        numbers, notes = self.rows(uid, None, used)
        body += (f"<div id=n hidden>{numbers}</div>" if numbers else "") + self.note_part(notes)
        gone = [g for g, there in ((("2011 జనాభా లెక్కలు", "census 2011"), "population_2011" in f), (("భవనాలు", "buildings"), h)) if not there]
        if gone:
            body += "<p>" + two("సమాచారం లేదు: " + ", ".join(g[0] for g in gone), "No data: " + ", ".join(g[1] for g in gone))
        body += self.near(u["centre"], 6, used)
        self.write(out, f"t/{num(uid)}", self.titles(u, [d]), line_te, self.picture(m["id"] if m else None), body + self.source_list(used))

    def places(self, out: Path) -> None:
        line = f"ఆంధ్రప్రదేశ్: {len(self.D)} జిల్లాలు, {len(self.M)} మండలాలు, {group(len(self.V))} గ్రామాలు."
        body = (f"<h1>ఆంధ్రప్రదేశ్<br>{en('Andhra Pradesh')}</h1><p>{line}<br>{en(f'{len(self.D)} districts, {len(self.M)} mandals, {group(len(self.V))} villages.')}"
                f"<p><a class=b href=\"../#s=s:28&amp;lang=te\">3D మ్యాప్‌లో చూడండి</a><p><a class=b lang=en href=\"../#s=s:28\">See it in the 3D world</a>"
                f"<h2>{two('జిల్లాలు', 'Districts')}</h2><ul>" + "".join(self.link_list(sorted(self.D.values(), key=lambda u: u["name"]["en"]), "../")) + "</ul>" + self.source_list(["src:lgd"]))
        self.write(out, "places/sources", ["ఆధారాలు (Sources)"], "ఈ పేజీల్లోని లెక్కల ఆధారాలు.", None, self.source_page())
        self.write(out, "places", ["ఆంధ్రప్రదేశ్ (Andhra Pradesh)", "జిల్లాలు"], line, None, body)

    def run(self, out: Path) -> None:
        (out / "places").mkdir(parents=True, exist_ok=True)
        for d in self.D.values(): self.district(out, d)
        for m in self.M.values(): self.mandal(out, m)
        for t in self.T.values(): self.town(out, t)
        for v in self.V.values(): self.village(out, v)
        self.places(out)
        for kind, name in (("v", "p"), ("m", "m"), ("d", "d")): (out / f"places/{name}.css").write_text(self.style(kind), encoding="utf-8")
        if self.previews:
            for uid in [*self.D, *self.M]:
                if num(uid) in self.have:
                    shutil.copyfile(self.previews / f"{num(uid)}.jpg", out / uid[0] / num(uid) / "p.jpg")
        if self.public:
            urls = "".join(f"<url><loc>{escape(self.base)}/{p}/</loc></url>\n" for p in sorted(self.pages))
            (out / "sitemap-places.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n', encoding="utf-8")
            (out / "robots-places.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {self.base}/sitemap-places.xml\n", encoding="utf-8")


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("out", type=Path); a.add_argument("--base-url", required=True); a.add_argument("--data", type=Path, default=ROOT / "out")
    a.add_argument("--previews", type=Path); a.add_argument("--public", action="store_true")
    a.add_argument("--lean", action="store_true", help="village pages without the smaller census rows, if the site has to become smaller")
    o = a.parse_args(argv); t = time.time()
    if not re.match(r"https?://\S+$", o.base_url):
        a.error("--base-url must start with http:// or https://")
    atlas = Atlas(o.data, o.base_url, o.public, o.previews, o.lean); atlas.run(o.out)
    sizes = sorted(atlas.pages.items(), key=lambda x: -x[1]); total = sum(atlas.pages.values())
    print(f"{len(sizes)} pages, {total / 1e6:.1f} MB, largest {sizes[0][0]} {sizes[0][1]} bytes, {time.time() - t:.0f} s")
    for k in "dmtv":
        s = [n for p, n in sizes if p[0] == k]
        if s: print(f"  {k}: {len(s)} pages, mean {sum(s) // len(s)}, largest {s[0]} bytes")
    over = [p for p, n in sizes if n > LIMIT]
    if over:
        print(f"{len(over)} pages are over {LIMIT} bytes, for example {over[:5]}", file=sys.stderr)
    if over:
        print(f"::warning::{len(over)} plain pages are over the aim of {LIMIT} bytes")
    return 1 if any(n > (STOP_LIST if p == "places/sources" else STOP) for p, n in sizes) else 0


if __name__ == "__main__":
    raise SystemExit(main())
