"""Rows of real satellite pictures for the cards: one place, the same cut-out, one clear dry-season day for each year.

    python -m pipelines.space.rows make OUT [--pbf RAW.osm.pbf] [--only ID ...]     pictures, OUT/index.json, OUT/rows.zip
    python -m pipelines.space.rows sheet OUT SHEETS                                 contact sheets for the look by eye

Every picture is ONE Sentinel-2 scene with its true day, never a mix. Of all clear scenes the days are chosen so that they lie close together in the
calendar. The same curve for all; haze is taken off and
light and colour of the years are evened out within a row (`even`); the site says so. Older scenes are moved by whole pixels onto the newest.
`--pbf`: places at or beside areas that the no-label rules clear are taken out in memory, before anything is fetched. No output says so.
"""
from __future__ import annotations
import argparse, io, json, math, re, threading, zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
import numpy as np
import shapely
from PIL import Image, ImageDraw
from pipelines.base import imagery as im

ROOT = Path(__file__).resolve().parents[2]
YEARS = (2017, 2019, 2021, 2023, 2025, 2026)
W, H, M = 512, 384, 10.0                     # pixels and metres of one pixel on the ground
CLEAR = 0.99                                 # share of the cut-out without cloud, shadow or missing data
VEIL = 700                                   # blue of the darkest tenth above the clearest year (reflectance x 10000)
LIMIT = 25_000                               # bytes of a picture


def box(at):
    """Cut-out in web mercator, north up, 5.1 by 3.8 km on the ground."""
    k = 1 / math.cos(math.radians(at[1])); x = math.radians(at[0]) * 6378137; y = 6378137 * math.asinh(math.tan(math.radians(at[1])))
    return x - W / 2 * M * k, y - H / 2 * M * k, x + W / 2 * M * k, y + H / 2 * M * k


def ground(at): a, b, c, d = box(at); return shapely.box(*im.lonlat(a, b), *im.lonlat(c, d))


def places() -> list[dict]:
    own = json.loads((ROOT / "pipelines/space/places.json").read_text(encoding="utf-8"))
    out = [{"id": p["id"], "at": p["at"], "name": p["name"]} for p in own["places"]]
    keep = set(own["keep"])          # looked at by eye: the work can be seen in the picture. A new project needs a look before it comes in.
    for r in json.loads((ROOT / "out/projects/index.json").read_text(encoding="utf-8")):
        if r.get("at") and r["position"] != "district": out.append({"id": r["id"], "at": r["at"], "name": r["name"], "near": r["position"] != "exact"})
    out += own.get("new", [])        # projects that the list of this branch does not know yet
    seen = {}
    for p in out:
        if p["id"] in keep or p["id"].startswith("y:") or p in own.get("new", []): seen.setdefault(p["id"], p)
    for i, names in own["not"].items():          # days with cloud or haze that the scene classification missed, found by eye
        if i in seen: seen[i]["not"] = names
    for i, at in own["aim"].items():             # the cut-out moved so that the work itself is in it; the pin stays where it is
        if i in seen: seen[i]["aim"] = at
    return list(seen.values())


_lists, _levels, _lock = {}, {}, threading.Lock()


def once(store, key, make):
    with _lock: lock = store.setdefault(key, [threading.Lock(), None])
    with lock[0]:
        if lock[1] is None: lock[1] = make()
    return lock[1]


def scenes(square, year):
    """All dry-season scenes of a square: path, day, shape, cloud. Kept for the run."""
    def make():
        keys = []
        for month in (1, 2, 3):
            body = im.get(f"{im.BUCKET}/?list-type=2&delimiter=/&prefix=sentinel-s2-l2a-cogs/{square}/{year}/{month}/").decode()
            keys += re.findall(r"<Prefix>([^<]+L2A/)</Prefix>", body)
        def one(p):
            try: j = json.loads(im.get(f"{im.BUCKET}/{p}{p.split('/')[-2]}.json"))
            except Exception: return None
            q = j["properties"]; old = float(q.get("s2:processing_baseline", "0") or 0) >= 4 and not q.get("earthsearch:boa_offset_applied", False)
            return {"path": f"{im.BUCKET}/{p}", "cloud": q["eo:cloud_cover"], "shift": 1000 if old else 0, "shape": shapely.from_geojson(json.dumps(j["geometry"])), "day": q["datetime"][:10], "name": p.split("/")[-2]}
        with ThreadPoolExecutor(8) as pool: return [s for s in pool.map(one, keys) if s and s["cloud"] < 70]
    return once(_lists, (square, year), make)


def window(path, name, b, w=W, h=H):
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.transform import from_bounds
    from rasterio.vrt import WarpedVRT
    for n in range(3):
        try:
            with rasterio.open(path + name + ".tif") as src, WarpedVRT(src, crs="EPSG:3857", transform=from_bounds(*b, w, h), width=w, height=h, resampling=Resampling.nearest if name == "SCL" else Resampling.cubic) as v: return v.read(1)
        except Exception:
            if n == 2: return None


def clear(scene, b):
    """Share of the cut-out without cloud, shadow or gap, and the haze: blue of the darkest tenth of it."""
    c = window(scene["path"], "SCL", b, W // 4, H // 4)
    if c is None: return 0.0, 0.0
    good = ~np.isin(c, (0, 1, 3, 8, 9, 10))
    ok = float(good.mean())
    if ok < CLEAR: return ok, 0.0
    blue = window(scene["path"], "B02", b, W // 4, H // 4)
    if blue is None: return 0.0, 0.0
    low = float(np.percentile(blue[good], 10))
    # Some scenes of 2025 are already corrected although their description does not say so: land is never darker than nothing.
    if low < scene["shift"]: scene["shift"] = 0
    return ok, low - scene["shift"]


def even(raw):
    """Evens out light and colour of the years: the dark tenth and the middle of the LAND in the cut-out are brought to what is usual in the row (the median
    of all years), band by band, the spread by a third at most. Water is left out of the measure, so a new lake does not shift the colours of the fields."""
    marks = {}
    for y, a in raw.items():
        land = a[0] > a[2] + 80                     # water is not redder than blue
        if land.mean() > 0.1: marks[y] = np.percentile(a[:, land], (10, 50), axis=1)
    if len(marks) < 3: return
    low, mid = np.median(list(marks.values()), axis=0)
    for y, (l, m) in marks.items():
        gain = np.clip((mid - low) / np.maximum(m - l, 60), 0.75, 1.33)[:, None, None]
        raw[y] = ((raw[y] - m[:, None, None]) * gain + mid[:, None, None]).astype(np.int32)


def doy(day): d = date.fromisoformat(day); return (d - date(d.year, 1, 1)).days


def choose(options: dict[int, list[dict]]) -> dict[int, dict]:
    """One scene for each year, so that the days of the year lie as close together as possible; among equal days the clearest."""
    years = {y: s for y, s in options.items() if s}
    if not years: return {}
    least = min(s["haze"] for l in years.values() for s in l)
    cost = lambda s, d: abs(doy(s["day"]) - d) + 200 * (1 - s["clear"]) + s["cloud"] / 10 + max(0, s["haze"] - least - 100) / 8
    best = min(range(5, 90), key=lambda d: sum(min(cost(s, d) for s in l) for l in years.values()))
    chosen = {y: min(l, key=lambda s: cost(s, best)) for y, l in years.items()}
    return {y: s for y, s in chosen.items() if s["haze"] < least + VEIL}      # a veil over the land: better no picture


def move(a, ref, most=2):
    """Whole-pixel shift of `a` onto `ref` (phase correlation of the brightness), at most two pixels."""
    f = [np.fft.rfft2((g := x.mean(0).astype(np.float32)) - g.mean()) for x in (a, ref)]
    c = f[1] * np.conj(f[0]); r = np.fft.irfft2(c / np.maximum(np.abs(c), 1e-6), s=a.shape[1:])
    s = [(dy, dx) for dy in range(-most, most + 1) for dx in range(-most, most + 1)]
    dy, dx = max(s, key=lambda t: r[t[0] % r.shape[0], t[1] % r.shape[1]])
    return np.roll(a, (dy, dx), (1, 2)), (dy, dx)


def row(place, folder):
    b, g = box(place.get("aim", place["at"])), ground(place.get("aim", place["at"]))
    squares = im.squares(g)
    near4 = ThreadPoolExecutor(3)
    def options(year):
        near = sorted((dict(s) for q in squares for s in scenes(q, year) if s["shape"].contains(g) and s["day"] not in place.get("not", ())), key=lambda s: s["cloud"])[:9]
        for s, c in zip(near, near4.map(lambda s: clear(s, b), near)): s["clear"], s["haze"] = c; yield s
    chosen = choose({y: [s for s in options(y) if s["clear"] >= CLEAR] for y in YEARS})
    raw = {}
    for y, s in chosen.items():
        pad = [window(s["path"], n, b) for n in ("B04", "B03", "B02")]
        if any(p is None for p in pad): continue
        lev = once(_levels, (s["path"], s["shift"]), lambda: (im.level(t := {"path": s["path"], "shift": s["shift"]}), t)[1])
        raw[y] = np.stack(pad).astype(np.int32) - s["shift"] - lev["level"][:, None, None]
    if len(raw) < 4 or max(raw) < 2025: return None
    even(raw)
    last = raw[max(raw)]; shots = []
    for y in sorted(raw):
        a, by = (raw[y], (0, 0)) if raw[y] is last else move(raw[y], last)
        p = folder / place["id"].replace(":", "-"); p.mkdir(parents=True, exist_ok=True)
        pic = Image.fromarray(np.moveaxis(im.tone(a), 0, -1))
        for q in (72, 64, 56, 48, 40, 32, 25):
            d = io.BytesIO(); pic.save(d, "WEBP", quality=q, method=6)
            if d.tell() <= LIMIT: break
        (p / f"{y}.webp").write_bytes(d.getvalue()); s = chosen[y]
        shots.append({"y": y, "day": s["day"], "scene": s["name"], "bytes": d.tell(), "q": q, "moved": by})
    return {**place, "box": [round(v, 5) for v in g.bounds], "shots": shots}


def allowed(rows, pbf):
    from pipelines.common.osm_filter import cut_areas
    from pipelines.common.no_label import NoLabel
    rules = NoLabel(); areas = cut_areas(pbf)              # in memory only
    if not len(areas): raise SystemExit("the filter found nothing at all: the extract is not usable")
    return [r for r in rows if rules.name_ok(r["name"]["en"]) and not len(areas.tree.query(ground(r.get("aim", r["at"])), predicate="intersects"))]


def make(out, pbf, only):
    todo = [p for p in places() if not only or p["id"] in only]
    if pbf: todo = allowed(todo, pbf)
    pics = out / "pictures"; pics.mkdir(parents=True, exist_ok=True)
    def one(p):
        try: return row(p, pics)
        except Exception as e: print("failed", type(e).__name__, flush=True); return None
    with ThreadPoolExecutor(16) as pool: rows = [r for r in pool.map(one, todo) if r]
    (out / "log.json").write_text(json.dumps(rows, ensure_ascii=False))
    index = [{**{k: r[k] for k in ("id", "at", "box")}, **({"name": r["name"]} if not r["id"].startswith("p:") else {}), **({"near": True} if r.get("near") else {}),
              "shots": [[s["y"], s["day"], s["scene"]] for s in r["shots"]]} for r in rows]
    (out / "index.json").write_text(json.dumps({"credit": "Contains modified Copernicus Sentinel data", "size": [W, H], "metres": M, "rows": index}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    with zipfile.ZipFile(out / "space.zip", "w", zipfile.ZIP_STORED) as z:
        for f in sorted(pics.rglob("*.webp")): z.write(f, f.relative_to(pics))
    print(len(rows), "rows,", sum(len(r["shots"]) for r in rows), "pictures,", (out / "space.zip").stat().st_size // 1000, "KB")
    if len(rows) < len(todo) * 0.7: raise SystemExit("too many rows without pictures: nothing is handed over")


def sheet(out, folder, each=7):
    rows = json.loads((out / "log.json").read_text()); folder.mkdir(parents=True, exist_ok=True); w, h = 330, 247
    for n in range(0, len(rows), each):
        im2 = Image.new("RGB", (w * len(YEARS), (h + 16) * each), "white"); d = ImageDraw.Draw(im2)
        for i, r in enumerate(rows[n:n + each]):
            for s in r["shots"]:
                x, y = YEARS.index(s["y"]) * w, i * (h + 16)
                im2.paste(Image.open(out / "pictures" / r["id"].replace(":", "-") / f"{s['y']}.webp").resize((w - 4, h)), (x, y + 14))
                d.text((x + 2, y + 1), f"{s['day']} q{s['q']} {s['moved']}" + (f"  {r['id']}"[:34] if s is r["shots"][0] else ""), fill="black")
        im2.save(folder / f"{n // each:02d}.jpg", quality=85)


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("what"); a.add_argument("out", type=Path); a.add_argument("folder", type=Path, nargs="?"); a.add_argument("--pbf"); a.add_argument("--only", nargs="*"); o = a.parse_args()
    make(o.out, o.pbf, o.only) if o.what == "make" else sheet(o.out, o.folder)
