"""Checks the last build of out/projects/ and the rules behind it.   python pipelines/projects/test_build.py   (after build.py; writes nothing)"""
import copy, csv, json, random, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build, derive, opened  # noqa: E402,E401

OUT = HERE.parents[1] / "out"
read = lambda p: json.loads((OUT / p).read_text("utf-8"))  # noqa: E731
index = read("projects/index.json")
item = {r["id"]: read(f"projects/item/{r['id'][2:]}.json") for r in index}
row = {r["id"]: r for r in index}
check = {r[0]: dict(zip(read("projects/check.json")["columns"], r)) for r in read("projects/check.json")["rows"]}
near = lambda a, b: abs(a - b) < 0.05  # noqa: E731

# 1. Rules of time
assert derive.months("2024", "2025-01") == 1 and derive.months("2024-12", "2024") == 0  # a year alone is its December
assert derive.late("2022-09", "2026-11", "2026-10", True) == 50 and not derive.passed("2026-11", True, "2026-10")
assert derive.late(None, "2016-03", "2026-10", True) == 127 and derive.passed("2016-03", True, "2026-10")
assert derive.late(None, "2024-04", "2024-11", True) == 7 and derive.late(None, "2025", "2024-12", True) is None
assert derive.late("2024", "2024", "2024-10", True) is None and not derive.passed("2020-01", False, "2026-10")

# 2. Lateness in the files: passed <=> the date promised today lies before the month of the report and the work is not finished
open_ = [e for e in item.values() if derive.unfinished(e) and (e.get("target") or {}).get("date")]
ran_out = [e for e in open_ if derive.months(e["target"]["date"], e["status_as_of"]) > 0]
assert sum(not (e.get("passed") and e.get("late_months")) for e in ran_out) == 0
assert {e["id"] for e in ran_out} == {e["id"] for e in item.values() if e.get("passed")} == {r["id"] for r in index if r.get("passed")}
for k, c in check.items():
    e = item[k]
    assert c["at_least"] == (1 if e.get("passed") else 0) and c["late"] == e.get("late_months") and row[k].get("late_months") == (None if e["status"] in ("operating", "cancelled") else e.get("late_months"))
    if c["at_least"]:
        assert c["late"] == derive.months(c["first"] or c["target"], c["as_of"]), k
    elif c["first"] and c["late"] and row[k]["sec"] == "central":
        assert c["late"] == derive.months(c["first"], c["target"]), k
for k in ("p:vijayawada-airport-terminal", "p:kadapa-airport-terminal"):  # a date in the month of the report itself has not passed
    c = check.get(k)
    if c and c["as_of"] == derive.LAST and not c["completed"]:
        assert c["at_least"] == int(c["target"] < derive.LAST and c["percent"] < 100), k
old = [c for c in check.values() if c["as_of"] == derive.LAST and c["target"] and c["target"] < "2017" and c["percent"] < 100]
assert all(c["at_least"] == 1 for c in old)
assert not any(e.get("forecast") for e in item.values())

for e in item.values():  # completed: a row in the check, no lower bound, lateness only with a printed day of completion
    if e.get("completed"):
        c, t = check[e["id"]], e["target"]
        assert row[e["id"]]["completed"] == c["completed"] == e["completed"] and c["at_least"] == 0 and derive.stage(e) == "working"
        assert (c["late"] or 0) == (max(0, derive.months(t["first_target"], e["completed_on"])) if e.get("completed_on") else 0), e["id"]
text = json.dumps([e for e in item.values() if "src:o-" not in json.dumps(e)], ensure_ascii=False)  # words of our own, not of opened papers
assert '"1900' not in text and "not opened" not in text and "second time" not in text and "first promised" not in text.lower()

# 3. No pace and no standstill across a break
seen_break = 0
for e in item.values():
    breaks, still, pace = derive.course(e.get("progress") or [])
    assert e.get("breaks", []) == breaks
    seen_break += bool(breaks)
    for b in breaks:
        assert not e.get("pace") or e["pace"]["from"] >= b, e["id"]
        assert not e.get("still_since") or e["still_since"] >= b, e["id"]
    if e.get("pace"):
        p = {x["date"]: x["percent"] for x in e["progress"] if not x.get("what")}
        assert near(p[e["pace"]["to"]] - p[e["pace"]["from"]], e["pace"]["points"]) and e["pace"]["months"] == derive.months(e["pace"]["from"], e["pace"]["to"]) >= 3
        assert e["pace"]["months"] <= 12 or not any(derive.months(d, e["pace"]["to"]) in range(3, 13) and d > max(breaks, default="") for d in p), e["id"]
series = lambda *v: [{"date": f"2026-{i + 1:02d}", "percent": x, "source": f"src:mospi-2026-{i + 1:02d}"} for i, x in enumerate(v)]  # noqa: E731
assert derive.course(series(10, 12, 40, 41, 42, 44)) == (["2026-03"], None, {"points": 4, "months": 3, "from": "2026-03", "to": "2026-06"})
assert derive.course(series(50, 48, 48, 48, 48, 48, 48))[:2] == (["2026-02"], "2026-02")
far = [{"date": "2024-11", "percent": 62.84, "source": "src:ap-ses-2024-25"}, {"date": "2026-06", "percent": 81.61, "source": "src:o-paper-1"}]
assert derive.course(far) == ([], None, None)  # papers of different kind far apart: neither a restated figure nor a pace
assert derive.course(series(50, 49, 64))[0] == []  # exactly 1 down and 15 up are no break

# 4. Sums equal the inputs
state = [r for r in build.data("state.json") if not (r["name"].startswith("Adani Wilmar") and r["crore"] == 578.07)]
lst, cen = [e for e in item.values() if e["sec"] == "list"], [e for e in item.values() if e["sec"] == "central"]
total = lambda rows, k: sum(r[k] or 0 for r in rows)  # noqa: E731
cells, by = read("projects/invest.json")["cells"], read("projects/by_district.json")
for e in item.values():
    assert e.get("checked") == row[e["id"]].get("checked")
    if e["sec"] in ("list", "opened") and (e["sec"] == "opened" or e.get("checked")):
        assert (e["id"] in check) == bool((e.get("target") or {}).get("date") or [p for p in e.get("progress") or [] if not p.get("what")] or derive.newest(e, "spent")), e["id"]
    if e["sec"] == "list" and not e.get("checked"):
        assert e["status"] == "announced", e["id"]
assert {c["sec"] for c in cells} == {"list", "central"}
assert sum(c.get("checked", 0) for c in cells) == len([e for e in lst if e.get("checked") and e["status"] != "cancelled"])
areas = [*by["districts"].values(), by["no_district"]]
ci = [c for c in cells if c["sec"] == "list"]
if len(lst) == len(state):  # no entry of the list was added by hand
    assert near(total(ci, "crore"), total(state, "crore")) and total(ci, "jobs") == total(state, "jobs") and total(ci, "n") == len(state)
for part, sec, rows in ((ci, "list", lst), ([c for c in cells if c["sec"] == "central"], "central", cen)):
    counted = [e for e in rows if e["status"] != "cancelled"]
    assert total(part, "n") == len(counted) and near(total(part, "crore"), sum(derive.amount(e)[0] or 0 for e in counted)), sec
assert sum(a["list"]["n"] for a in areas) == len(lst) and near(sum(a["list"]["crore"] for a in areas), sum(derive.amount(e)[0] or 0 for e in lst))
assert sum(a["list"]["jobs"] for a in areas) == sum(derive.amount(e)[1] or 0 for e in lst)
assert sum(a["list"]["words"][w] for a in areas for w in ("grounded", "converted", "open")) == len([e for e in lst if e.get("word")])
assert all(a["list"]["words"]["converted_all"] == a["list"]["words"]["converted"] + a["list"]["words"]["grounded"] for a in areas)
told = by["report"]
assert told == read("projects/invest.json")["report"] and told["projects"] == told["converted"] + told["open"] and told["shown"]["converted"] == sum(a["list"]["words"]["converted_all"] for a in areas)
assert told["shown"] | {"projects": 0} == {"projects": 0, "converted": 506, "grounded": 293, "open": 181} and told["shown"]["projects"] == len(lst)
gone = [e for e in cen if e.get("completed")]
cen = [e for e in cen if not e.get("completed")]
assert sum(a["central"]["completed"] for a in areas) == len(gone) == len(build.data("mospi_done.json"))
assert sum(a["central"]["n"] for a in areas) == len(cen) and near(sum(a["central"]["cost"] for a in areas), sum(derive.amount(e)[0] or 0 for e in cen))
assert near(sum(a["central"]["spent"] for a in areas), sum(derive.newest(e, "spent")["crore"] for e in cen if derive.newest(e, "spent")))
assert sum(a["others"] for a in areas) == len(index) - len(lst) - len(cen) - len(gone) and len(by["districts"]) == 28
x = read("stats/extra/projects.json")["matrix"]["district"]
assert all((v[0] or 0) == by["districts"][u]["list"]["crore"] and (v[3] or 0) == by["districts"][u]["central"]["cost"] for u, v in zip(x["units"], x["values"]))
assert any("Original completion date" == d["topic"]["en"] for d in item["p:vijayawada-gudur-third-line"]["disagree"])  # an original date should not change: both statements stand
assert read("projects/check.json")["as_of"] == by["parts"]["central"]["as_of"] == derive.LAST and by["parts"]["central"]["source"] == derive.MO
assert not any(w in json.dumps(e, ensure_ascii=False) for e in item.values() for w in ("{percent}", "{month}", "{first}", "{spent}"))
assert all(m.get("of", {}).get("crore") for e in item.values() for m in e.get("money", []) if m["what"] == "spent" and derive.cost_of(e))
assert len(list(csv.reader((OUT / "projects/check.csv").open(encoding="utf-8-sig", newline="")))) == len(check) + 1 and not any(row[k]["sec"] == "list" and not row[k].get("checked") for k in check)

# 5. Ids: every id of ids.json is still there, and the order of the rows does not matter
known = json.loads((HERE / "data/ids.json").read_text("utf-8"))
gone = {k for k in set(known) - set(row) if known[k]["sec"] != "opened"}  # a page read again may take an opened entry back; its id stays reserved
assert set(row) <= set(known) and not gone, sorted(gone)
rows = [copy.deepcopy(e) for e in build.items if e["sec"] == "list"]
want = {json.dumps([derive.Ids.of(e), e.get("page")], sort_keys=True): [] for e in rows}
for e in rows:
    want[json.dumps([derive.Ids.of(e), e.get("page")], sort_keys=True)].append(e["id"])
for start in ("full", "empty"):
    results = set()
    for seed in range(5):
        again = copy.deepcopy(rows)
        random.Random(seed).shuffle(again)
        for e in again:
            e["id"] = "p:" + build.re.sub("[^a-z0-9]+", "-", e["name"]["en"].lower()).strip("-")[:48].strip("-")
        ids = derive.Ids(HERE / ("data/ids.json" if start == "full" else "data/none.json"))
        ids.assign(again)
        got = {}
        for e in again:
            got.setdefault(json.dumps([derive.Ids.of(e), e.get("page")], sort_keys=True), []).append(e["id"])
        if start == "full":
            assert {k: sorted(v) for k, v in got.items()} == {k: sorted(v) for k, v in want.items()}
        results.add(json.dumps({k: sorted(v) for k, v in got.items()}, sort_keys=True))
    assert len(results) == 1, start
new = derive.Ids(HERE / "data/ids.json")
extra = copy.deepcopy(rows[0]) | {"id": rows[0]["id"], "official_name": "A new company", "money": [{"crore": 1}]}
new.assign([extra, *copy.deepcopy(rows)])
assert extra["id"] not in known  # a new row never takes the id of an old one

# 6. Groups, search, words
groups = read("projects/groups.json")
assert all(len(g["members"]) > 1 and all(item[m]["group"] == k for m in g["members"]) for k, g in groups.items())
found = read("search/projects.json")["rows"]
assert len(found) == len(index) and all(isinstance(r[3], (int, float)) and isinstance(r[4], (int, float)) for r in found)
assert all("contract ended before the work was complete" in e["today"]["en"].lower() for e in item.values() if e["status"] == "stalled" and e["status_as_of"] == "2024-12")
assert all(x.get("as_of") for e in item.values() for k in ("money", "jobs", "facts") for x in e.get(k) or [])  # no number without a date
assert {e["promoter"].split(";")[0].split(",")[0] for e in item.values() if "APCRDA" in e.get("promoter", "")} == {"Andhra Pradesh Capital Region Development Authority (APCRDA)"}

# 7. Wikipedia (docs/council/promise.md, Q1), disagreements, later reading rounds
with (HERE.parents[1] / "sources.csv").open(encoding="utf-8", newline="") as f:
    wiki = {r["id"] for r in csv.DictReader(f) if "wikipedia.org" in r["url"]}
pins = {"src:wikipedia-coordinates"}
for e in item.values():
    used = set(opened.used_by(e)) - pins
    for d in e.get("disagree") or []:
        assert not {v["source"] for v in d["views"]} & wiki and len({v["source"] for v in d["views"]}) > 1, e["id"]
    assert not any(f["kind"] in ("official", "measured") or opened.WIKI_NOTE not in f["note"]["en"] for f in e.get("facts") or [] if f["source"] in wiki), e["id"]
    assert e["confidence"] == "low" or not (used <= wiki and used or any(m["source"] in wiki for m in e.get("money") or []) or (e.get("target") or {}).get("source") in wiki), e["id"]
    assert all(s["source"] and s["kind"] == "planned" for s in e.get("steps") or [])
assert not any(v["topic"]["en"] not in derive.ORIGINAL and len({opened.who(s["source"])[0] for s in v["views"]}) < 2 for e in item.values() for v in e.get("disagree") or [] if any("mospi" in s["source"] for s in v["views"]))  # the ministry does not contradict itself by going on
for (id_, topic) in derive.OTHER_THINGS | derive.TWICE:  # different things are no disagreement (the survey's 53.47 %, 77 % and 23 % of the dam neither), and none stands there twice
    assert topic not in [d["topic"]["en"] for d in item[id_]["disagree"]], (id_, topic)
for (id_, topic) in derive.OTHER_THINGS:
    assert len([t for t in item[id_]["timeline"] if t["text"]["en"].startswith(topic + ": ")]) > 1, (id_, topic)
assert not any("53.47" in json.dumps(d) for d in item["p:polavaram"]["disagree"]) and any('overall 53.47%; works alone 77%; "23% progress is achieved considering Land Acquisition and Rehabilitation & Resettlement"' in t["text"]["en"] for t in item["p:polavaram"]["timeline"])
said = {i: json.dumps(item[i], ensure_ascii=False) for i in ("p:vijayawada-metro", "p:nellore-railway-station", "p:berger-paints-hindupur", "p:berger-paints-india-expansion")}  # found by the final test of 31 December 2026
assert "10,118" not in said["p:vijayawada-metro"] and "38.4" not in said["p:vijayawada-metro"] and "among 17" not in said["p:nellore-railway-station"]  # no subtraction of ours, nothing the page does not say
assert item["p:berger-paints-india-expansion"]["name"]["en"] in item["p:berger-paints-hindupur"]["today"]["en"] and item["p:berger-paints-hindupur"]["name"]["en"] in item["p:berger-paints-india-expansion"]["today"]["en"]
names = [(e["district"], e["name"]["en"].lower()) for e in item.values() if e["sec"] == "list"]
assert len(names) == len(set(names))  # the paper's rows of one company in one district can be told apart

# 8. Words: Telugu for every visible text of an important project, Indian grouping of figures, dates that are over, parts and wholes
import telugu  # noqa: E402
NO_TELUGU = set()  # (id, English) of important projects that may stay without
bare = [(e["id"], p, t["en"]) for e in item.values() for p, t in telugu.texts(e) if not t.get("te") and p not in ("pin", "site.other.pin")]  # names of places may stay in Latin letters: a guess would be worse
assert not [b for b in bare if item[b[0]].get("flag") and (b[0], b[2]) not in NO_TELUGU], [b for b in bare if item[b[0]].get("flag")]
assert not [t["en"] for e in item.values() for _, t in telugu.texts(e) if t["en"] != telugu.indian(t["en"])]
assert telugu.indian("150,000 and 1,234 and 12,345,678.5 of 4,447") == "1,50,000 and 1,234 and 1,23,45,678.5 of 4,447" and telugu.indian("1,50,000") == "1,50,000"
assert not [e["id"] for e in item.values() if e["sec"] == "list" and e["district"] and any(f["value"] == "several districts" for f in e["facts"])]
assert not [e["id"] for e in item.values() if not e.get("today") and e["status"] not in ("operating", "cancelled") and (e.get("target") or {}).get("source") == derive.SES and e["target"]["date"] < derive.AS_OF[:4]]
x = {"status": "construction", "status_as_of": "2026-10", "future": {"en": "The company plans trials for October 2026 and sales for May 2028.", "te": "తెలుగు."}}
for _ in range(2):
    derive.lapsed(x)
assert x["future"]["en"].count("the plan for October 2026 was met") == 1 and "2028 మే" not in x["future"]["te"]
x = {"timeline": [{"date": "1996-03", "type": "milestone", "text": {"en": "Foundation stone."}}, {"date": "2026-02", "type": "started", "text": {"en": "Stone for the lining of the feeder canal."}}]}
derive.begun(x)
assert x["timeline"][1]["type"] == "milestone"
if bare:
    print("without Telugu:", len(bare), sorted({(b[1], b[2]) for b in bare})[:20])


# 9. The facts opened again (reopened.py): every row of the file that asks for something has an entry in the table, and the new state is in the build
import joined, reopened  # noqa: E402,E401
assert reopened.numbers() == {r[0] for r in reopened.ROWS} and len(reopened.numbers()) == 29
for id_, (paper_, day_) in reopened.STAGE_PAPER.items():
    e = item["p:" + id_]
    assert (e["status_source"], e["status_as_of"], e["checked"]) == (paper_, day_, day_) and paper_ in {t["source"] for t in e["timeline"]}, id_
assert all(item["p:" + i]["status"] == "preparation" for i in reopened.PREPARATION) and all(item["p:" + i]["status"] == "announced" for i in reopened.ANNOUNCED)
for e in item.values():  # the contract's rule for whoever comes next: land given by an order or the cabinet, or a foundation stone, is more than "approved"
    words = " ".join([(e.get("today") or {}).get("en", ""), *(t["text"]["en"] for t in e["timeline"])])
    if e["sec"] in ("list", "opened") and e["status"] == "approved" and e["id"] != "p:neradi-barrage":  # neradi: the calendar plans the stone
        assert not build.re.search(r"[Cc]abinet clears the land|has allotted (?!a pumped)|foundation stone|cleared the land|allotted (?:almost|about|\d)", words), e["id"]
failed = [(no, id_, what, key) for no, id_, what, key, new in reopened.ROWS if not reopened.holds(item["p:" + id_], what, key, new)]
assert not failed, failed
assert not [k for k in [*joined.JOIN, *joined.LEFT_OUT] if "p:" + k in item]  # joined or left out: never a second entry
assert item["p:upper-sileru-psp"]["status"] == "construction" and item["p:upper-sileru-psp"]["target"]["date"] == "2029-02"
assert not [e["id"] for e in item.values() if e["status"] == "cancelled" and (e.get("target") or e.get("future"))]


def reading():
    """An invented reading round, in memory."""
    src = lambda n, day, kind="press": {"url": f"https://{n}.test/x", "publisher": n, "date": day, "type": kind}  # noqa: E731
    e = {"id": "p:lemon", "name": {"en": "Lemon port"}, "kind": "port", "sec": "opened", "status": "construction", "status_as_of": "2026-11-10", "confidence": "medium", "district": "d:1", "timeline": [], "money": [], "today": {"en": "Old.", "te": "పాత"},
         "target": {"date": "2027-10", "first_target": "2026-01", "source": "src:a"}, "facts": [{"key": "length", "value": 5, "unit": "km", "as_of": "2026-12-01", "kind": "reported", "source": "src:a", "note": {"en": "Quay."}}]}
    r = opened.Round("2026-12-31", {}, {})
    r.update(e, {"slug": "lemon", "status": "approved", "status_as_of": "2026-05-01", "sources": [src("melon", "2026-05-01")], "today_en": "Older text.", "target": {"date": "2030-01", "source_url": "https://melon.test/x"},
                 "facts": [{"key": "length", "value": 4, "unit": "km", "as_of": "2026-05", "text": "Quay.", "source_url": "https://melon.test/x"}]})
    assert (e["status"], e["today"]["en"], e["target"]["date"], e["facts"][0]["value"]) == ("construction", "Old.", "2027-10", 5) and len(r.log) == 4, r.log
    new = {"slug": "lemon", "status": "partly_operating", "status_as_of": "2026-12-28", "confidence": "high", "sources": [src("papaya", "2026-12-28", "official"), {"url": "https://en.wikipedia.org/wiki/Lemon", "publisher": "Wikipedia", "date": None, "type": "other"}],
           "today_en": "First berth open.", "target": {"date": "2028-03", "source_url": "https://papaya.test/x"}, "money": [{"crore": 90, "what": "sanctioned", "as_of": "2026-12-28", "source_url": "https://papaya.test/x", "text": "x"}],
           "facts": [{"key": "length", "value": 6, "unit": "km", "as_of": "2026-12-28", "text": "Quay.", "source_url": "https://papaya.test/x"}, {"key": "area", "value": 7, "unit": "acres", "as_of": "2026", "text": "Yard.", "source_url": "https://en.wikipedia.org/wiki/Lemon"}],
           "steps": [{"by": "2030", "text_en": "Four berths.", "source_url": "https://papaya.test/x"}, {"by": "2035", "text_en": "No address."}], "timeline": [{"date": "2028-03", "type": "completed", "text_en": "Completion planned.", "source_url": "https://papaya.test/x"}],
           "disagree": [{"topic": "Size", "views": [{"text": "6", "source_url": "https://papaya.test/x"}, {"text": "8", "source_url": "https://en.wikipedia.org/wiki/Lemon"}]}]}
    for _ in range(2):  # reading a file twice changes nothing
        r.update(e, copy.deepcopy(new))
        assert (e["status"], e["confidence"], e["today"], e["target"]["date"], e["target"]["first_target"], len(e["facts"]), e["facts"][0]["value"], e["facts"][0]["kind"]) == ("partly_operating", "high", {"en": "First berth open."}, "2028-03", "2026-01", 2, 6, "official")
        assert [s["by"] for s in e["steps"]] == ["2030"] and r.n["steps without a source dropped"] and [t["type"] for t in e["timeline"]] == ["target"] and not e["disagree"] and [m["crore"] for m in e["money"]] == [90]
    opened.encyclopaedia(e)
    assert e["confidence"] == "high" and opened.WIKI_NOTE in e["facts"][1]["note"]["en"]
    e["money"] = [{"crore": 5, "what": "sanctioned", "as_of": "2026", "source": e["facts"][1]["source"]}]
    opened.encyclopaedia(e)
    assert e["confidence"] == "low" and e["money"][0]["what"] == "estimate" and opened.WIKI_CARD["en"] in e["today"]["en"]
    views = lambda *v: {"timeline": [], "disagree": [{"topic": {"en": "Cost"}, "views": [{"text": {"en": n + day}, "source": n + day} for n, day in v]}]}  # noqa: E731
    of = lambda s: (s[:1], s[1:])  # noqa: E731
    assert len(derive.disagreements(views(("a", "2026-10-01"), ("b", "2026-12-15")), of)) == 1
    assert derive.disagreements(views(("a", "2026-02-01"), ("b", "2026-12-15")), of) == [] == derive.disagreements(views(("a", "2026-12-01"), ("a", "2026-12-15")), of)


reading()

# 10. Places (sites.py): no mark outside its district, `exact` only with its own rule, a village only once, nothing from a map service
import sites  # noqa: E402
place = json.loads((HERE / "data/sites.json").read_text("utf-8"))
wrong = [e["id"] for e in item.values() if e.get("site") and e["at"] and e["kind"] not in sites.LINES and e["district"] and not sites.within(e["at"], e["district"], 3000 if e["kind"] == "port" else 700)]
assert not wrong, wrong
for k, s in place.items():
    assert k in item and item[k]["kind"] not in sites.LINES, k
    assert not sites.MAPS.search(sites.urlsplit(s["url"]).netloc), k
    if (item[k].get("site") or {}).get("result") != s["result"]:
        assert item[k]["at"] and (s["result"] in ("village", "town", "area") or item[k]["position"] == "exact"), k  # the older mark is at least as near
        continue
    if s["result"] == "area":
        assert item[k]["at"] is None and item[k]["position"] == "district" and "pin" not in item[k], k
        continue
    assert s["pin"]["en"] and s["at"] and (s["position"] != "exact" or s["result"] == "site" and s["radius_m"] <= 300 and s["how"] in ("osm_object", "paper_coordinates")), k
    assert s["how"] != "paper_coordinates" or s["position"] != "exact" or not s.get("reported"), k
    assert row[k]["at"] == item[k]["at"], k
assert sites.plain("Atchuthapuram") == sites.plain("Achutapuram") or sites.plain("Tutipala") == sites.plain("Thootipala")
assert sites.village("Regulapadu", "d:743")[0] is None and sites.village("Thullur", "d:506", "Thullur")[0]  # a name that repeats needs its mandal
assert sites.village("Neradi", "d:519", "Bhamini")[0] is None  # the other village of this name, in another mandal
assert sites.look({"id": "p:x", "result": "village", "how": "named_place_only", "village": "Neradi", "mandal": "Bhamini", "url": "https://paper.test/x"}, {"id": "p:x", "name": {"en": "X"}, "kind": "dam", "district": "d:519"})[1]["district"] == "d:743"  # old border
probe = {"id": "p:x", "result": "site", "at": [79.9, 14.4], "how": "paper_coordinates", "radius_m": 200, "url": "https://paper.test/x", "publisher": "x", "kind": "company"}
own_ = lambda **k: sites.look({**probe, **k}, {"id": "p:x", "name": {"en": "X"}, "kind": "industry", "district": "d:515"})  # noqa: E731
assert own_()[0] == ["place missing"] and own_(place="Plant")[1]["position"] == "exact" and own_(place="Plant", kind="press")[1]["position"] == "approximate" and own_(place="Plant", radius_m=900)[1]["position"] == "approximate"
assert own_(at=[82.0, 17.0], place="Plant")[0] and own_(url="https://maps.google.com/x", place="Plant")[0] and own_(place="Plant", note="Sy. No. 12")[0] and sites.look(probe, {"id": "p:x", "kind": "road"})[0]
print(f"fine: {len(index)} entries, {len(ran_out)} with a passed date (all with lateness), {seen_break} with a break, {len(check)} rows in the check, {len(cells)} cells, {len(groups)} groups")
