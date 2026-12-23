"""Only the few lines of fetched pages that a builder needs to read a figure. Never whole articles.

python tools/lines.py PAGES_FOLDER OUT_FOLDER "regex of wanted words"

A line is kept if it matches, is short enough and holds no e-mail address or telephone number. A page that speaks of a place
which no map may label loses the neighbouring lines too. At most 40 lines of 300 characters for each page.
"""
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipelines.common.no_label import NoLabel  # noqa: E402  (without the filter nothing is handed over)

pages, out, wanted = Path(sys.argv[1]), Path(sys.argv[2]), re.compile(sys.argv[3] or r"\d", re.I)
out.mkdir(parents=True, exist_ok=True)
rules = NoLabel()
delicate = re.compile(r"sailor|soldier|armed forces|defen[cs]e|vice admiral|command\b|missile|warship|garrison", re.I)
private = re.compile(r"[\w.+-]+@[\w-]+\.\w|(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
shutil.copy(pages / "index.json", out / "index.json")
for page in sorted(pages.glob("*.txt")):
    lines = [" ".join(line.split()) for line in page.read_text("utf-8", "replace").splitlines()]
    bad = {i for i, line in enumerate(lines) if delicate.search(line) or not rules.name_ok(line)}
    keep = [line[:300] for i, line in enumerate(lines)
            if line and wanted.search(line) and not private.search(line) and not any(j in bad for j in range(i - 4, i + 5))]
    (out / page.name).write_text("\n".join(keep[:40]) + "\n", "utf-8")
    print(page.name, len(lines), "lines,", min(len(keep), 40), "handed over")
