"""Height of the street along each ride, eleven points from start to end, from Copernicus GLO-30 (src:copernicus-dem): heights.json {slug: [m, ...]}.

    python pipelines/towns/cities/heights.py [--b] [slug ...]     --b: writes heights-b.json (branch towns-b); only the named towns are made anew, without names all with a ride. Reads only the needed pieces from the open bucket; needs rasterio; run it when a ride changes
The camera of a ride needs them until the map has loaded its own heights, otherwise it starts below the land.
"""
import json, math, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import rasterio

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[2] / "out/cities"
NAME = "Copernicus_DSM_COG_10_N{:02d}_00_E{:03d}_00_DEM"


def points(line, n=11):
    d = [0.0]
    for a, b in zip(line, line[1:]): d.append(d[-1] + math.hypot((a[0] - b[0]) * math.cos(math.radians(a[1])), a[1] - b[1]))
    for k in range(n):
        want = d[-1] * k / (n - 1)
        i = max(1, next((i for i, x in enumerate(d) if x >= want - 1e-12), len(d) - 1))
        t = (want - d[i - 1]) / ((d[i] - d[i - 1]) or 1)
        yield [line[i - 1][j] + (line[i][j] - line[i - 1][j]) * t for j in (0, 1)]


def town(item):
    slug, tid = item
    way = list(points(json.loads((OUT / f"{tid[2:]}.json").read_text("utf-8"))["ride"]["line"]))
    out = []
    for x, y in way:
        name = NAME.format(math.floor(y), math.floor(x))
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="30"), rasterio.open(f"/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/{name}/{name}.tif") as f:
            r, c = f.index(x, y)
            part = sorted(f.read(1, window=((r - 1, r + 2), (c - 1, c + 2)), boundless=True, fill_value=0).ravel())
            out.append(round(float(part[2])))   # a low one of nine: the model stands on roofs and trees
    return slug, out


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a != "--b"]
    file = HERE / ("heights-b.json" if "--b" in sys.argv else "heights.json")
    codes, had = json.loads((HERE / "towns.json").read_text()), json.loads(file.read_text()) if file.exists() else {}
    want = {s: i for s, i in codes.items() if (s in names if names else True) and (OUT / f"{i[2:]}.json").exists() and json.loads((OUT / f"{i[2:]}.json").read_text("utf-8")).get("ride")}
    with ThreadPoolExecutor(4) as pool: got = {**had, **dict(pool.map(town, want.items()))}
    file.write_text("{\n" + ",\n".join(f' "{k}": {v}' for k, v in got.items()) + "\n}\n")
    for k in want: print(k, got[k])
