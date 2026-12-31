"""Everything that is worked out from the entries, after all of them are complete: ids, lateness, breaks, pace, groups, and the files made from them."""
import csv, io, json, re, shutil
from collections import Counter, defaultdict
from pathlib import Path

DATA = Path(__file__).parent / "data"
TODAY = "2026-12-23"
FALL, JUMP, STILL, YEAR = 1, 15, 5, 12  # a percent that falls by more than FALL or rises by more than JUMP points between neighbouring reports is a restated figure
LAST = max(s[0] for r in json.loads((DATA / "mospi_ap.json").read_text("utf-8")) for s in r["series"])  # newest report of the ministry that has been read
SES = "src:ap-ses-2024-25"
ST, MO, POP = "src:ap-projects-2026-11", f"src:mospi-{LAST}", "src:des-ddp-2025"
SHOWN = {"en": "687 of the 714 rows of the state's list are shown; 27 were left out by the rules of this atlas or as a double.", "te": "ప్రభుత్వ జాబితాలోని 714 వరుసల్లో 687 ఇక్కడ ఉన్నాయి; 27 ఈ అట్లాస్ నియమాల వల్ల లేదా రెండుసార్లు రావడం వల్ల చూపలేదు."}
EN = "January February March April May June July August September October November December".split()
TE = "జనవరి ఫిబ్రవరి మార్చి ఏప్రిల్ మే జూన్ జూలై ఆగస్టు సెప్టెంబర్ అక్టోబర్ నవంబర్ డిసెంబర్".split()
STAGE = {"announced": "announced", "approved": "approved", "preparation": "preparation", "construction": "building", "stalled": "approved", "partly_operating": "working", "operating": "working", "cancelled": None}


def number(day):
    p = day.split("-")
    return int(p[0]) * 12 + (int(p[1]) if len(p) > 1 else 12)  # a year alone means its December


def months(a, b):
    return number(b) - number(a)


def said(day):
    """2026-03 -> March 2026, in both languages."""
    p = day.split("-")
    return (f"{EN[int(p[1]) - 1]} {p[0]}", f"{p[0]} {TE[int(p[1]) - 1]}") if len(p) > 1 else (p[0], p[0])


def grouped(v):
    """1512878 -> 15,12,878"""
    whole, _, frac = f"{v:.2f}".rstrip("0").rstrip(".").partition(".")
    head, tail = whole[:-3], whole[-3:]
    return (re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", head) + "," if head else "") + tail + ("." + frac if frac else "")


def late(first, target, as_of, open_):
    """Months between the first promised date (else the date promised today) and the date promised today; if that has passed as well, up to the date of the report."""
    if not (first or target):
        return None
    first = first or target
    n = max(months(first, x) for x in (target, as_of if open_ else None, first) if x)
    return n if n > 0 else None


def passed(target, open_, as_of):
    """The date promised today lies before the month of the report and the work is not finished: then `late` is a lower bound. Dates that ran out after the report say nothing."""
    return bool(target and open_ and months(target, as_of) > 0)


def unfinished(e):
    pr = [p for p in e.get("progress") or [] if not p.get("what")]
    return e["status"] not in ("operating", "cancelled") and not (pr and pr[-1]["percent"] >= 100)


# --- ids that never move ----------------------------------------------------------------------------------------------------------
class Ids:
    """data/ids.json: id -> name in the source, district, kind (and crore, jobs for rows of the state's list, where one company has several rows). It only grows."""

    def __init__(self, path):
        self.path = path
        self.known = json.loads(path.read_text("utf-8")) if path.exists() else {}
        self.used = set()

    @staticmethod
    def of(e):
        out = {"name": e.get("official_name") or e["name"]["en"], "district": e.get("district"), "kind": e["kind"], "sec": e.get("sec")}
        if e.get("sec") == "list":
            out |= {k: v for k, v in (("crore", (e.get("money") or [{}])[0].get("crore")), ("jobs", (e.get("jobs") or [{}])[0].get("value"))) if v}
        return out

    def free(self, base):
        n, pid = 2, base
        while pid in self.used or pid in self.known:
            pid, n = f"{base}-{n}", n + 1
        return pid

    def fixed(self, e):
        pid = e["id"]
        if pid in self.used or (e.get("sec") != "list" and self.known.get(pid, {}).get("sec") == "list"):
            pid = self.free(pid)
        self.used.add(pid)
        return pid

    def assign(self, rows):
        """Rows of a list get the id they had, whatever their order. What is compared gets weaker from step to step."""
        rows, about = sorted(rows, key=lambda e: json.dumps(self.of(e), sort_keys=True)), {}
        for e in rows:
            about[id(e)] = self.of(e)
        left = rows
        for keys in (("name", "district", "kind", "crore", "jobs"), ("name", "district", "kind", "crore"), ("name", "district", "kind"), ("name", "district", "crore")):
            free = defaultdict(list)
            for pid, k in sorted(self.known.items()):
                if k.get("sec") == "list" and pid not in self.used:
                    free[tuple(k.get(x) for x in keys)].append((-(k.get("crore") or 0), pid))
            rest = []
            for e in sorted(left, key=lambda e: -(about[id(e)].get("crore") or 0)):
                hit = sorted(free.get(tuple(about[id(e)].get(x) for x in keys), []))
                if hit:
                    e["id"] = hit[0][1]
                    self.used.add(e["id"])
                    free[tuple(about[id(e)].get(x) for x in keys)].remove(hit[0])
                else:
                    rest.append(e)
            left = rest
        for e in left:
            e["id"] = self.free(e["id"])
            self.used.add(e["id"])

    def settle(self, items):
        double = [k for k, n in Counter(e["id"] for e in items).items() if n > 1]
        assert not double, f"ids used twice: {double}"
        for e in items:
            if e["id"] not in self.known:
                self.known[e["id"]] = self.of(e)

    def missing(self, items):
        return sorted(self.known.keys() - {e["id"] for e in items})

    def save(self):
        self.path.write_text("{\n" + ",\n".join(json.dumps(k) + ":" + json.dumps(v, ensure_ascii=False, separators=(",", ":")) for k, v in self.known.items()) + "\n}\n", "utf-8")


# --- progress ---------------------------------------------------------------------------------------------------------------------
def family(p):
    return re.sub(r"-\d{4}-\d{2}$", "", p["source"])


def course(progress):
    """(months with a restated percent, month since which nothing moved, pace). Nothing is computed across a break.
    A jump up is a restated figure only between neighbouring monthly reports of one series; between papers that lie further apart it is progress. A fall is always another count."""
    pts = sorted((p for p in progress if not p.get("what")), key=lambda p: number(p["date"]))
    breaks, tail = [], pts[:1]
    for a, b in zip(pts, pts[1:]):
        step = b["percent"] - a["percent"]
        monthly = family(a) == family(b) and months(a["date"], b["date"]) <= 3
        if step < -FALL or (monthly and step > JUMP):
            breaks.append(b["date"])
            tail = [b]
        else:
            tail.append(b)
    if not tail or tail[-1]["percent"] >= 100:
        return breaks, None, None
    last, k = tail[-1], len(tail) - 1
    while k and tail[k - 1]["percent"] == last["percent"]:
        k -= 1
    still = tail[k]["date"] if months(tail[k]["date"], last["date"]) >= STILL else None
    window = [p for p in tail if months(p["date"], last["date"]) <= YEAR]
    if months(window[0]["date"], last["date"]) < 3:  # papers far apart: from the one before, over its true months
        window = tail[-len(window) - 1:]
    n = months(window[0]["date"], last["date"])
    if len({family(p) for p in tail if number(p["date"]) >= number(window[0]["date"])}) > 1:  # a survey and a newspaper may count different things: no pace, no "unchanged"
        return breaks, None, None
    pace = {"points": round(last["percent"] - window[0]["percent"], 2), "months": n, "from": window[0]["date"], "to": last["date"]} if n >= 3 else None
    return breaks, still, pace


def cost_of(e, kinds=("revised", "sanctioned", "estimate", "announced")):
    return next((m for w in kinds for m in e.get("money") or [] if m["what"] == w), None)


def newest(e, what):
    rows = [m for m in e.get("money") or [] if m["what"] == what]
    return max(rows, key=lambda m: number(m["as_of"])) if rows else None


ORIGINAL = ("Original completion date", "Original cost")  # should never change: two statements of one ministry stand side by side, whatever lies between them
# Statements about different things (the whole dam and two of its parts; work for builders and jobs in the finished plant): each one is told in the timeline, none contradicts the other.
OTHER_THINGS = {("p:polavaram", "How far the main dam is"), ("p:arcelormittal-nippon-steel-plant", "Jobs")}
# The same disagreement a second time under another heading: the fuller one stays.
TWICE = {("p:renew-green-data-centre", "Investment"), ("p:renew-green-data-centre", "Investment in the data centre"), ("p:berger-paints-hindupur", "Investment"),
         ("p:mulapeta-port", "Date of opening"), ("p:kakinada-gateway-port", "End of the first phase"), ("p:kakinada-gateway-port", "Date promised today")}
SAME_TIME = 100  # days: one quarter and a few days between two reports


def day_number(d):
    y, m, dd = ([int(x) for x in d.split("-")] + [None, None])[:3]
    return y * 365.25 + ((m or 6.5) - 1) * 30.4 + (dd or 15)


def disagreements(e, who):
    """A disagreement needs two publishers who speak of about the same time. Everything else is history: it moves into the timeline with the date of its source."""
    keep = []
    for d in e.get("disagree") or []:
        if d["topic"]["en"] in ORIGINAL:
            keep.append(d)
            continue
        if (e.get("id"), d["topic"]["en"]) in TWICE:
            continue
        dated = [(day_number(day), v) for v in d["views"] if (day := who(v["source"])[1])]
        newest_ = max((n for n, _ in dated), default=0)
        now = [v for n, v in dated if newest_ - n <= SAME_TIME]
        if (e.get("id"), d["topic"]["en"]) not in OTHER_THINGS and len({who(v["source"])[0] for v in now}) > 1:
            keep.append({**d, "views": now})
        else:
            now = []
        shown = {(f["value"], f["source"]) for f in e.get("facts") or []}
        for v in d["views"]:
            source, topic, day = v["source"], d["topic"], who(v["source"])[1]
            if v in now or not day or source in (ST, MO) or any(s == source and isinstance(x, (int, float)) and v["text"]["en"].startswith(f"{x:,.0f}:") for x, s in shown):
                continue  # still a view, undated, or already a figure of the entry
            text = {k: f"{topic[k]}{'' if topic[k].endswith('?') else ':'} {v['text'][k]}" for k in ("en", "te") if topic.get(k) and v["text"].get(k)}
            e["timeline"].append({"date": day, "type": "other", "text": text, "source": source})
    e["disagree"] = keep
    return keep



def tell_apart(items):
    """Several rows of the state's list with one name in one district are several projects of the paper (it numbers and counts each): the name gets what differs, the amount, else the number of the row."""
    same = defaultdict(list)
    for e in items:
        if e["sec"] == "list":
            same[e["district"], re.sub(r"\bplant\b|[^a-z0-9]", "", e["name"]["en"].lower())].append(e)
    for rows in same.values():
        if len(rows) < 2:
            continue
        sums = [amount(e)[0] for e in rows]
        for i, e in enumerate(sorted(rows, key=lambda e: e["id"])):
            c = amount(e)[0]
            en, te = (f"₹{grouped(c)} crore", f"₹{grouped(c)} కోట్లు") if c and sums.count(c) == 1 else (f"entry {i + 1} of {len(rows)}", f"{len(rows)}లో {i + 1}వ నమోదు")
            e["name"] = {k: f"{v} ({en if k == 'en' else te})" for k, v in e["name"].items()}


PRESS = re.compile(r"deccanchronicle|thehindu|hansindia|newsmeter|thenewsminute|timesofindia|indianexpress|etvbharat|telugubulletin|southfirst|m9-news|wikipedia|hyderabadmail|patrika|sakshi|eenadu|gulte|businessworld|telanganatoday|yourstory", re.I)


def press_only(e):
    """Contract, section 6: `high` needs an official or a company's own document."""
    found = set(re.findall(r'"source": "(src:[^"]+)"', json.dumps(e)))
    return bool(found) and all(PRESS.search(s) for s in found)


PART = re.compile(r"\b(?:lining|feeder|branch|phase|stage|package|section|second|one of|part of)\b", re.I)
EARLY = re.compile(r"\bfoundation stone\b|\bwork(?:s)? (?:began|begins|starts?)\b|\bconstruction (?:began|begins|starts?)\b", re.I)
CITY = {"d:520": ("Visakhapatnam", "విశాఖపట్నం")}  # district -> its city, where a text says only "in the city"
AS_OF = "2026-12-31"  # last day of reading
WHEN = r"((?:\d{1,2} )?(?:" + "|".join(EN) + r") 20\d\d)"
DUE = re.compile(rf"\b(?:for|by|names?|named) {WHEN}|\bIn {WHEN} [^.]*\b(?:was|were) due\b")
TOLD = re.compile(r"\bno (?:newer |later )?(?:report|page|date)\b|\bfound\b|\bconfirms?\b", re.I)


def several(items):
    """The state's paper prints "Multi District": such a sum is never counted in one district, wherever a first plant stands."""
    for e in items:
        if e.get("sec") == "list" and any(f["key"] == "area" and f["value"] == "several districts" for f in e.get("facts") or []):
            e["district"] = None
            e.pop("districts", None)


def begun(e):
    """A later stone for a part is no start of the whole when an earlier start is known."""
    rows = e.get("timeline") or []
    for t in rows:
        if t["type"] == "started" and PART.search(t["text"]["en"]) and any(x["date"] < t["date"][:len(x["date"])] and (x["type"] == "started" or EARLY.search(x["text"]["en"])) for x in rows):
            t["type"] = "milestone"


def add_text(e, key, en, te):
    old = e.get(key) or {}
    if en not in old.get("en", ""):
        e[key] = {**old, "en": " ".join(x for x in (old.get("en"), en) if x), "te": " ".join(x for x in (old.get("te"), te) if x)}


def little_spent(e):
    """Listed as completed although under half of the cost is spent: the figures stand side by side, without a guess at the reason."""
    c, s, t = cost_of(e, ("revised", "sanctioned")), newest(e, "spent"), e.get("target") or {}
    if not (e.get("completed") and c and s and s["crore"] < c["crore"] / 2):
        return
    later = t.get("first_target") and months(e.get("completed_on") or e["completed"], t["first_target"]) > 0
    d = said(t["first_target"][:7]) if later else None
    add_text(e, "today", f"The same report gives ₹{grouped(s['crore'])} crore spent of a cost of ₹{grouped(c['crore'])} crore" + (f", and {d[0]} as the original completion date." if later else "."),
             f"అదే నివేదికలో ₹{grouped(c['crore'])} కోట్ల వ్యయంలో ₹{grouped(s['crore'])} కోట్లు ఖర్చయినట్లు ఉంది" + (f"; అసలు గడువు {d[1]}." if later else "."))


def lapsed(e):
    """What was planned for a day that is over, and the survey's year of completion when it is over."""
    if e["status"] in ("operating", "cancelled"):
        return
    text = (e.get("future") or {}).get("en", "")
    if text and not TOLD.search(text):
        for m in DUE.finditer(text):
            *day, month, year = (m[1] or m[2]).split()
            when = f"{year}-{EN.index(month) + 1:02d}"
            if when <= AS_OF[:7] and not (day and f"{when}-{int(day[0]):02d}" >= AS_OF):
                en, te = said(when)
                end = said(AS_OF[:7])
                n = int(AS_OF[8:])
                add_text(e, "future", f"No report was found by {n} {end[0]} that the plan for {en} was met.", f"{te} నాటికి అనుకున్నది జరిగినట్లు {end[1]} {n} వరకు నివేదిక దొరకలేదు.")
                break
    t, pr = e.get("target") or {}, [p for p in e.get("progress") or [] if not p.get("what")]
    if not e.get("today") and t.get("source") == SES and len(t["date"]) == 4 and t["date"] < AS_OF[:4]:
        done = pr[-1]["percent"] if pr else None
        en, te = said(e["status_as_of"][:7])
        e["today"] = {"en": f"The state's survey ({en}) gives " + (f"{done:g}% of the work done and " if done is not None else "") + f"{t['date']} as the completion year. That year has passed; we have no newer report.",
                      "te": f"రాష్ట్ర సర్వే ({te}) ప్రకారం " + (f"{done:g}% పని పూర్తయింది; " if done is not None else "") + f"పూర్తి కావాల్సిన సంవత్సరం {t['date']}. ఆ గడువు దాటిపోయింది; కొత్త నివేదిక మా దగ్గర లేదు."}


def named_city(e):
    city = CITY.get(e.get("district"))
    for k in ("today", "future"):
        t = e.get(k)
        if city and t and re.search(r"\bin the city\b", t["en"]) and city[0] not in t["en"]:
            e[k] = {**t, "en": re.sub(r"\bin the city\b", "in " + city[0], t["en"], count=1), "te": re.sub(r"\bనగరంలో", city[1] + "లో", t.get("te", ""), count=1)}


def survey_percent(e):
    """A percent alone says neither of what nor when."""
    for t in e.get("timeline") or []:
        m = re.fullmatch(r"The state's survey gives ([\d.]+)%", t["text"]["en"])
        if m:
            en, te = said(t["date"][:7])
            t["text"] = {"en": f"The state's survey gives {m[1]}% of the work done ({en})", "te": f"రాష్ట్ర సర్వే ప్రకారం {m[1]}% పని పూర్తి ({te})"}


SURVEY = "src:ap-ses-2024-25"


def one_name(e):
    """One authority, one spelling: the full name with the short one behind it."""
    if e.get("promoter"):
        e["promoter"] = re.sub(r"^Government of Andhra Pradesh \(APCRDA\)|^(?:Andhra Pradesh )?Capital Region Development Authority(?: \(APCRDA\))?|^APCRDA\b", "Andhra Pradesh Capital Region Development Authority (APCRDA)", e["promoter"])
        e["promoter"] = e["promoter"].replace("; builder Larsen", "; builder: Larsen")


def run(items, who):
    for e in items:  # an entry of the survey that carries no source of its own names the survey: no entry without a paper
        if e["sec"] == "state" and '"source": "src:' not in json.dumps(e):
            e["status_source"] = SURVEY
    several(items)
    for e in items:
        for step in (begun, little_spent, lapsed, named_city, survey_percent, one_name):
            step(e)
    for e in items:
        if e.get("confidence") == "high" and press_only(e):
            e["confidence"] = "medium"
    also = json.loads((DATA / "also.json").read_text("utf-8"))
    groups = json.loads((DATA / "groups.json").read_text("utf-8"))
    for e in items:
        disagreements(e, who)
        for k in ("forecast", "late_months", "passed", "breaks", "still_since", "pace"):
            e.pop(k, None)
        open_, t = unfinished(e), e.get("target") or {}
        done = next((x["date"] for x in e.get("timeline") or [] if x["type"] == "completed"), None)
        if e.get("completed"):
            done = e.get("completed_on")  # only a day of completion that the report prints
        e["late_months"] = late(t.get("first_target"), t.get("date") if open_ or not done else done, e["status_as_of"], open_) if t.get("date") and not ((e.get("completed") or e["status"] == "operating") and not done) else None  # finished on a day that no paper names: no lateness
        e["passed"] = passed(t.get("date"), open_, e["status_as_of"]) or None
        e["breaks"], e["still_since"], e["pace"] = course(e.get("progress") or [])
        if not open_:
            e["still_since"] = e["pace"] = None
        for m in e.get("money") or []:
            if m["what"] == "spent":
                c = cost_of(e)
                m.pop("of", None)
                if c:
                    m["of"] = {k: c[k] for k in ("crore", "what", "as_of", "source")}
        e["also"] = list(dict.fromkeys(e.get("also", []) + also.get(e["id"], [])))
        e["group"] = next((g for g, x in groups.items() if re.fullmatch(x["match"], e["id"][2:])), None)


# --- files ------------------------------------------------------------------------------------------------------------------------
COLUMNS = ["id", "first", "target", "late", "approved", "cost", "spent", "percent", "still_since", "pace", "pace_months", "as_of", "page", "changes", "at_least", "source", "completed", "first_other"]


def other_first(e):
    """The other original date where the ministry's reports give more than one (topic "Original completion date"): the latest of them."""
    months_ = "January February March April May June July August September October November December".split()
    first, found = (e.get("target") or {}).get("first_target"), set()
    for d in e.get("disagree") or []:
        if d["topic"]["en"] == "Original completion date":
            for v in d["views"]:
                if m := re.search(r"(" + "|".join(months_) + r") (\d{4})$", v["text"]["en"]):
                    found.add(f"{m[2]}-{months_.index(m[1]) + 1:02d}")
    return max(found - {first}, default=None)


def check_row(e):
    t, pr = e.get("target") or {}, [p for p in e.get("progress") or [] if not p.get("what")]
    spent, pace, page = newest(e, "spent"), e.get("pace") or {}, e.get("page")
    approved, cost = cost_of(e, ("sanctioned",)), cost_of(e, ("revised", "sanctioned", "estimate"))
    if e["sec"] == "list" and not e.get("checked") or not (t.get("date") or pr or spent):
        return None  # the state's list itself gives no dates and no progress
    src = pr[-1]["source"] if pr else spent["source"] if spent else t["source"]
    v = {"id": e["id"], "first": t.get("first_target"), "target": t.get("date"), "late": e.get("late_months"), "approved": approved and approved["crore"], "cost": cost and cost["crore"], "spent": spent and spent["crore"],
         "percent": pr[-1]["percent"] if pr else None, "still_since": e.get("still_since"), "pace": pace.get("points"), "pace_months": pace.get("months"), "as_of": e["status_as_of"], "page": page[0] if page and e["sec"] == "central" else None,
         "changes": len(e["date_changes"]) if "date_changes" in e else None, "at_least": 1 if e.get("passed") else 0, "source": src, "completed": e.get("completed"), "first_other": other_first(e)}
    return [v[c] for c in COLUMNS]


def index_row(e):
    pr, t, c = e.get("progress") or [], e.get("target") or {}, cost_of(e)
    first_of = lambda k: next((x["date"] for x in e["timeline"] if x["type"] == k), None)  # noqa: E731
    if e["sec"] == "list":  # the sum of the state's own list, so that rows and totals agree; other sums stand in the card
        c = cost_of(e, ("announced",)) or c
    # the paper under the sum of this row (else of its stage): the app names it and never infers one
    known = lambda rows: next((x["source"] for x in reversed(rows or []) if x.get("source") and "wikipedia" not in x["source"]), None)  # noqa: E731
    paper = (c or {}).get("source") or e.get("status_source") or known(pr) or known(e.get("timeline")) or known(e.get("facts")) or known(e.get("money")) or t.get("source") or known([e.get("future") or {}])
    row = {"id": e["id"], **({"paper": paper} if e["sec"] != "list" and paper else {}), "name": e["name"], "kind": e["kind"], "status": e["status"], "at": e["at"], "position": e["position"], "district": e["district"], "percent": pr[-1]["percent"] if pr else None, "crore": c and c["crore"],
           "target": t.get("date"), "late_months": e.get("late_months") if e["status"] not in ("operating", "cancelled") else None, "confidence": e["confidence"], "sec": e["sec"], "as_of": e["status_as_of"], "start": first_of("started"), "done": e.get("completed_on") if e.get("completed") else first_of("completed"), "completed": e.get("completed"), "first": t.get("first_target"),
           "steps": sorted({int(s["by"][:4]) for s in e.get("steps") or []}) or None, "word": e.get("word"), "flag": e.get("flag"), "passed": e.get("passed"), "checked": e.get("checked"), "group": e.get("group"), "districts": e.get("districts"), "also": e.get("also") or None}
    return {k: v for k, v in row.items() if v is not None or k in ("at", "district")}


def stage(e):
    s = STAGE[e["status"]]
    return s


def amount(e):
    """Crore and jobs; for the state's list always what was announced."""
    if e["sec"] == "list":
        c = cost_of(e, ("announced",))
        return (c and c["crore"]), next((j["value"] for j in e.get("jobs") or [] if j["what"] == "announced"), None)
    c = cost_of(e, ("revised", "sanctioned"))
    return (c and c["crore"]), None


def tidy(x):
    return round(x, 2)


def invest(items):
    """The state's list and the central projects. Entries of `sec` "opened" are left out: many belong to a row of the list, and nothing is counted twice."""
    cells = defaultdict(lambda: {"n": 0, "crore": 0, "jobs": 0, "no_crore": 0, "no_jobs": 0, "checked": 0})
    for e in items:
        if e["sec"] not in ("list", "central") or not stage(e):
            continue
        crore, jobs = amount(e)
        c = cells[(e["sec"], e["kind"], e["district"] or "", stage(e))]
        c["n"] += 1; c["crore"] += crore or 0; c["jobs"] += jobs or 0; c["no_crore"] += not crore; c["no_jobs"] += not jobs; c["checked"] += bool(e.get("checked"))
    out = []
    for (sec, kind, d, st), c in sorted(cells.items()):
        row = {"sec": sec, "kind": kind, "district": d or None, "stage": st, "n": c["n"], "crore": tidy(c["crore"]) if c["no_crore"] < c["n"] else None, "jobs": c["jobs"] if c["no_jobs"] < c["n"] else None}
        out.append(row | {k: c[k] for k in ("no_crore", "no_jobs", "checked") if c[k] and not (sec == "central" and k == "no_jobs")})
    return out


def by_district(items, districts):
    out = {}
    for d in sorted(set(districts)) + [None]:
        mine = [e for e in items if e["district"] == d]
        l, c = [e for e in mine if e["sec"] == "list"], [e for e in mine if e["sec"] == "central"]
        c, finished = [e for e in c if not e.get("completed")], [e for e in c if e.get("completed")]
        both = [e for e in c if newest(e, "spent") and amount(e)[0]]  # the money spent always beside the cost of the same projects
        words = Counter(e["word"] for e in l if e.get("word"))
        out[d or "none"] = {"list": {"n": len(l), "crore": tidy(sum(amount(e)[0] or 0 for e in l)), "jobs": sum(amount(e)[1] or 0 for e in l), "words": {w: words.get(w, 0) for w in ("grounded", "converted", "open")} | {"converted_all": words["grounded"] + words["converted"]}},
                            "central": {"n": len(c), "cost": tidy(sum(amount(e)[0] or 0 for e in c)), "spent": tidy(sum(newest(e, "spent")["crore"] for e in c if newest(e, "spent"))), "n_spent": len(both), "completed": len(finished)},
                            "others": len(mine) - len(l) - len(c) - len(finished)}
    return out


def report(items):
    """The three numbers of the state's report beside what is shown of them. In the report "converted" contains "grounded"; in `words` "converted" means converted, but not grounded."""
    n = Counter(e["word"] for e in items if e.get("word"))
    shown = {"projects": sum(n.values()), "converted": n["converted"] + n["grounded"], "grounded": n["grounded"], "open": n["open"]}
    return {"as_of": "2026-11", "source": ST, "projects": 714, "converted": 526, "grounded": 303, "open": 188, "shown": shown, "text": {
        "en": f"The state's report counts 526 projects as \"converted\", 303 of them \"grounded\", and 188 \"to be converted\". Shown here: {shown['converted']} converted, of them {shown['grounded']} grounded, and {shown['open']} to be converted.",
        "te": f"ప్రభుత్వ నివేదిక 526 ప్రాజెక్టులను \"కన్వర్టెడ్\"గా (వాటిలో 303 \"గ్రౌండెడ్\"), 188ని \"కన్వర్ట్ కావాల్సినవి\"గా లెక్కించింది. ఇక్కడ ఉన్నవి: కన్వర్టెడ్ {shown['converted']} (వాటిలో గ్రౌండెడ్ {shown['grounded']}), కన్వర్ట్ కావాల్సినవి {shown['open']}."}}


def T(en, te):
    return {"en": en, "te": te}


def extra(by, people):
    list_p, mo_p = T("State's list, November 2026", "ప్రభుత్వ జాబితా, నవంబర్ 2026"), T(f"Central report, {said(LAST)[0]}", f"కేంద్ర నివేదిక, {TE[int(LAST[5:]) - 1]} {LAST[:4]}")
    whole = T("Announced; stage not checked. Projects of several districts are not counted here. " + SHOWN["en"], "ప్రకటించినవి; ఏ దశలో ఉన్నాయో పరిశీలించలేదు. పలు జిల్లాల ప్రాజెక్టులు ఇందులో లేవు. " + SHOWN["te"])
    line = T("A line through several districts is counted in the district where its pin stands or that the report names first; projects without a district are left out.", "పలు జిల్లాల మీదుగా వెళ్లే మార్గాన్ని, మ్యాప్‌లో దాని గుర్తు ఉన్న జిల్లాలో లేదా నివేదిక మొదట పేర్కొన్న జిల్లాలో లెక్కించాం; జిల్లా తెలియని ప్రాజెక్టులు ఇందులో లేవు.")
    base = {"group": "money", "levels": ["district"], "better": "none", "format": "0"}
    metrics = [
        {"key": "p_announced_crore", "label": T("Investment announced", "ప్రకటించిన పెట్టుబడి"), "unit": "crore INR", **base, "as_of": "2026-11", "source": ST, "kind": "estimated", "period": list_p, "note": whole,
         "method": "Amounts of the entries shown here from the state's list in the district added up."},
        {"key": "p_announced_jobs", "label": T("Jobs announced", "ప్రకటించిన ఉద్యోగాలు"), "unit": "jobs", **base, "as_of": "2026-11", "source": ST, "kind": "estimated", "period": list_p, "note": whole,
         "method": "Promised jobs of the entries shown here from the state's list in the district added up."},
        {"key": "p_announced_per_person", "label": T("Investment announced per person", "ప్రకటించిన పెట్టుబడి, తలసరి"), "unit": "INR", **base, "format": "inr", "as_of": "2026-11", "source": ST, "kind": "estimated", "period": list_p, "note": whole,
         "method": "Announced amounts of the state's list in the district divided by the state's population projection of 1 October 2025."},
        {"key": "p_central_cost", "label": T("Cost of ongoing central projects", "కొనసాగుతున్న కేంద్ర ప్రాజెక్టుల అంచనా వ్యయం"), "unit": "crore INR", **base, "as_of": LAST, "source": MO, "kind": "estimated", "period": mo_p, "note": line,
         "method": "Present cost of the ongoing projects of the central report in the district added up."},
        {"key": "p_central_spent", "label": T("Spent on these central projects so far", "ఈ కేంద్ర ప్రాజెక్టులపై ఇప్పటివరకు ఖర్చు చేసినది"), "unit": "crore INR", **base, "as_of": LAST, "source": MO, "kind": "estimated", "period": mo_p,
         "note": T("Belongs to the cost of the ongoing central projects of the same district. " + line["en"], "అదే జిల్లాలో కొనసాగుతున్న కేంద్ర ప్రాజెక్టుల అంచనా వ్యయంతో కలిపి చూడాలి. " + line["te"]),
         "method": "Money spent on the ongoing projects of the central report in the district added up."}]
    units, values = [], []
    for d, x in by.items():
        if d == "none":
            continue
        l, c = x["list"], x["central"]
        units.append(d)
        values.append([l["crore"] or None, l["jobs"] or None, round(l["crore"] * 1e7 / people[d]) if l["crore"] and people.get(d) else None, c["cost"] or None, c["spent"] if c["n"] else None])
    return {"metrics": metrics, "matrix": {"district": {"metrics": [m["key"] for m in metrics], "units": units, "values": values}}}


def search_rows(items, units, state_at):
    """Form of out/search: id, en, te, lon, lat, rank, parent, other names, 1 if only the district (or the state) is known."""
    rows = []
    for e in items:
        names = [e["also"], [e["official_name"]] if e["sec"] == "list" and e.get("official_name") not in (None, e["name"]["en"]) else []]
        at = e["at"] or units.get(e["district"]) or state_at
        crore = (cost_of(e) or {}).get("crore") or 0
        rank = 3 if e.get("flag") or crore >= 10000 else 4 if crore >= 1000 else 5
        rows.append([e["id"], e["name"]["en"], e["name"].get("te", ""), at[0], at[1], rank, e["district"] or "s:28", "|".join(x.replace("|", " ") for n in names for x in n), *([] if e["at"] else [1])])
    for r in rows:
        while r[-1] == "":
            r.pop()
    return rows


def write(items, india, root, code):
    out, stats = root / "out/projects", root / "out/stats"
    read = lambda p: json.loads(p.read_text("utf-8"))  # noqa: E731

    def dump(path, x):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")), "utf-8")

    shutil.rmtree(out / "item", ignore_errors=True)
    index = []
    for e in items:
        e["timeline"].sort(key=lambda t: t["date"])
        dump(out / "item" / (e["id"][2:] + ".json"), {k: v for k, v in e.items() if v not in (None, [], "") or k in ("at", "district", "timeline")})
        index.append(index_row(e))
    dump(out / "index.json", index)
    dump(out / "india.json", india)
    rows = [r for r in map(check_row, items) if r]
    dump(out / "check.json", {"as_of": LAST, "columns": COLUMNS, "rows": rows})
    groups = read(DATA / "groups.json")
    dump(out / "groups.json", {g: {"name": x["name"], "members": sorted((e["id"] for e in items if e.get("group") == g), key=lambda i: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", i)])} for g, x in groups.items()})
    cells = invest(items)
    dump(out / "invest.json", {"as_of": "2026-11", "note": SHOWN, "report": report(items), "parts": {"list": {"as_of": "2026-11", "source": ST}, "central": {"as_of": LAST, "source": MO}}, "cells": cells})
    by = by_district(items, code.values())
    dump(out / "by_district.json", {"as_of": "2026-11", "source": ST, "note": SHOWN, "report": report(items), "parts": {"list": {"as_of": "2026-11", "source": ST}, "central": {"as_of": LAST, "source": MO}}, "districts": {k: v for k, v in by.items() if k != "none"}, "no_district": by["none"]})

    district = read(root / "out/units/districts.json")["units"]
    names = {u["id"]: u["name"]["en"] for u in district}
    with (root / "sources.csv").open(encoding="utf-8", newline="") as f:
        source = {r["id"]: r for r in csv.DictReader(f)}
    by_id, text = {e["id"]: e for e in items}, io.StringIO()
    w = csv.writer(text, lineterminator="\n")
    w.writerow(["Project", "District", "Kind", "Original date in the reports", "Date promised today", "Late, months (up to the date of the report)", "Late is at least this (the promised date has passed)", "Times the promised date changed since July 2025", "Original cost in this report, crore rupees",
                "Cost today, crore rupees", "Spent so far, crore rupees", "Work done, percent (the agency's own figure)", "No change in the reports since", "Points gained", "in how many months", "Figures of", "Source", "Page of the source", "Link", "Id", "Listed as completed in the report of"])
    for r in rows:
        v, e = dict(zip(COLUMNS, r)), by_id[r[0]]
        s = source.get(v["source"], {})
        w.writerow([e["name"]["en"], names.get(e["district"], ""), e["kind"], v["first"], v["target"], v["late"], "yes" if v["at_least"] else "no", v["changes"], v["approved"], v["cost"], v["spent"], v["percent"], v["still_since"], v["pace"], v["pace_months"], v["as_of"], s.get("title"), v["page"], s.get("url"), v["id"], v["completed"]])
    (out / "check.csv").write_text("\ufeff" + text.getvalue(), "utf-8")

    m = read(stats / "matrix/district.json")
    people = {u: v[m["metrics"].index("population")] for u, v in zip(m["units"], m["values"])}
    dump(stats / "extra/projects.json", extra(by, people))
    listing = stats / "extra/index.json"
    have = read(listing) if listing.exists() else []
    dump(listing, have + [n for n in ["projects.json"] if n not in have])
    state = next(u for u in read(root / "out/units/states.json")["units"] if u["id"] == "s:28")
    dump(root / "out/search/projects.json", {"rows": search_rows(items, {u["id"]: u["centre"] for u in district}, state["centre"])})

    path = root / "out/catalog.d/projects.json"
    entries = {x["id"]: x for x in read(path)}
    new = {"projects-check": ("projects/check.json", [MO, "src:ap-ses-2024-25"]), "projects-invest": ("projects/invest.json", [ST, MO]), "projects-by-district": ("projects/by_district.json", [ST, MO]), "projects-groups": ("projects/groups.json", [MO, "src:nhai-2026-12"]),
           "projects-search": ("search/projects.json", [ST, MO, "src:nhai-2026-12", "src:ap-ses-2024-25"]), "projects-stats": ("stats/extra/projects.json", [ST, MO, POP])}
    for k, (p, src) in new.items():
        entries.setdefault(k, {"id": k, "type": "json", "path": "data/" + p, "bytes": 0, "attribution": "Government of Andhra Pradesh; MoSPI", "sources": src, "built_at": TODAY + "T18:00:00Z"})
    for x in entries.values():
        if x["id"].startswith("projects"):  # the tours in this file cite the month they were written for
            x["sources"] = list(dict.fromkeys(MO if s.startswith("src:mospi-") else s for s in x.get("sources") or []))
        f = root / "out" / x["path"].removeprefix("data/")
        if f.exists():
            x["bytes"] = f.stat().st_size
    dump(path, list(entries.values()))

    print(len(items), "projects:", dict(Counter(e["sec"] for e in items)), dict(Counter(e["status"] for e in items)))
    n = lambda k: sum(bool(e.get(k)) for e in items)  # noqa: E731
    print("pins", n("at"), "| late", n("late_months"), "| passed", n("passed"), "| date ran out after the last report", sum(bool(unfinished(e) and (e.get("target") or {}).get("date") and not e.get("passed") and months(e["target"]["date"], TODAY) > 0) for e in items), "| breaks", n("breaks"), "| pace", n("pace"), "| still", n("still_since"), "| in a group", n("group"), "| check rows", len(rows), "| cells", len(cells))
