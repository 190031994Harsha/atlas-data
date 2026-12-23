"""Short matching lines of fetched pages, without anything the no-label rules forbid: lines_of_pages.py PAGES OUT REGEX"""
import re, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pipelines.common.no_label import NoLabel
src, out, want = Path(sys.argv[1]), Path(sys.argv[2]), re.compile(sys.argv[3], re.I); out.mkdir(exist_ok=True); rules = NoLabel()
more = re.compile(r"sailor|soldier|armed forces|defen[cs]e|vice admiral|command\b", re.I)
shutil.copy(src / "index.json", out / "index.json")
for f in sorted(src.glob("*.txt")):
    # a page that speaks of such a place anywhere loses the neighbouring lines too
    L = f.read_text("utf-8").splitlines(); bad = {i for i, l in enumerate(L) if more.search(l) or not rules.name_ok(l)}
    keep = [l.strip()[:320] for i, l in enumerate(L) if want.search(l) and not any(j in bad for j in range(i - 4, i + 5))]
    (out / f.name).write_text("\n".join(keep[:60]), "utf-8")
