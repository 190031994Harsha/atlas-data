"""Inside the workflow: the lines "highest temperature ever, with day and year" of the stations in Andhra Pradesh from IMD's Climatological Normals 1981-2010.

    python pipelines/safety/job_heat.py normals.txt hand/heat.txt        (normals.txt = pdftotext -layout)
Only these single lines are handed over, never the book.
"""
import re, sys
from pathlib import Path
STATIONS = ("ANANTAPUR|ANANTPUR|AROGYAVARAM|BAPATLA|CUDDAPAH|KADAPA|GANNAVARAM|KAKINADA|KALINGAPATNAM|KALINGAPATAM|KAVALI|KURNOOL|MACHILIPATNAM|MASULIPATNAM|NANDYAL|NARSAPUR|NELLORE|NIDADAVOLE|NIDADAVOLU|ONGOLE|"
            "RENTACHINTALA|TIRUPATI|TIRUPATHI|TUNI|VISAKHAPATNAM|VISHAKHAPATNAM")
pages = Path(sys.argv[1]).read_text("utf-8", "replace").split("\f")
out = []
for n, page in enumerate(pages):
    head = "\n".join(page.splitlines()[:14])
    m = re.search(rf"\b({STATIONS})\b", head, re.I)
    if not m or not re.search(r"HIGHEST", page): continue
    lines = page.splitlines()
    end = next((i for i, l in enumerate(lines) if "TOTAL OR" in l), 0)
    keep = sorted({i for i, l in enumerate(lines) if re.match(r"\s*(?:maeX|jaUna|ApaO/la)\s", l)} | {j for i, l in enumerate(lines) if re.match(r"\s*(?:maeX|jaUna)\s", l) for j in (i + 1,)} | set(range(end - 5, end + 3)))
    out.append(f"--- page {n + 1}: " + " ".join(m.group(0).split()) + "\n" + "\n".join(" ".join(lines[i].split())[:130] for i in keep if 0 <= i < len(lines) and lines[i].strip()))
Path(sys.argv[2]).write_text("\n".join(out), "utf-8")
print(len(pages), "pages,", len(out), "of stations in the state")
