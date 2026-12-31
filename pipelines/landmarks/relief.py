"""Relief tiles round each landmark, for trial pictures on a machine that cannot reach the tile server. One at a time with a pause.
python -m pipelines.landmarks.relief public/index.json OUT"""
import json, math, sys, time, urllib.request
from pathlib import Path

items, out, want = json.load(open(sys.argv[1])), Path(sys.argv[2]), set()
for lon, lat in items:
    for z in range(5, 13):
        n = 2 ** z; x = int((lon + 180) / 360 * n); y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n); r = 1
        want |= {(z, x + i, y + j) for i in range(-r, r + 1) for j in range(-r, r + 1)}
print(len(want), "tiles"); bad = 0
for z, x, y in sorted(want):
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://tiles.mapterhorn.com/{z}/{x}/{y}.webp", headers={"User-Agent": "bharat-atlas-reader/0.2"}), timeout=20) as r: b = r.read()
        f = out / str(z) / str(x) / f"{y}.webp"; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b)
    except Exception as e:  # noqa: BLE001
        bad += 1; print(z, x, y, type(e).__name__)
        if bad > 60: break
    time.sleep(0.05)
