"""python pipelines/changes/test_changes.py   (run changes.py first: the files in out/changes are tested too)"""
import json, re
from pathlib import Path
from xml.etree import ElementTree as ET
import changes as c

ROOT = Path(__file__).resolve().parents[2]
# rules on made-up series
P = lambda *s: {"code": "1", "series": [list(x) for x in s]}  # noqa: E731
OTHER = {"code": "2", "series": [[f"2026-0{m}", 5.0, 0, "2027-01", 9.0] for m in range(1, 6)]}


def kinds(*s):
    r = c.from_reports([P(*s), OTHER], {"1": "p:a"})
    return [(m, i["what"], i["against"]) for m in sorted(r) for i in r[m]]


J, F, M, A, Y = (f"2026-0{m}" for m in range(1, 6))
row = lambda m, p=5.0, d="2027-01", k=9.0: (m, p, 0, d, k)  # noqa: E731
still = [row(M), row(A), row(Y)]
assert kinds(row(J), row(F), *still) == []
assert kinds(row(J, d=None), row(F), *still) == []                                                    # null to a date is no move
assert kinds(row(J, 4), row(F), *still) == [(F, "moved_on", J)]
assert kinds(row(J, 20), row(F), *still) == [(F, "restated", J)]
assert kinds(row(J, 5.9), row(F), *still) == []                                                       # fall of 1 or less
assert c.percent_kind(5, 20) == "moved_on" and c.percent_kind(5, 20.1) == "restated" and c.percent_kind(90, 100) == "moved_on"
assert kinds(row(J, 4), row(M), row(A), row(Y)) == [(M, "moved_on", J)]                               # missed one report: own `against`, neither gone nor new
assert kinds(row(J, d="2026-02"), row(F), *still) == [(F, "date_renewed", J)]                         # the old month is the month of the report
assert kinds(row(J, d="2026-03"), row(F), *still) == [(F, "date_later", J)]
assert kinds(row(J, d="2027-02"), row(F), *still) == [(F, "date_earlier", J)]
assert kinds(row(J, k=9.4), row(F), *still) == [] and kinds(row(J, k=20.0), row(F), *still) == [(F, "cost_changed", J)]
assert kinds(row(F), *still) == [(F, "first_seen", None)]
assert kinds(row(J), row(F)) == [(M, "gone", F)]
twice = [{"id": "p:a", "code": "1", "report": m, "completed_on": None} for m in (A, M)]
assert [(m, i["what"]) for m, x in c.from_reports([P(row(J), row(F)), OTHER], {"1": "p:a"}, twice).items() for i in x] == [(M, "finished")]  # first list counts, completed is not gone
# builds
full = lambda pid: {"progress": [{"source": "src:mospi-2026-10" if pid == "p:m" else "src:x"}], "money": [{"what": "announced", "source": "src:x"}], "target": {"source": "src:x"}}  # noqa: E731
old = {"p:m": ["construction", 5, None, None, "2026-10"], "p:o": ["approved", None, None, 10, "2026-10"], "p:s": ["approved", None, None, 10, "2026-10"]}
new = {"p:m": ["construction", 9, None, None, "2026-11"], "p:o": ["construction", 3, None, 10, "2026-11"], "p:s": ["construction", None, None, 10, "2026-10"], "p:n": ["announced", None, None, 1, "2026-11"]}
got, corrected, gone = c.from_builds(old, new, full, "2026-12-30", "2026-12-23")
assert [(i["id"], i["what"]) for i in got if i["id"] != "p:n"] == [("p:o", "status")] and corrected == 1 and gone == 0  # MoSPI figures are not counted twice
assert [i["what"] for i in got if i["id"] == "p:n"] == ["added"]
assert c.from_builds(new, new, full, "2026-12-30", "2026-12-23")[0] == []
back = [{**got[0], "before": got[0]["after"], "after": got[0]["before"]}]
assert len(c.merge(got, back)) == len(got) - 1
# sentences
assert c.sentence("2026-10", {"moved_on": 45, "date_renewed": 15, "finished": 2})["en"] == "In October 2026: 45 projects moved on. 2 projects were listed as completed. 15 dates due by October were moved to a later month."
assert c.sentence("2026-05", {"date_renewed": 1, "date_later": 1})["en"] == "In May 2026: 1 date due by May was moved to a later month. 1 date still ahead was moved later still."
assert "అక్టోబర్\u200cలోపు ఉన్న 15 గడువులను తర్వాతి నెలలకు మార్చారు." in c.sentence("2026-10", {"date_renewed": 15})["te"] and "మేలోపు ఉన్న ఒక గడువును" in c.sentence("2026-05", {"date_renewed": 1})["te"]
assert c.sentence("2026-10", {"moved_on": 1})["te"].startswith("2026 అక్టోబర్\u200cలో: ఒక ప్రాజెక్టులో")
assert c.te_in("2026-08") == "2026 ఆగస్టులో" and c.money(1234567.5) == "12,34,567.5" and c.money(300) == "300"

# Corrections of the atlas are no news
o_, n_ = {"p:x": ["construction", None, "2028", 100, "2026-10"]}, {"p:x": ["preparation", None, "2028-08", 160, "2026-12"]}
full_ = lambda pid: {"money": [{"what": "sanctioned", "source": "src:o-a"}], "timeline": [{"source": "src:o-a"}], "target": {"source": "src:o-a"}}  # noqa: E731
assert c.from_builds(o_, n_, full_, "2026-12-31", "2026-12-23")[0] == []
assert [i["what"] for i in c.from_builds(o_, {"p:x": ["operating", None, "2029-02", 100, "2026-12"]}, full_, "2026-12-31", "2026-12-23")[0]] == ["status", "date_later"]
assert [i["what"] for i in c.from_builds(o_, {"p:x": ["cancelled", None, "2028", 100, "2026-12"]}, full_, "2026-12-31", "2026-12-23")[0]] == ["status"]

# Every month since October 2026 a second way: straight from the rows, in the words of the rules, without from_reports
read = lambda n: json.loads((ROOT / f"pipelines/projects/data/{n}.json").read_text("utf-8"))  # noqa: E731
D = read("mospi_ap") + [r for r in read("mospi_done") if "series" in r]


def again(month):
    got, edge = {k: 0 for k in c.KEYS}, int(month[:4]) * 12 + int(month[5:])
    for p in D:
        before = {s[0]: s for s in p["series"] if s[0] < month}
        now = next((s for s in p["series"] if s[0] == month), None)
        if not now:
            continue
        if not before:
            got["first_seen"] += 1
            continue
        prev = before[max(before)]
        step = round(now[1] - prev[1], 6)
        got["restated"] += step > 15 or step < -1
        got["moved_on"] += 0 < step <= 15
        if prev[3] and now[3]:
            x, y = (int(d[:4]) * 12 + int(d[5:]) for d in (prev[3], now[3]))
            got["date_renewed"] += y > x and x <= edge
            got["date_later"] += y > x and x > edge
            got["date_earlier"] += y < x
        got["cost_changed"] += abs(now[4] - prev[4]) >= 1
    return got


# completed projects: distinct codes in the raw text of the file, by report month
raw = (ROOT / "pipelines/projects/data/mospi_done.json").read_text("utf-8")
listed = {}
for code, month in sorted(re.findall(r'"code": ?"(\d+)".*?"report": ?"([\d-]+)"', raw), key=lambda x: x[1]):
    listed.setdefault(code, month)
index = json.loads((ROOT / "out/changes/index.json").read_text("utf-8"))
by = {m["month"]: m for m in index["months"]}
for month in sorted({s[0] for p in D for s in p["series"] if s[0] >= "2026-10"}):
    mine = again(month) | {"finished": list(listed.values()).count(month)}
    assert by[month]["counts"] == mine, (month, by[month]["counts"], mine)
    print(month, "counted twice:", mine)
assert all(m["counts"]["finished"] == list(listed.values()).count(m["month"]) for m in index["months"]) and sum(m["counts"]["finished"] for m in index["months"]) == len(listed)
keys = [i["key"] for m in index["months"] for i in json.loads((ROOT / "out/changes" / m["file"]).read_text("utf-8"))["items"]]
assert len(keys) == len(set(keys))
july = {i["id"]: i["what"] for i in json.loads((ROOT / "out/changes/2026-07.json").read_text("utf-8"))["items"] if i["what"] in ("moved_on", "restated")}
assert july["p:nadikude-srikalahasti-line"] == july["p:gooty-pendakallu-doubling"] == "restated"
# files
src = {ln.split(",")[0] for ln in (ROOT / "sources.csv").read_text("utf-8").splitlines()}
for m in index["months"]:
    f = json.loads((ROOT / "out/changes" / m["file"]).read_text("utf-8"))
    assert f["month"] == m["month"] and all(i["source"] in src and i["seen"] and c.rules.ok(i["name"]["en"]) for i in f["items"])
    assert sum(m["counts"].values()) == len(f["items"]) and not re.search(r"\d{4}-\d{2}|\bback\b", m["text"]["en"] + m["text"]["te"])
N, ids, feeds = "{http://www.w3.org/2005/Atom}", {}, sorted((ROOT / "out/changes").glob("feed-*.xml"))
assert len(feeds) == 29
for p in feeds:
    root = ET.parse(p).getroot()
    entries = root.findall(N + "entry")
    assert root.tag == N + "feed" and len(entries) <= 50 and root.find(f"{N}author/{N}name").text == "Bharat Atlas"
    for e in [root, *entries]:
        assert e.find(N + "id").text.startswith("urn:bharat-atlas:") and e.find(N + "title").text and re.fullmatch(r"\d{4}-\d\d-\d\dT00:00:00\+05:30", e.find(N + "updated").text)
    own = [e.find(N + "id").text for e in entries]
    assert len(own) == len(set(own)) and all(e.find(f"{N}link[@rel='via']").get("href").startswith("http") for e in entries)
    assert all(not x.get("href").startswith("http") for e in [root, *entries] for x in e.findall(N + "link") if x.get("rel") != "via") and "github" not in p.read_text("utf-8")
print(len(feeds), "feeds well-formed, all tests passed")
