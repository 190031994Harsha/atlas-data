"""How sure are we: one row for each data set, made at the moment of publishing from the published files (see pages.yml).

    python pipelines/open/trust.py --data out --out DIR [--now 2026-12-23T18:00:00Z]       after downloads.py, same DIR

Titles, checks and known gaps are written by hand in sets.json; dates, sources, coverage and counts are worked out here.
A set in sets.json: `covers` = ids of catalog entries (* allowed), `date` = text, or [file, path to a field] or [file, field, "span"] over all rows, `coverage` = names of COUNTS,
`gaps` may hold {numbers} from `numbers`; a gap with `if` appears only while that number is not zero.
Entries that no set covers never stand on the page one by one: they share one row, and the log names each of them.
"""
from __future__ import annotations
import argparse, fnmatch, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import downloads as dl  # noqa: E402
cc = dl.cc
HERE = Path(__file__).resolve().parent
T = dl.T
UNIT = {"districts": T("districts", "జిల్లాలు"), "mandals": T("mandals", "మండలాలు"), "villages": T("villages", "గ్రామాలు"), "towns": T("towns", "పట్టణాలు"), "states": T("states and territories", "రాష్ట్రాలు, కేంద్రపాలిత ప్రాంతాలు"),
        "projects": T("projects", "ప్రాజెక్టులు"), "pictures": T("sights with a picture", "చిత్రం ఉన్న చూడదగ్గ ప్రదేశాలు"), "te": T("villages with a Telugu name", "తెలుగు పేరు ఉన్న గ్రామాలు"), "pins": T("projects with a place on the map", "మ్యాప్‌లో స్థానం ఉన్న ప్రాజెక్టులు")}


def rows(x) -> list:
    return x if isinstance(x, list) else (x or {}).get("items") or (x or {}).get("projects") or (x or {}).get("months") or []


def warn(text: str) -> None:
    print(f"::warning::{text}")


class Counts:
    """Everything that is counted from the files. A file that is missing gives no number, never a zero."""
    def __init__(self, D: dl.Data, now: str):
        self.D, self.now, self.n, self.cover = D, now, {}, {}
        for step in (self.units, self.stats, self.projects, self.others, self.reach, self.promises, self.small, self.safety):
            try:
                step()
            except (OSError, KeyError, ValueError, TypeError, IndexError) as e:
                warn(f"counts of {step.__name__} are incomplete: {type(e).__name__}")

    def units(self):
        D, n = self.D, self.n
        d, m, t, v = D.units("districts"), D.units("mandals"), D.units("towns"), D.villages(); shared = [u["outline"] for u in m.values() if u.get("outline")]
        n |= {"districts": len(d), "mandals": len(m), "towns": len(t), "villages": len(v), "villages_no_telugu": sum(not u["name"].get("te") for u in v.values()),
              "villages_no_outline": sum("area_km2" not in u for u in v.values()), "villages_no_position": sum(bool(u.get("approximate")) for u in v.values()),
              "mandals_shared_outline": len(shared), "mandals_shared_outline_groups": len(set(shared))}
        self.cover |= {"names": (n["villages"] - n["villages_no_telugu"], n["villages"], "te"), "outlines": (n["villages"] - n["villages_no_outline"], n["villages"], "villages")}

    def stats(self):
        D, n = self.D, self.n; one = D.json("stats/metrics.json"); keys = {m["key"] for m in one}; extra = D.out / "stats/extra/index.json"
        if extra.exists():
            for f in json.loads(extra.read_text("utf-8")):
                x = json.loads((extra.parent / f).read_text("utf-8")); keys |= {m["key"] for m in x["metrics"]}
        n |= {"metrics": len(keys), "metrics_offered": 0}
        mat = {lv: cc.matrix(D.json(f"stats/matrix/{lv}.json")) for lv in ("district", "mandal", "town", "state")}
        have = lambda lv, k: sum(x is not None for x in mat[lv].get(k, {}).values())  # noqa: E731
        vill, tap = 0, 0
        for p in (D.out / "stats/unit/village").glob("*.json"):
            x = json.loads(p.read_text("utf-8")); at = [x["village_metrics"].index(k) for k in ("population_2011", "tap_water")]
            for v in x["villages"].values(): vill += v[at[0]] is not None; tap += v[at[1]] is not None
        n |= {"villages_no_census_2011": n["villages"] - vill, "mandals_no_population": n["mandals"] - have("mandal", "population_2011"), "mandals_no_estimate": n["mandals"] - have("mandal", "population_estimate")}
        own = official = 0
        for lv in ("district", "mandal", "town", "state"):
            for p in (D.out / f"stats/unit/{lv}").glob("*.json"):
                for f in json.loads(p.read_text("utf-8"))["facts"]: own += f["kind"] == "estimated"; official += f["kind"] == "official" and bool(f.get("method"))
        n |= {"values_worked_out_by_us": own, "values_official_but_own_sum": official}
        s = "s_population"
        self.cover |= {"census_villages": (vill, n["villages"], "villages"), "census_mandals": (have("mandal", "literacy_2011"), n["mandals"], "mandals"), "census_towns": (have("town", "population_2011"), n["towns"], "towns"),
                       "tap": (tap, n["villages"], "villages"), "estimate": (have("mandal", "population_estimate"), n["mandals"], "mandals"), "income": (have("district", "income_per_person"), n["districts"], "districts"),
                       "schools": (have("mandal", "schools"), n["mandals"], "mandals"), "health_centres": (have("mandal", "health_centres"), n["mandals"], "mandals"), "states": (have("state", s), len(mat["state"][s]), "states")}

    def projects(self):
        n = self.n; P = rows(self.D.json("projects/index.json")); y, m = int(self.now[:4]), int(self.now[5:7]); old = f"{y - 1 - (m <= 6)}-{(m - 6 - 1) % 12 + 1:02d}"
        n |= {"projects": len(P), "projects_not_on_map": sum(p.get("position") == "district" or not p.get("at") for p in P), "projects_no_telugu": sum(not p["name"].get("te") for p in P),
              "projects_status_older_18_months": sum((p.get("as_of") or p.get("status_as_of") or "9999")[:7] < old for p in P)}
        self.cover["pins"] = (n["projects"] - n["projects_not_on_map"], n["projects"], "pins")

    def others(self):
        D, n = self.D, self.n; S = list(D.src.values())
        n |= {"sources": len(S), "sources_data": sum(s["publish"] == "data" for s in S), "sources_figures": sum(s["publish"] == "figures" for s in S)}
        h = json.loads((D.out / "towns/houses/mandals.json").read_text("utf-8")); c = h["columns"].index("no_change"); bad = sum(bool(r[c]) for r in h["rows"])
        n |= {"mandals_first_year_unclear": bad}; self.cover |= {"first_year": (len(h["rows"]) - bad, n["mandals"], "mandals"), "towns_built": (sum(1 for x in dl.town_files(D) if not x["id"].startswith("t:x-") and any(f["key"] == "buildings_growth_since_2016" for f in x["facts"])), n["towns"], "towns")}
        s = rows(D.json("travel/sights.json")); self.cover["pictures"] = (sum(bool(x.get("picture")) for x in s), len(s), "pictures")

    def reach(self):
        n = self.n; known = 0
        for p in sorted((self.D.out / "reach").glob("villages-*.json")):
            x = json.loads(p.read_text("utf-8")); at = 2 + 3 * x["kinds"].index("care"); known += sum(k[0] == "v" and r[at] is not None for k, r in x["rows"].items())
        for k in self.D.json("reach/index.json")["kinds"]:
            if k.get("official"): n |= {f"reach_{k['id']}_known": k["mapped"], f"reach_{k['id']}_official": k["official"]}
        n["villages_no_minutes"] = n["villages"] - known; self.cover["minutes"] = (known, n["villages"], "villages")

    def promises(self):
        n = self.n; x = self.D.json("projects/check.json"); late, source = (x["columns"].index(k) for k in ("late", "source")); mine = [c for c in self.D.json("projects/invest.json")["cells"] if c["sec"] == "list"]
        n |= {"promise_rows": len(x["rows"]), "promise_no_months": sum(r[late] is None for r in x["rows"]), "promise_other_pages": sum(r[source].startswith("src:o-") for r in x["rows"]),
              "investments": sum(c["n"] for c in mine), "investments_checked": sum(c.get("checked") or 0 for c in mine), "investments_no_district": sum(c["n"] for c in mine if not c["district"])}

    def small(self):
        D, n = self.D, self.n; places = D.json("play/places.json")["places"].values()
        n |= {"nearest_post_offices": D.json("ask/near/index.json")["post"]["count"], "puzzle_places": len(places), "puzzle_places_no_telugu": sum(not p["name"].get("te") for p in places),
              "districts_power_known": len(D.json("report/index.json")["power"])}
        self.cover["school_sheets"] = (len(list((D.out / "play/school").glob("[0-9]*.json"))), n["districts"], "districts")

    def safety(self):
        storms = self.D.json("safety/tracks.json")["storms"]; self.n |= {"storms": len(storms), "storms_no_wind": sum(s["top_kmh"] is None for s in storms)}


def source_row(s: dict) -> dict:
    return {**{k: s[k] for k in ("id", "title", "publisher", "url", "licence", "publish")}, "retrieved": s["retrieved_at"]}


def day(D: dl.Data, spec) -> str:
    if isinstance(spec, str): return spec
    try:
        x = D.json(spec[0])
        if len(spec) > 2: d = sorted(str(r[spec[1]])[:7] for r in rows(x) if r.get(spec[1])); return f"{d[0]}/{d[-1]}"
        for k in spec[1].split("."): x = x[k]
        return str(x)
    except (OSError, KeyError, ValueError, TypeError, IndexError):
        warn(f"no date in {spec[0]}"); return ""


def newcomers(D: dl.Data, new: list, now: str) -> dict:
    """One row for all files that nobody has described yet. "Today" is said only if it is true."""
    n = len(new); built = sorted({str(c["built_at"])[:10] for c in new if c.get("built_at")}); today = bool(built) and built[0] == now[:10]
    title = T(f"New{' today' if today else ''}, not yet described: {n} file{'s' if n > 1 else ''}", f"{'ఈ రోజు ' if today else ''}కొత్తగా వచ్చినవి, వివరణ ఇంకా లేదు: {n} {'ఫైళ్లు' if n > 1 else 'ఫైల్'}")
    ids = dict.fromkeys(s for c in new for s in c.get("sources", []) if s in D.src)
    return {"id": "not-described", "group": "map", "title": title, "what": T("New data is shown in the atlas before its text for this page is written.", "కొత్త సమాచారం అట్లాస్‌లో ముందే కనిపిస్తుంది; ఈ పేజీకి దాని వివరణ తర్వాత రాస్తాం."), "date": "",
            **({"built": built[-1]} if built else {}), "sources": [source_row(D.src[s]) for s in ids], "coverage": [], "checked": None, "gaps": [], "files": []}


def make(out: Path, to: Path, now: str) -> dict:
    D = dl.Data(out); C = Counts(D, now); hand = json.loads((HERE / "sets.json").read_text("utf-8")); down = json.loads((to / "downloads.json").read_text("utf-8")) if (to / "downloads.json").exists() else {"files": []}
    if (out / "catalog.json").exists(): cat = D.json("catalog.json")["files"]
    else: cat = [i for p in sorted((out / "catalog.d").glob("*.json")) for i in json.loads(p.read_text("utf-8"))]
    offered = {f["file"] for f in down["files"]}; cols = {re.sub(r"_percent$", "", c["name"]) for f in down["files"] for c in f["columns"]}
    try: C.n["metrics_offered"] = sum(m["key"] in cols and not dl.HIDDEN_METRICS.get(m["key"]) for m in D.json("stats/metrics.json"))
    except (OSError, KeyError): pass
    sets, seen = [], set()
    for h in hand:
        mine = [c for c in cat if any(fnmatch.fnmatchcase(c["id"], g) for g in h["covers"])]; seen |= {c["id"] for c in mine}
        if h["covers"] and not mine: warn(f"set {h['id']} covers nothing in the catalogue, left out"); continue
        ids = h.get("sources") or list(dict.fromkeys(s for c in mine for s in c.get("sources", [])))
        for s in ids:
            if s not in D.src: warn(f"set {h['id']}: source {s} is not in sources.csv")
        gaps = []
        for g in h["gaps"]:
            if "if" in g and not C.n.get(g["if"]): continue
            need = set(re.findall(r"\{(\w+)\}", g["en"] + g.get("te", "")))
            if need - C.n.keys(): warn(f"set {h['id']}: a gap without its number"); continue
            gaps.append({k: re.sub(r"\{(\w+)\}", lambda q: f"{C.n[q[1]]:,}", g[k]) for k in ("en", "te") if k in g})
        built = max((c.get("built_at", "")[:10] for c in mine), default="")
        sets.append({"id": h["id"], "group": h["group"], "title": h["title"], "what": h["what"], "date": day(D, h["date"]), **({"built": built} if built else {}),
                     "sources": [source_row(D.src[s]) for s in ids if s in D.src], "coverage": [{"have": C.cover[k][0], "of": C.cover[k][1], "unit": UNIT[C.cover[k][2]]} for k in h.get("coverage", []) if k in C.cover],
                     "checked": h["checked"], "gaps": gaps, "files": [f for f in h.get("files", []) if f in offered]})
    for f in sorted(offered - {f for s in sets for f in s["files"]}): warn(f"file {f} belongs to no set")
    new = [c for c in cat if c["id"] not in seen]
    for c in new: warn(f"catalogue entry {c['id']} belongs to no set in sets.json: counted in the row of new files")
    if new: sets.append(newcomers(D, new, now))
    trust = {"made_at": now, "sets": sets, "numbers": C.n}
    to.mkdir(parents=True, exist_ok=True); (to / "trust.json").write_text(json.dumps(trust, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"{len(sets)} sets for {len(cat)} catalogue entries"); print(json.dumps(C.n))
    return trust


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--data", type=Path, required=True); a.add_argument("--out", type=Path, required=True); a.add_argument("--now", default=dl.utc()); o = a.parse_args()
    make(o.data.resolve(), o.out, o.now)
