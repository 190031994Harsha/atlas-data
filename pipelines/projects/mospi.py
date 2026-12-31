"""Read table 6 (all ongoing projects) of MoSPI flash reports, July 2025 and later, by coordinates.

python pipelines/projects/mospi.py FOLDER_WITH_PDFS OUT.json
OUT: {"2026-10": [{code, legacy, name, agency, ministry, sector, state, approved, start, doc, doc_revised, cost, cost_revised, spent, percent, page}, ...]}
Every report is checked: serial numbers without gaps, as many project codes as serial numbers.
"""
import json, multiprocessing, re, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import pymupdf

DATE = re.compile(r"\(?(\d{2})/(\d{4})\)?$")
NUM = re.compile(r"\(?-?[\d,]+(\.\d+)?\)?$")


def value(t):
    t = t.strip("()").replace(",", "")
    return float(t) if re.fullmatch(r"-?\d+(\.\d+)?", t) else None


def day(t):
    m = DATE.match(t)
    return f"{m[2]}-{m[1]}" if m and int(m[2]) >= 1950 else None  # "01/1900" stands for a missing date


def read(path):
    doc, rows = pymupdf.open(path), []
    first = max(i for i, p in enumerate(doc) if re.search(r"Table \d+: All Ongoing Projects", p.get_text()))
    xs = sorted(w[0] for i in range(first, len(doc)) for w in doc[i].get_text("words") if DATE.match(w[4]))
    middle = (xs[len(xs) // 20] + xs[-len(xs) // 20]) / 2  # between the two columns of dates
    for i in range(first, len(doc)):
        page = doc[i]
        words = [(w[0], (w[1] + w[3]) / 2, w[2], w[4]) for w in page.get_text("words")]
        dates = [w for w in words if DATE.match(w[3])]
        if not dates:
            continue
        # columns: the serial number is the integer left of all names; dates give the middle of the table
        xs = sorted(w[0] for w in dates)
        left_date = xs[0]
        serial = sorted([w for w in words if re.fullmatch(r"\d{1,4}", w[3]) and w[0] < 72 and w[2] < 92], key=lambda w: w[1])
        # a serial number has numbers of the money and progress columns on the same height
        serial = [s for s in serial if any(abs(w[1] - s[1]) < 5 and w[0] > left_date + 100 and NUM.match(w[3]) for w in words)]
        codes = sorted([w for w in words if re.fullmatch(r"\(\d{6}\)", w[3]) and w[0] < left_date - 60], key=lambda w: w[1])
        if len(codes) != len(serial):
            print("  page", i + 1, "serials", len(serial), "codes", len(codes))
        for s, c in zip(serial, codes):
            y = s[1]
            near = [w for w in words if abs(w[1] - y) < 14 and w[0] >= left_date - 8]
            up = sorted([w for w in near if w[1] < y - 1.5], key=lambda w: w[0])
            dn = sorted([w for w in near if w[1] > y + 1.5], key=lambda w: w[0])
            mid = sorted([w for w in words if abs(w[1] - y) < 3 and w[0] > left_date + 100 and NUM.match(w[3])], key=lambda w: w[0])
            # dates by column: approval and (start) stand left of `middle`, the original date and (revised) right of it. July 2025 prints no start and no brackets.
            ds = sorted([w for w in words if abs(w[1] - y) < 14 and DATE.match(w[3])], key=lambda w: w[1])
            one, two = [w[3] for w in ds if w[0] < middle], [w[3] for w in ds if w[0] >= middle]
            plain, bracket = (lambda c: [t for t in c if t[0] != "("]), (lambda c: [t for t in c if t[0] == "("])
            pick = lambda c, k=0: day(c[k]) if len(c) > k else None  # noqa: E731
            cu = [value(w[3]) for w in up if NUM.match(w[3]) and not DATE.match(w[3])]
            cd = [value(w[3]) for w in dn if NUM.match(w[3]) and not DATE.match(w[3])]
            row = {"n": int(s[3]), "code": c[3].strip("()"), "page": i + 1,
                   "approved": pick(plain(one)), "doc": pick(plain(two)), "start": pick(bracket(one)), "doc_revised": pick(bracket(two)) or pick(plain(two), 1),
                   "cost": cu[-1] if cu else None, "cost_revised": cd[-1] if cd else None,
                   "spent": value(mid[-2][3]) if len(mid) > 1 else None, "percent": value(mid[-1][3]) if mid else None}
            rows.append(row)
    return rows


def names(path):
    """Name, agency, state, ministry and sector from the ruled tables of the newest report."""
    doc, out, ministry, sector = pymupdf.open(path), {}, None, None
    first = max(i for i, p in enumerate(doc) if re.search(r"Table \d+: All Ongoing Projects", p.get_text()))
    for i in range(first, len(doc)):
        for table in doc[i].find_tables().tables:
            for r in table.extract():
                r = [(c or "").strip() for c in r]
                line = [c for c in r if c]
                if len(line) == 1 and not line[0].startswith("Total"):
                    parts = line[0].split("\n")
                    if re.match(r"(Ministry|Department|MoRTH)", parts[0]):
                        ministry = parts[0]
                        sector = parts[1] if len(parts) > 1 else None
                    else:
                        sector = parts[0]
                    continue
                cell = next((c for c in r if re.search(r"\(\d{6}\)", c)), None)
                if not cell:
                    continue
                code = re.findall(r"\((\d{6})\)", cell)[0]
                head = cell[:cell.index(f"({code})")].strip()
                parts = head.split("\n")
                k = max((j for j, x in enumerate(parts) if x.startswith("(")), default=len(parts))
                state = " ".join(r[r.index(cell) + 1].split())
                out[code] = {"name": " ".join(" ".join(parts[:k]).split()), "agency": " ".join(parts[k:]).strip("()"), "state": state,
                             "ministry": ministry, "sector": sector}
    return out


out = {}
files = [f for f in sorted(Path(sys.argv[1]).glob("MoSPI*.pdf")) if re.search(r"_(\d{4}-\d{2})_", f.name)[1] >= "2025-07"]
with ProcessPoolExecutor(mp_context=multiprocessing.get_context("fork")) as pool:  # Python 3.14 would start this file anew in each process
    about = pool.submit(names, files[-1])
    tables = list(pool.map(read, files))
    about = about.result()
for f, rows in zip(files, tables):
    month = re.search(r"_(\d{4}-\d{2})_", f.name)[1]
    n = [r["n"] for r in rows]
    gaps = [k for k in range(1, (max(n) if n else 0) + 1) if k not in set(n)]
    print(month, len(rows), "rows, last number", max(n), "| missing numbers", gaps[:12], "| double codes", len(n) - len({r["code"] for r in rows}),
          "| no percent", sum(r["percent"] is None or r["percent"] > 100 for r in rows), "| no cost", sum(r["cost"] is None for r in rows),
          "| no revised date", sum(r["doc_revised"] is None for r in rows), flush=True)
    out[month] = rows
print("names", len(about), "| rows without a name", sum(r["code"] not in about for r in rows))
for r in rows:
    r.update(about.get(r["code"], {}))
json.dump(out, open(sys.argv[2], "w"))
