"""Step 4: sheets with then and now for looking at single points.

    python -m pipelines.space.change_eye sample MAP.npz SCENES.pickle OUT SEED [EACH] [UNFLAGGED]

Points of the three kinds and unflagged points in mixed order, numbers only: the kinds are in key.json, to be opened after judging."""
from __future__ import annotations
import json, pickle, random, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from pipelines.base.imagery import read, tone
from .change_grid import BACK, CELL, N
from .change_map import land

import math
import shapely


def middle(rc, at): return at[0] * N * CELL + (rc[1] + .5) * CELL, (at[1] + at[3]) * N * CELL - (rc[0] + .5) * CELL


def picture(use, lon, lat, metres, px, years):
    """Middle of the clear pictures of the season, `metres` wide on the ground, 8 bit colour."""
    R = 6378137; mx, my = math.radians(lon) * R, math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * R; h = metres / 2 / math.cos(math.radians(lat))
    here = shapely.Point(lon, lat); near = [s for (q, y), l in use.items() if y in years for s in l if s["shape"].contains(here)]
    near = sorted(near, key=lambda s: s["cloud"])[:4]
    layers = [a for a in (read(s, (mx - h, my - h, mx + h, my + h), px) for s in near) if a is not None]
    if not layers: return Image.new("RGB", (px, px), (255, 0, 255))
    st = np.sort(np.stack(layers), 0); n = (st[:, 0] != 32767).sum(0)
    return Image.fromarray(np.moveaxis(tone(np.take_along_axis(st, np.maximum(n - 1, 0)[None, None].repeat(3, 1) // 2, 0)[0]), 0, -1))


def pair(use, lon, lat, metres=1000, px=100, show=230, mark=CELL):
    ims = [picture(use, lon, lat, metres, px, y).resize((show, show), Image.BICUBIC) for y in ((2018,), (2026,))]
    out = Image.new("RGB", (show * 2 + 4, show), "white"); out.paste(ims[0], (0, 0)); out.paste(ims[1], (show + 4, 0))
    if mark:
        d = ImageDraw.Draw(out); r = mark / metres * show / 2 + 2
        for x in (show / 2, show * 1.5 + 4): d.rectangle((x - r, show / 2 - r, x + r, show / 2 + r), outline=(255, 40, 40))
    return out


def sheet(pairs, names, path, across=4):
    w, h = pairs[0].size; rows = -(-len(pairs) // across); im = Image.new("RGB", (across * (w + 14), rows * (h + 22)), "white"); d = ImageDraw.Draw(im)
    for i, (p, n) in enumerate(zip(pairs, names)):
        x, y = i % across * (w + 14), i // across * (h + 22); im.paste(p, (x, y + 16)); d.text((x + 3, y + 2), str(n) + "   2018 | 2026", fill="black")
    im.save(path, quality=88)


if __name__ == "__main__":
    z = np.load(sys.argv[2]); k, at = z["k"], tuple(int(v) for v in z["at"]); use = pickle.loads(Path(sys.argv[3]).read_bytes()); out = Path(sys.argv[4]); out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(int(sys.argv[5])); each = int(sys.argv[6]) if len(sys.argv) > 6 else 40; none = int(sys.argv[7]) if len(sys.argv) > 7 else 50
    pts = []
    for kind in (1, 2, 3, 0):
        rc = np.argwhere(k == kind if kind else (k == 0) & land(at)); pts += [(kind, *map(int, rc[i])) for i in rng.sample(range(len(rc)), min(len(rc), each if kind else none))]
    rng.shuffle(pts)
    where = [BACK.transform(*middle(p[1:], at)) for p in pts]
    with ThreadPoolExecutor(12) as pool: pairs = list(pool.map(lambda p: pair(use, *p), where))
    for i in range(0, len(pts), 20): sheet(pairs[i:i + 20], range(i + 1, i + 21), out / f"sheet{i // 20 + 1}.jpg")
    (out / "key.json").write_text(json.dumps([{"n": i + 1, "kind": p[0], "cell": p[1:]} for i, p in enumerate(pts)]))
    print(len(pts), "points")
