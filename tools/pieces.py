"""Cut a big file into equal pieces so that hosts with a small file limit can serve it.

python tools/pieces.py IN.pmtiles OUTDIR --size 20000000
Writes OUTDIR/<name>/000000, 000001, ... and prints the `pieces` object for the catalogue.
"""
import argparse, json
from pathlib import Path
a = argparse.ArgumentParser(); a.add_argument("src"); a.add_argument("outdir"); a.add_argument("--size", type=int, default=20_000_000)
o = a.parse_args(); src = Path(o.src); d = Path(o.outdir) / src.name; d.mkdir(parents=True, exist_ok=True); n = 0
with src.open("rb") as f:
    while chunk := f.read(o.size):
        (d / f"{n:06d}").write_bytes(chunk); n += 1
print(json.dumps({"size": o.size, "count": n, "total": src.stat().st_size}))
