"""Write out/stats/extra/index.json anew from the files that lie beside it. Run it after a merge: every builder adds a name to that one line, so it conflicts.

python tools/extras.py
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "out/stats/extra"
SKIP = {"index.json", "finder-minutes.json"}  # the second is only a stand-in for reach.json

if __name__ == "__main__":
    names = sorted(p.name for p in HERE.glob("*.json") if p.name not in SKIP)
    (HERE / "index.json").write_text(json.dumps(names, separators=(",", ":")), "utf-8")
    print(names)
