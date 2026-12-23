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
    keep = [i for i, l in enumerate(lines) if re.search(r"HIGHEST|BASED|\b(?:APR|MAY|JUN)\w*\s+I\b|\bAnnual|TOTAL OR|\bMEAN\b|STATION|YEAR AND", l, re.I)]
    out.append(f"--- page {n + 1}\n" + "\n".join(" ".join(lines[i].split())[:260] for i in sorted({j for i in keep for j in (i, i + 1)} & set(range(len(lines)))))[:3500])
Path(sys.argv[2]).write_text("\n".join(out), "utf-8")
print(len(pages), "pages,", len(out), "of stations in the state")
