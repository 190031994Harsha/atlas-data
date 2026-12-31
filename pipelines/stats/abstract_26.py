"""Figures of the 26 districts of 2024 from the Statistical Abstract, input `abs26.json` of regroup.py.

python pipelines/stats/abstract_26.py ABSTRACT.pdf ABSTRACT.txt OUT.json      (ABSTRACT.txt: pdftotext -layout ABSTRACT.pdf)
"""
import json, re, sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).parent))
import abstract  # noqa: E402

pdf, text, target = sys.argv[1:4]
doc, pages = pymupdf.open(pdf), Path(text).read_text("utf-8", "replace").split("\f")
want = {t[0] for t in abstract.TABLES.values()} | {"18.8"}
out = {w: [] for w in want}
for i, t in enumerate(pages[:-1]):
    numbers = set(re.findall(r"(?i)table\s*[-–:.]*\s*(\d+\.\d+)(?!\d)", t[:1500]))
    if len(numbers) > 4:  # list of contents
        continue
    for w in numbers & want:
        out[w].append((i + 1, [x.extract() for x in doc[i].find_tables().tables]))
Path(target).write_text(json.dumps(abstract.read(out)), "utf-8")
