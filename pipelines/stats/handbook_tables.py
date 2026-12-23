"""Take every ruled table out of the District Handbooks 2024, page by page.

python handbook_tables.py FOLDER_WITH_PDFS OUT.json [WORKERS]
Output (stays on the building machine, never in git): {volume: [{page, table, title, rows}]}; "table" is the printed number like "2.3".
A page that continues a table without printing its number keeps the number of the page before.
"""
import json, os, pickle, re, sys, warnings
from multiprocessing import Pool
from pathlib import Path
warnings.filterwarnings("ignore")
os.environ["PYMUPDF_SUGGEST_LAYOUT_ANALYZER"] = "0"
import pymupdf  # noqa: E402

HEAD = re.compile(r"(?im)^\s*table\s*[-–:.]*\s*(\d+)\s*\.\s*(\d+)(?!\d)(.*(?:\n.*){0,3})")


WANTED = set("1.2 1.3 1.5 1.6 1.7 1.8 2.1 2.3 3.2 4.4 4.5 4.6 4.7 5.1 5.2 5.4 6.4 7.2 7.3 12.1 12.6 13.1 14.3 16.1 17.2 17.3 17.4 17.5 "
             "17.7 17.8 17.9 19.1 19.2 20.7 20.8 20.14".split())


def part(job):
    path, a, b = job
    keep = Path("hb_parts") / f"{Path(path).stem}-{a}.pkl"  # a stopped run goes on where it was
    if keep.exists():
        return pickle.loads(keep.read_bytes())
    doc, out = pymupdf.open(path), []
    for i in range(a, min(b, len(doc))):
        page = doc[i]
        text = page.get_text()
        heads = [(f"{int(m[1])}.{int(m[2])}", " ".join(m[3].split())[:160]) for m in HEAD.finditer(text)]
        if len(heads) > 5:  # list of contents
            continue
        if heads and not WANTED & {h[0] for h in heads}:
            out.append({"page": i + 1, "heads": [(0, *h) for h in heads], "tables": [], "chars": len(text)})
            continue
        ys = []
        for no, title in heads:
            hit = page.search_for(no)
            ys.append((min((r.y0 for r in hit), default=0), no, title))
        try:
            tables = [(t.bbox[1], t.extract()) for t in page.find_tables().tables]
        except Exception:  # noqa: BLE001
            tables = []
        out.append({"page": i + 1, "heads": sorted(ys), "tables": tables, "chars": len(text)})
    keep.parent.mkdir(exist_ok=True)
    keep.write_bytes(pickle.dumps((path, out)))
    return path, out


def main(folder, out, workers="4"):
    jobs = []
    for p in sorted(Path(folder).glob("*.pdf")):
        n = len(pymupdf.open(p))
        jobs += [(str(p), a, a + 10) for a in range(0, n, 10)]
    pages = {}
    with Pool(int(workers)) as pool:
        for path, rows in pool.imap_unordered(part, jobs):
            pages.setdefault(Path(path).stem.replace("-2024", ""), []).extend(rows)
    result = {}
    for vol, rows in pages.items():
        current, title, res = None, "", []
        for r in sorted(rows, key=lambda r: r["page"]):
            for y, t in r["tables"]:
                for hy, no, ti in r["heads"]:
                    if hy <= y + 40 or len(r["heads"]) == 1:
                        current, title = no, ti
                res.append({"page": r["page"], "table": current, "title": title,
                            "rows": [[None if c is None else " ".join(c.split()) for c in row] for row in t]})
            if r["heads"]:
                current, title = r["heads"][-1][1:]
        result[vol] = res
        print(vol, len(rows), "pages", len(res), "tables", len({x["table"] for x in res}), "numbers")
    json.dump(result, open(out, "w"), ensure_ascii=False)


if __name__ == "__main__":
    main(*sys.argv[1:])
