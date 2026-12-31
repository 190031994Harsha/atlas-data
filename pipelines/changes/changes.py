"""What changed: neighbouring MoSPI reports, and every new build of out/projects against the last one.

python pipelines/changes/changes.py            compare the new build with the snapshot, write out/changes, renew the snapshot
python pipelines/changes/changes.py --dry      the same, but nothing is written
python pipelines/changes/changes.py --renew    renew the snapshot without items (when only the atlas itself was reworked)

Rules (docs/council/promise.md): a percent that falls by more than 1 or rises by more than 15 is a figure restated in the report, never progress.
No date before means no move. A project missing in some reports is compared with the last report that had it.
data/seen.json = day on which this atlas first learned a report month; data/builds.json = items found by comparing builds; data/snapshot.json = the last build.
"""
import csv, json, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "pipelines/projects"))
import rules  # noqa: E402

DATA, OUT, PROJECTS = HERE / "data", ROOT / "out/changes", ROOT / "out/projects"
KEYS = ["moved_on", "restated", "date_renewed", "date_later", "date_earlier", "cost_changed", "finished", "first_seen", "status", "added"]  # "gone" only if it happens
IMPORTANT = ["finished", "status", "date_later", "date_renewed", "date_earlier", "cost_changed", "gone", "restated", "moved_on", "added"]  # order in the feeds; first_seen is no news
EN = "January February March April May June July August September October November December".split()
TE = "జనవరి ఫిబ్రవరి మార్చి ఏప్రిల్ మే జూన్ జూలై ఆగస్టు సెప్టెంబర్ అక్టోబర్ నవంబర్ డిసెంబర్".split()
STATUS = {"announced": ("announced", "ప్రకటించారు"), "approved": ("approved", "ఆమోదించారు"), "preparation": ("preparation", "సన్నాహాల్లో"), "construction": ("under construction", "నిర్మాణంలో"),
          "partly_operating": ("partly working", "కొంత భాగం పనిచేస్తోంది"), "operating": ("working", "పనిచేస్తోంది"), "stalled": ("stopped", "ఆగిపోయింది"), "cancelled": ("cancelled", "రద్దయింది")}


def load(p, default=None):
    return json.loads(p.read_text("utf-8")) if p.exists() else default


def dump(p, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")), "utf-8")


def en_date(d):
    p = d.split("-")
    return p[0] if len(p) < 2 else f"{EN[int(p[1]) - 1]} {p[0]}"


def te_date(d):
    p = d.split("-")
    return p[0] if len(p) < 2 else f"{p[0]} {TE[int(p[1]) - 1]}"


def te_in(month):
    t = te_date(month)
    return t + ("\u200cలో" if t.endswith("్") else "లో")


# --- comparing ---------------------------------------------------------------------------------------------------------------------
def percent_kind(a, b):
    """Kind of a step between two percentages, None if it is no event."""
    if a is None or b is None or a == b:
        return None
    if b - a > 15 or a - b > 1:
        return "restated"
    if b < a:
        return None  # rounding
    return "moved_on"  # 100% in the list of ongoing projects is progress; "finished" comes only from the lists of completed projects


def date_kind(a, b, month):
    if not a or not b or a == b:
        return None
    if b < a:
        return "date_earlier"
    return "date_renewed" if a[:7] <= month else "date_later"


def cost_kind(a, b):
    return "cost_changed" if a and b and abs(a - b) >= 1 else None  # below 1 crore it is rounding


def from_reports(projects, slugs, done=()):
    """{month: [items]} from the series of the MoSPI reports, and from their lists of completed projects (`done`; the first report that lists one counts)."""
    months = sorted({s[0] for p in projects for s in p["series"]})
    out = {m: [] for m in months[1:]}
    for p in projects:
        pid = slugs.get(p["code"])
        if not pid:
            continue
        s = p["series"]

        def put(month, against, what, before, after):
            out[month].append({"id": pid, "what": what, "before": before, "after": after, "against": against, "source": f"src:mospi-{month}"})
        if s[0][0] != months[0]:
            put(s[0][0], None, "first_seen", None, s[0][1])
        for a, b in zip(s, s[1:]):
            for kind, x, y in ((percent_kind(a[1], b[1]), a[1], b[1]), (date_kind(a[3], b[3], b[0]), a[3], b[3]), (cost_kind(a[4], b[4]), a[4], b[4])):
                if kind:
                    put(b[0], a[0], kind, x, y)
        if s[-1][0] != months[-1] and p["code"] not in {d["code"] for d in done}:  # absent to the end of the series
            put(months[months.index(s[-1][0]) + 1], s[-1][0], "gone", s[-1][1], None)
    first = {}
    for d in sorted(done, key=lambda d: d["report"]):
        first.setdefault(d["id"], d)
    for pid, d in first.items():
        out.setdefault(d["report"], []).append({"id": pid, "what": "finished", "before": None, "after": d.get("completed_on"), "against": None, "source": f"src:mospi-{d['report']}"})
    return out


def compact(index):
    return {r["id"]: [r["status"], r.get("percent"), r.get("target"), r.get("crore"), r.get("as_of")] for r in index}


def sources_of(item):
    """Source of each compared field of a full project."""
    last = lambda k: next((x.get("source") for x in reversed(item.get(k) or []) if x.get("source")), None)  # noqa: E731
    money = next((m.get("source") for w in ("revised", "sanctioned", "estimate", "announced") for m in item.get("money") or [] if m.get("what") == w), None)
    return {"percent": last("progress"), "target": (item.get("target") or {}).get("source"), "crore": money, "status": item.get("status_source") or last("timeline") or last("progress") or money or last("facts")}


ORDER_OF_STAGES = ["announced", "approved", "preparation", "construction", "partly_operating", "operating"]


def finer(a, b):
    """2028 -> 2028-08: the same promise told more exactly, not a new date."""
    return bool(a and b) and (a.startswith(b) or b.startswith(a))


def from_builds(old, new, full, today, against):
    """Items between two builds. An entry whose own date (as_of) did not advance was corrected by us: no item. MoSPI figures are left to the reports."""
    items, corrected = [], 0
    for pid, n in new.items():
        o = old.get(pid)
        src = sources_of(full(pid))
        if o is None:
            source = src["status"] or src["target"]
            if source and not str(src["percent"]).startswith("src:mospi-"):
                items.append({"id": pid, "what": "added", "before": None, "after": n[0], "source": source})
            continue
        if o[:4] == n[:4]:
            continue
        if not n[4] or not o[4] or n[4] <= o[4]:
            corrected += 1
            continue
        # What only makes the atlas more exact is no news of the project: a stage set back, a year that gets its month, the sum of another newspaper (two papers count different parts).
        back = o[0] in ORDER_OF_STAGES and n[0] in ORDER_OF_STAGES and ORDER_OF_STAGES.index(n[0]) < ORDER_OF_STAGES.index(o[0])
        press = lambda k: str(src[k]).startswith("src:o-")  # noqa: E731
        if back or finer(o[2], n[2]) and o[2] != n[2] or press("crore") and o[3] != n[3]:
            corrected += 1
        mospi = lambda k: str(src[k]).startswith("src:mospi-")  # noqa: E731
        steps = [(percent_kind(o[1], n[1]), "percent", o[1], n[1]), (None if finer(o[2], n[2]) else date_kind(o[2], n[2], today[:7]), "target", o[2], n[2]), (None if press("crore") else cost_kind(o[3], n[3]), "crore", o[3], n[3])]
        if o[0] != n[0] and not back and not mospi("status") and not (mospi("percent") and {o[0], n[0]} == {"preparation", "construction"}):  # a stage from the ministry is told by its report
            items.append({"id": pid, "what": "status", "before": o[0], "after": n[0], "source": src["status"]})
        items += [{"id": pid, "what": k, "before": a, "after": b, "source": src[f]} for k, f, a, b in steps if k and not mospi(f)]
    items = [{**i, "against": against, "seen": today, "dated": new[i["id"]][4]} for i in items if i["source"]]  # `dated`: the day the paper speaks of
    return items, corrected, len(old.keys() - new.keys())


def merge(log, fresh):
    """Two builds on one day are one step: the first 'before' stays; a step that was taken back disappears."""
    log = list(log)
    for f in fresh:
        group = lambda i: "date" if i["what"].startswith("date_") else "percent" if i["what"] in ("moved_on", "restated") else i["what"]  # noqa: E731
        k = next((n for n, i in enumerate(log) if (i["id"], i["seen"], group(i)) == (f["id"], f["seen"], group(f))), None)
        if k is None:
            log.append(f)
            continue
        a, b = log[k]["before"], f["after"]
        what = f["what"]
        if group(f) == "percent":
            what = percent_kind(a, b)
        elif group(f) == "date":
            what = date_kind(a, b, f["seen"][:7])
        elif what == "cost_changed":
            what = cost_kind(a, b)
        elif a == b:
            what = None
        log[k] = {**f, "before": a, "against": log[k]["against"], "what": what}
    return [i for i in log if i["what"]]


# --- sentences ---------------------------------------------------------------------------------------------------------------------
def sentence(month, c, older=0):
    n = lambda k: c.get(k, 0)  # noqa: E731
    en, te = [], []

    def say(k, one_en, many_en, one_te, many_te):
        if n(k):
            en.append((one_en if n(k) == 1 else many_en).format(n(k)))
            te.append((one_te if n(k) == 1 else many_te).format(n(k)))
    say("moved_on", "1 project moved on.", "{} projects moved on.", "ఒక ప్రాజెక్టులో పని ముందుకు సాగింది.", "{} ప్రాజెక్టుల్లో పని ముందుకు సాగింది.")
    say("finished", "1 project was listed as completed.", "{} projects were listed as completed.", "ఒక ప్రాజెక్టు పూర్తయిందని నివేదికలో ఉంది.", "{} ప్రాజెక్టులు పూర్తయ్యాయని నివేదికలో ఉంది.")
    name, by = EN[int(month[5:]) - 1], te_in(month)[5:] + "పు"  # అక్టోబర్‌లోపు
    say("date_renewed", f"1 date due by {name} was moved to a later month.", f"{{}} dates due by {name} were moved to a later month.",
        f"{by} ఉన్న ఒక గడువును ఆ తర్వాత మరో నెలకు మార్చారు.", f"{by} ఉన్న {{}} గడువులను తర్వాతి నెలలకు మార్చారు.")
    say("date_later", "1 date still ahead was moved later still.", "{} dates still ahead were moved later still.",
        "గడువు ఇంకా మిగిలి ఉండగానే ఒక ప్రాజెక్టు గడువును మరింత పొడిగించారు.", "గడువు ఇంకా మిగిలి ఉండగానే {} ప్రాజెక్టుల గడువును మరింత పొడిగించారు.")
    say("date_earlier", "1 date was set earlier.", "{} dates were set earlier.", "ఒక ప్రాజెక్టు గడువును తగ్గించారు.", "{} ప్రాజెక్టుల గడువును తగ్గించారు.")
    say("cost_changed", "The cost of 1 project changed in the report.", "The cost of {} projects changed in the report.", "నివేదికలో ఒక ప్రాజెక్టు అంచనా వ్యయం మారింది.", "నివేదికలో {} ప్రాజెక్టుల అంచనా వ్యయం మారింది.")
    say("restated", "1 progress figure was restated and is not counted as progress.", "{} progress figures were restated and are not counted as progress.", "ఒక ప్రాజెక్టు పని శాతాన్ని నివేదికలో సవరించారు; దాన్ని పురోగతిగా లెక్కించలేదు.", "{} ప్రాజెక్టుల పని శాతాన్ని నివేదికలో సవరించారు; వాటిని పురోగతిగా లెక్కించలేదు.")
    say("status", "1 project has a new status.", "{} projects have a new status.", "ఒక ప్రాజెక్టు స్థితి మారింది.", "{} ప్రాజెక్టుల స్థితి మారింది.")
    say("added", "1 project was added to the atlas.", "{} projects were added to the atlas.", "ఒక ప్రాజెక్టును అట్లాస్‌లో చేర్చాం.", "{} ప్రాజెక్టులను అట్లాస్‌లో చేర్చాం.")
    if older:
        en.append("1 older change was learned only now." if older == 1 else f"{older} older changes were learned only now.")
        te.append("అంతకుముందు జరిగిన ఒక మార్పు ఇప్పుడే తెలిసింది." if older == 1 else f"అంతకుముందు జరిగిన {older} మార్పులు ఇప్పుడే తెలిశాయి.")
    return {"en": f"In {en_date(month)}: " + (" ".join(en) or "no change in progress, dates or cost."), "te": f"{te_in(month)}: " + (" ".join(te) or "పనిలో, గడువుల్లో, అంచనా వ్యయాల్లో మార్పు లేదు.")}


def money(x):
    """1234567.5 -> 12,34,567.5 (Indian grouping)."""
    whole, _, rest = f"{x:.2f}".partition(".")
    head, tail = whole[:-3], whole[-3:]
    parts = []
    while head:
        parts.insert(0, head[-2:]); head = head[:-2]
    return ",".join(parts + [tail]) + ("." + rest.rstrip("0") if rest.strip("0") else "")


def words(i):
    a, b, k = i["before"], i["after"], i["what"]
    if k == "finished":
        return "listed as completed" + (f", completion date {en_date(b)}" if b else ""), "పూర్తయిందని నివేదికలో ఉంది" + (f", పూర్తయిన తేదీ {te_date(b)}" if b else "")
    if k == "moved_on":
        return f"work {a:g}% → {b:g}%", f"పని {a:g}% → {b:g}%"
    if k == "restated":
        return f"figure restated in the report, {a:g}% → {b:g}%", f"నివేదికలో పని శాతాన్ని సవరించారు, {a:g}% → {b:g}%"
    if k == "date_renewed":
        return f"date due by the month of the report moved to a later month, {en_date(a)} → {en_date(b)}", f"నివేదిక నెలలోపు ఉన్న గడువును ఆ తర్వాత మరో నెలకు మార్చారు, {te_date(a)} → {te_date(b)}"
    if k == "date_later":
        return f"date still ahead moved later still, {en_date(a)} → {en_date(b)}", f"గడువు ఇంకా మిగిలి ఉండగానే మరింత పొడిగించారు, {te_date(a)} → {te_date(b)}"
    if k == "date_earlier":
        return f"date set earlier, {en_date(a)} → {en_date(b)}", f"గడువు తగ్గించారు, {te_date(a)} → {te_date(b)}"
    if k == "cost_changed":
        return f"cost in the report changed from ₹{money(a)} crore to ₹{money(b)} crore", f"నివేదికలో అంచనా వ్యయం ₹{money(a)} కోట్ల నుంచి ₹{money(b)} కోట్లకు మారింది"
    if k == "status":
        return f"{STATUS[a][0]} → {STATUS[b][0]}", f"{STATUS[a][1]} → {STATUS[b][1]}"
    if k == "gone":
        return "no longer in the report", "నివేదికలో ఇప్పుడు లేదు"
    return "added to the atlas", "అట్లాస్‌లో చేర్చాం"


# --- feeds -------------------------------------------------------------------------------------------------------------------------
def feed(code, name, items, sources, built):
    """Atom (RFC 4287). Links are relative to data/changes/ of the site; the only full addresses are those of the sources."""
    ET.register_namespace("", "http://www.w3.org/2005/Atom")
    A = "{http://www.w3.org/2005/Atom}"
    root = ET.Element(A + "feed", {"{http://www.w3.org/XML/1998/namespace}lang": "en"})

    def tag(parent, t, text=None, **attr):
        e = ET.SubElement(parent, A + t, attr)
        e.text = text
        return e
    when = lambda d: d + "T00:00:00+05:30"  # noqa: E731
    news = sorted((i for i in items if i["what"] in IMPORTANT), key=lambda i: (IMPORTANT.index(i["what"]), i["id"]))
    news.sort(key=lambda i: (i["seen"], i["month"]), reverse=True)
    news = news[:50]
    tag(root, "id", f"urn:bharat-atlas:changes:{code}")
    tag(root, "title", f"Bharat Atlas: what changed, {name['en']} | భారత్ అట్లాస్: ఏం మారింది, {name.get('te', name['en'])}")
    tag(root, "updated", when(max([i["seen"] for i in news] or [built])))
    tag(tag(root, "author"), "name", "Bharat Atlas")
    tag(root, "link", rel="self", type="application/atom+xml", href=f"feed-{code}.xml")
    tag(root, "link", rel="alternate", type="text/html", href="../../" + ("" if code == "s28" else f"#s=d:{code}"))
    for i in news:
        en, te = words(i)
        s = sources[i["source"]]
        e = tag(root, "entry")
        tag(e, "id", "urn:bharat-atlas:change:" + i["key"])
        tag(e, "title", f"{i['name']['en']}: {en} | {i['name'].get('te') or i['name']['en']}: {te}")
        tag(e, "updated", when(i["seen"]))
        tag(e, "category", term=i["what"])
        tag(e, "link", rel="alternate", type="text/html", href=f"../../#s={i['id']}")
        tag(e, "link", rel="via", href=s["url"], title=s["title"])
        since = f" Compared with {en_date(i['against'])}." if i["against"] else ""
        since_te = f" {te_date(i['against'])} నాటి వివరాలతో పోల్చాం." if i["against"] else ""
        tag(e, "content", f"{en_date((i.get('dated') or i['month'])[:7])}: {en}.{since} Source: {s['title']}, {s['publisher']}.\n{te_date((i.get('dated') or i['month'])[:7])}: {te}.{since_te} ఆధారం: {s['title']}, {s['publisher']}.", type="text")
    ET.indent(root, " ")
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


# --- all together ------------------------------------------------------------------------------------------------------------------
def assemble(projects, slugs, index, log, seen, today, done=(), extra=()):
    """({month: file}, index file, all items with month) ready to write."""
    rows, files, every, months = {r["id"]: r for r in [*extra, *index]}, {}, [], []  # extra: names of completed projects until the index has them
    reports = from_reports(projects, slugs, done)
    order = sorted({s[0] for p in projects for s in p["series"]})
    built = {}
    for i in log:
        built.setdefault(i["seen"][:7], []).append({**i, "build": True})
    for m in sorted(reports.keys() | built.keys()):
        items = []
        for i in reports.get(m, []) + built.get(m, []):
            r = rows.get(i["id"])
            if not r or not rules.ok(r["name"]["en"]):
                continue  # not in the atlas; a name that matches the rules is never printed
            items.append({"key": f"{i['id'][2:]}:{i['what']}:{i['seen'] if i.get('build') else m}", "id": i["id"], "name": r["name"], "district": r.get("district"), "at": r.get("at"), "what": i["what"], "before": i["before"], "after": i["after"], "against": i["against"],
                          "source": i["source"], "seen": i.get("seen") or seen.get(m, today), **({"dated": i["dated"]} if i.get("dated") else {}), **({"build": True} if i.get("build") else {})})
        items.sort(key=lambda i: ((IMPORTANT + ["first_seen"]).index(i["what"]), i["id"]))
        counts = {k: sum(i["what"] == k for i in items) for k in KEYS}
        gone = sum(i["what"] == "gone" for i in items)
        if gone:
            counts["gone"] = gone
        late = [i for i in items if (i.get("dated") or m)[:7] < m]  # happened before this month, learned only now
        own = {k: sum(i["what"] == k for i in items if i not in late) for k in counts}
        against = order[order.index(m) - 1] if m in order else min(i["against"] for i in items) if items else None
        source = f"src:mospi-{m}" if m in reports else None
        files[m] = {"month": m, "against": against, "source": source, "items": items}
        months.append({"month": m, "against": against, "file": f"{m}.json", "seen": max([i["seen"] for i in items] or [seen.get(m, today)]), "counts": counts, **({"older": len(late)} if late else {}), "text": sentence(m, own, len(late))})
        every += [{**i, "month": m} for i in items]
    return files, {"built": today, "months": months[::-1]}, every


def main(argv):
    dry, renew = "--dry" in argv, "--renew" in argv
    today = (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")  # day in India
    projects = load(ROOT / "pipelines/projects/data/mospi_ap.json")
    slugs = {c[0]: "p:" + c[1] for c in (ln.split("\t") for ln in (ROOT / "pipelines/projects/data/central_ap.tsv").read_text("utf-8").splitlines())}
    index = load(PROJECTS / "index.json")
    done = load(ROOT / "pipelines/projects/data/mospi_done.json", [])
    projects += [r for r in done if r.get("series")]  # finished works keep their past
    p = ROOT / "pipelines/projects/data/done_ap.tsv"
    lines = [ln.split("\t") for ln in p.read_text("utf-8").splitlines()] if p.exists() else []
    extra = [{"id": "p:" + c[1], "name": {"en": c[2], "te": c[3]}, "district": f"d:{c[5]}" if len(c) > 5 and c[5] else None} for c in lines]
    seen, log, snap = load(DATA / "seen.json", {}), load(DATA / "builds.json", []), load(DATA / "snapshot.json")
    for m in {s[0] for p in projects for s in p["series"]}:
        seen.setdefault(m, today)
    new = compact(index)
    if snap and not renew:
        fresh, corrected, removed = from_builds(snap["rows"], new, lambda pid: load(PROJECTS / "item" / (pid[2:] + ".json"), {}), today, snap["day"])
        log = merge(log, fresh)
        print(f"build against {snap['day']}: {len(fresh)} items, {corrected} corrected by us without a newer date, {removed} no longer in the atlas")
    else:
        print("snapshot", "renewed" if snap else "created", "without items")
    files, listing, every = assemble(projects, slugs, index, log, seen, today, done, extra)
    with (ROOT / "sources.csv").open(encoding="utf-8", newline="") as f:
        sources = {r["id"]: r for r in csv.DictReader(f)}
    districts = [u for u in load(ROOT / "out/units/districts.json")["units"] if u["parent"] == "s:28"]
    feeds = {"s28": feed("s28", {"en": "Andhra Pradesh", "te": "ఆంధ్రప్రదేశ్"}, every, sources, today)}
    for d in districts:
        feeds[d["id"][2:]] = feed(d["id"][2:], d["name"], [i for i in every if i["district"] == d["id"]], sources, today)
    for m in listing["months"]:
        print(m["month"], {k: v for k, v in m["counts"].items() if v})
    print(len(every), "items,", len(feeds), "feeds |", listing["months"][0]["text"]["en"], "|", listing["months"][0]["text"]["te"])
    if dry:
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for p in OUT.iterdir():
        if p.name not in {f"{m}.json" for m in files} | {"index.json"} | {f"feed-{c}.xml" for c in feeds}:
            p.unlink()
    for m, f in files.items():
        dump(OUT / f"{m}.json", f)
    dump(OUT / "index.json", listing)
    for c, text in feeds.items():
        (OUT / f"feed-{c}.xml").write_text(text, "utf-8")
    dump(DATA / "seen.json", dict(sorted(seen.items())))
    dump(DATA / "builds.json", log)
    dump(DATA / "snapshot.json", {"day": today, "rows": new})
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    used = sorted({i["source"] for i in every})
    dump(ROOT / "out/catalog.d/changes.json", [{"id": "changes", "type": "json", "path": "data/changes/index.json", "bytes": (OUT / "index.json").stat().st_size, "attribution": "MoSPI", "sources": used, "built_at": stamp}])


if __name__ == "__main__":
    main(sys.argv[1:])
