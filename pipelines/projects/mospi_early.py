"""Read table 7 (all ongoing projects) of the MoSPI flash reports January to June 2025: another layout and other project codes than later.

python pipelines/projects/mospi_early.py FOLDER_WITH_PDFS OUT.json [WORDS.json]
WORDS: list of project codes; only pages with one of them and their neighbours are read (finding the ruled lines takes about 3 seconds a page).
OUT: {"2025-01": [{state, n, name, agency, code, approved, doc, revised, anticipated, cost, spent, percent, page}, ...]}
"""
import json, re, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import pymupdf

MON = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}


def day(t):
    t = re.sub(r"[(){}\s]", "", t or "")
    if m := re.fullmatch(r"(\d{1,2})[/-](\d{4})", t):
        return f"{m[2]}-{int(m[1]):02d}"
    if m := re.fullmatch(r"([A-Z][a-z]{2})-(\d{2})(\d{2})?", t):
        return f"{m[2] + m[3] if m[3] else '20' + m[2]}-{MON[m[1]]:02d}"


def num(t):
    t = re.sub(r"[(){},\s]", "", t or "")
    return float(t) if re.fullmatch(r"\d+(\.\d+)?", t) else None


def read(path, words=None):
    doc, rows, state = pymupdf.open(path), [], None
    texts = [p.get_text() for p in doc]
    start = next(i for i, t in enumerate(texts) if i > 5 and re.search(r"Table:-7\. Project List: Ongoing Projects as of", t))
    near = {i + k for i, t in enumerate(texts) for k in (-1, 0, 1) if words is None or any(w in t for w in words)}
    for i, page in enumerate(doc):
        if i < start or i not in near:
            continue
        for table in page.find_tables().tables:
            for r in table.extract():
                if len(r) != 9 or not re.fullmatch(r"\d+", (r[2] or "").strip()):
                    continue
                state = " ".join((r[0] or "").split()) or state
                cell = " ".join((r[3] or "").split())
                m = re.search(r"\(([A-Z]?\d{6,9})\s*\)\s*$", cell)
                dates, cost = (r[5] or "").split("\n"), (r[6] or "").split("\n")
                head = cell[:m.start()].strip() if m else cell
                a = re.search(r"\(([^()]*)\)\s*$", head)
                rows.append({"state": state, "n": int(r[2]), "name": head[:a.start()].strip() if a else head, "agency": a[1].strip() if a else None, "code": m[1] if m else None, "approved": day(r[4]),
                             "doc": next((day(d) for d in dates if d.strip()[:1].isdigit()), None), "revised": next((day(d) for d in dates if d.strip()[:1] == "("), None), "anticipated": next((day(d) for d in dates if d.strip()[:1] == "{"), None),  # by the brackets: a missing original date must not be filled by the revised one
                             "cost": num(cost[0]), "spent": num(r[7]), "percent": num(r[8]), "page": i + 1})
    return rows


if __name__ == "__main__":
    files = [f for f in sorted(Path(sys.argv[1]).glob("MoSPI*.pdf")) if re.search(r"_(\d{4}-\d{2})_", f.name)[1] < "2025-07"]
    out, words = {}, json.load(open(sys.argv[3])) if len(sys.argv) > 3 else None
    with ProcessPoolExecutor() as pool:
        for f, rows in zip(files, pool.map(read, files, [words] * len(files))):
            month = re.search(r"_(\d{4}-\d{2})_", f.name)[1]
            print(month, len(rows), "rows | last", rows[-1]["n"], "| no code", sum(not r["code"] for r in rows), "| no date", sum(not r["doc"] for r in rows), "| states", len({r["state"] for r in rows}))
            out[month] = rows
    json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False)
