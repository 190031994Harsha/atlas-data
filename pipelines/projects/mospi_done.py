"""Projects that the MoSPI reports list as completed (table 3, September 2025 and later) and that touch Andhra Pradesh.   python pipelines/projects/mospi_done.py FOLDER_WITH_PDFS

Writes data/mospi_done.json: [{id, code, name, agency, state, report, page, approved, start, completed_on, doc, doc_revised, cost, cost_revised, spent}].
`completed_on` is missing where the report prints none (June 2026) or one after its own month. Titles, kinds and districts are written by hand in data/done_ap.tsv.
Names on the no-label rules are dropped without a trace.
"""
import json, re, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import pymupdf
import rules

D = Path(__file__).parent / "data"


def day(t):
    m = re.fullmatch(r"\(?(\d{2})/(\d{4})\)?", (t or "").strip())
    return f"{m[2]}-{m[1]}" if m and int(m[2]) >= 1950 else None


def num(t):
    t = (t or "").strip("() ").replace(",", "")
    return float(t) if re.fullmatch(r"\d+(\.\d+)?", t) else None


def read(path):
    month, out, on = re.search(r"_(\d{4}-\d{2})_", path.name)[1], [], False
    for i, page in enumerate(pymupdf.open(path)):
        t = page.get_text()
        if i < 20 or i > 60:
            continue
        if re.search(r"Table 5", t) or (on and re.search(r"Newly Added", t)):
            break
        on = on or "Completed Projects" in t
        for table in page.find_tables().tables if on else []:
            for r in table.extract():
                if len(r) != 7 or "Andhra" not in (r[2] or "").replace("\n", " "):
                    continue
                lines, dates, cost = r[1].split("\n"), r[4].split("\n"), r[5].split("\n")
                code = lines.pop().strip("() ")
                k = max(j for j, x in enumerate(lines) if x.startswith("("))
                a = r[3].split("\n")
                bare = [d for d in dates if not d.startswith("(")]
                doc = [d for d in dates if d.startswith("(")]
                actual = day(bare[0]) if bare else None
                out.append({"code": code, "name": " ".join(lines[:k]), "agency": " ".join(lines[k:]).strip("()"), "state": " ".join(r[2].split()), "report": month, "page": i + 1, "approved": day(a[0]), "start": day(a[1]) if len(a) > 1 else None,
                            "completed_on": actual if actual and actual <= month else None, "doc": day(doc[0]) if doc else None, "doc_revised": day(doc[1]) if len(doc) > 1 else None,
                            "cost": num(cost[0]), "cost_revised": num(cost[1]) if len(cost) > 1 else None, "spent": num(r[6])})
    return out


if __name__ == "__main__":
    files = [f for f in sorted(Path(sys.argv[1]).glob("MoSPI*.pdf")) if re.search(r"_(\d{4}-\d{2})_", f.name)[1] >= "2025-09"]
    ids = {ln.split("\t")[0]: "p:" + ln.split("\t")[1] for ln in (D / "done_ap.tsv").read_text("utf-8").splitlines()}
    with ProcessPoolExecutor() as pool:
        rows = [r for part in pool.map(read, files) for r in part]
    kept = [{"id": ids[r["code"]], **r} for r in rows if rules.ok(r["name"])]
    (D / "mospi_done.json").write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in kept) + "\n]\n", "utf-8")
    print(len(kept), "projects;", len(rows) - len(kept), "left out by the rules")
