"""Checks the last build of out/projects/ and the rules behind it.   python pipelines/projects/test_build.py   (after build.py; writes nothing)"""
import copy, csv, json, random, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build, derive  # noqa: E402,E401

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
    assert c["at_least"] == (1 if e.get("passed") else 0) and c["late"] == e.get("late_months") == row[k].get("late_months")
    if c["at_least"]:
        assert c["late"] == derive.months(c["first"] or c["target"], c["as_of"]), k
    elif c["first"] and c["late"] and row[k]["sec"] == "central":
        assert c["late"] == derive.months(c["first"], c["target"]), k
for k, flag in (("p:vijayawada-airport-terminal", 0), ("p:kadapa-airport-terminal", 0)):
    if check[k]["as_of"] == "2026-10":
        assert check[k]["at_least"] == flag, k
old = [c for c in check.values() if c["as_of"] == "2026-10" and c["target"] and c["target"] < "2017" and c["percent"] < 100]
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
assert sum(sum(a["list"]["words"].values()) for a in areas) == len([e for e in lst if e.get("word")])
gone = [e for e in cen if e.get("completed")]
cen = [e for e in cen if not e.get("completed")]
assert sum(a["central"]["completed"] for a in areas) == len(gone) == len(build.data("mospi_done.json"))
assert sum(a["central"]["n"] for a in areas) == len(cen) and near(sum(a["central"]["cost"] for a in areas), sum(derive.amount(e)[0] or 0 for e in cen))
assert near(sum(a["central"]["spent"] for a in areas), sum(derive.newest(e, "spent")["crore"] for e in cen if derive.newest(e, "spent")))
assert sum(a["others"] for a in areas) == len(index) - len(lst) - len(cen) - len(gone) and len(by["districts"]) == 28
x = read("stats/extra/projects.json")["matrix"]["district"]
assert all((v[0] or 0) == by["districts"][u]["list"]["crore"] and (v[3] or 0) == by["districts"][u]["central"]["cost"] for u, v in zip(x["units"], x["values"]))
assert all((e.get("disagree") or []) for k, e in item.items() if k == "p:vijayawada-gudur-third-line")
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
print(f"fine: {len(index)} entries, {len(ran_out)} with a passed date (all with lateness), {seen_break} with a break, {len(check)} rows in the check, {len(cells)} cells, {len(groups)} groups")
