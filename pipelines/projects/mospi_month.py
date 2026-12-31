"""Adds one more monthly report to the data of the project build.

python pipelines/projects/mospi_month.py NEW.json DONE.json KNOWN.json [codes to leave out, separated by commas]
NEW, DONE: what the workflow build-projects.yml hands over on try/facts3-mospi (mospi.json, done.json), already filtered by the no-label rules.
KNOWN: the full reading (mospi.py) of the report before. A project that stood there and is not in our data was left out by hand on purpose and stays out.
Works of the state that leave the list and stand in the table of completed projects move to data/mospi_done.json with their old id; new ones need a line in central_ap.tsv,
telugu_names.tsv and positions.json (the program names the codes). First dates: the original date of a new project is its first date.
"""
import json, sys
from pathlib import Path

D = Path(__file__).parent / "data"
load = lambda p: json.loads(Path(p).read_text("utf-8"))  # noqa: E731
FIELDS = ("n", "page", "approved", "doc", "start", "doc_revised", "cost", "cost_revised", "spent", "percent")


def main(new, done, known, leave=""):
    (month, rows), = load(new).items()
    now, before = {r["code"]: r for r in rows}, {r["code"] for r in next(iter(load(known).values()))}
    leave = set(leave.split(",")) | {"618412"}  # tagged with the wrong state in every report
    title = {ln.split("\t")[0]: ln.split("\t") for ln in (D / "central_ap.tsv").read_text("utf-8").splitlines()}
    line = lambda r: [month, r["percent"], r["spent"], r["doc_revised"] or r["doc"], r["cost_revised"] or r["cost"]]  # noqa: E731
    ap, india, over = load(D / "mospi_ap.json"), load(D / "mospi_india.json"), load(D / "mospi_done.json")
    ours, listed, finished = {r["code"] for r in ap}, {r["code"] for r in india}, {r["code"]: r for r in load(done)}
    keep, gone = [], []
    for r in ap:
        n = now.get(r["code"])
        if not n:
            gone.append(r["code"])
            continue
        r.update({k: n[k] for k in FIELDS if not (k == "cost_revised" and n[k] is None)})
        r["series"] = [s for s in r["series"] if s[0] != month] + [line(n)]
        keep.append(r)
    for r in rows:
        if r["code"] not in ours | before | leave and "Andhra" in (r.get("state") or ""):
            assert r["code"] in title, f"{r['code']} needs a line in central_ap.tsv: {r['name']}"
            keep.append({**r, "series": [line(r)]})
    silent = [c for c in gone if c not in finished]
    for c in gone:
        if c in finished and c not in {r["code"] for r in over}:
            over.append({"id": "p:" + title[c][1], **finished[c], "series": next(r["series"] for r in ap if r["code"] == c)})  # its past stays in "What changed"
    fields = list(india[0])
    out = [{k: now[r["code"]].get(k) for k in fields} for r in india if r["code"] in now]
    out += [{k: r.get(k) for k in fields} for r in rows if r["code"] not in ours | listed | before | leave and "Andhra" not in (r.get("state") or "")]
    for name, x in (("mospi_ap.json", keep), ("mospi_india.json", out)):
        (D / name).write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")), "utf-8")
    (D / "mospi_done.json").write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in over) + "\n]\n", "utf-8")
    print(month, "state:", len(ap), "->", len(keep), "| completed", len(gone) - len(silent), "| gone without a word", silent, "| other states:", len(india), "->", len(out))


main(*sys.argv[1:])
