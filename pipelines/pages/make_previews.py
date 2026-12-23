"""One preview picture for messages for every mandal and district: our own mosaic, the outline, the name in Telugu and English.

    python pipelines/pages/make_previews.py OUT_FOLDER --imagery imagery.pmtiles --units units.pmtiles [--data out] [--only 5109,502]

Writes OUT_FOLDER/<code>.jpg (600 x 315, below 30 KB each, below 20 MB together) and OUT_FOLDER/previews.zip.
Needs: pmtiles, mapbox-vector-tile, shapely, numpy, Pillow with libraqm (Telugu shaping). Fonts: fonts/ beside this file, Anek Telugu, OFL.
"""
from __future__ import annotations
import argparse, gzip, io, json, math, os, re, sys, time, zipfile
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import mapbox_vector_tile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, features
from pmtiles.reader import MmapSource, Reader
from shapely import affinity
from shapely.geometry import box, shape
from shapely.ops import unary_union

ROOT, FONTS = Path(__file__).resolve().parents[2], Path(__file__).resolve().parent / "fonts"
W, H, BAND, MOST = 600, 315, 92, 26_000
TILE = 512
YELLOW, DARK = (255, 208, 74), (28, 22, 6)
R: dict[str, Reader] = {}


def world(lon: float, lat: float) -> tuple[float, float]:
    """Web Mercator, 0 to 1."""
    return (lon + 180) / 360, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2


def setup(imagery: str, units: str) -> None:
    for k, p in (("imagery", imagery), ("units", units)):
        R[k] = Reader(MmapSource(open(p, "rb")))


def outline(uid: str, bbox: list[float]):
    """The outline from the vector tiles: cut each tile at its edge, then join. Unit: world 0 to 1."""
    layer = "mandal" if uid[0] == "m" else "district"
    x0, y0 = world(bbox[0], bbox[3]); x1, y1 = world(bbox[2], bbox[1])
    z = max(6, min(12, math.floor(math.log2(3 / max(x1 - x0, y1 - y0))))); n = 2 ** z
    parts = []
    for x in range(int(x0 * n - .02), int(x1 * n + .02) + 1):
        for y in range(int(y0 * n - .02), int(y1 * n + .02) + 1):
            raw = R["units"].get(z, x, y)
            if not raw:
                continue
            t = mapbox_vector_tile.decode(gzip.decompress(raw), default_options={"y_coord_down": True}).get(layer)
            for f in t["features"] if t else []:
                p = f["properties"]
                if p["id"] == uid or uid in str(p.get("with", "")).split(","):
                    g = shape(f["geometry"]).buffer(0).intersection(box(0, 0, t["extent"], t["extent"]))
                    parts.append(affinity.affine_transform(g, [1 / t["extent"], 0, 0, 1 / t["extent"], x, y]))
    if not parts:
        return None
    g = unary_union([p.buffer(.0015) for p in parts]).buffer(-.0015)
    return affinity.scale(g, 1 / n, 1 / n, origin=(0, 0))


@lru_cache(maxsize=160)
def tile(z: int, x: int, y: int):
    raw = R["imagery"].get(z, x, y)
    return Image.open(io.BytesIO(raw)).convert("RGBA") if raw else None


def picture(cx: float, cy: float, size: float) -> Image.Image:
    """The mosaic around the middle; size = width of the picture in world units."""
    z = max(7, min(11, math.ceil(math.log2(W / size / TILE)))); n = 2 ** z * TILE
    x0, y0, w, h = (cx - size / 2) * n, (cy - size * H / W / 2) * n, size * n, size * n * H / W
    big = Image.new("RGBA", (math.ceil(w) + 2, math.ceil(h) + 2), (18, 34, 48, 255))
    ox, oy = math.floor(x0), math.floor(y0)
    for x in range(ox // TILE, (ox + big.width) // TILE + 1):
        for y in range(oy // TILE, (oy + big.height) // TILE + 1):
            t = tile(z, x, y)
            if t:
                big.paste(t, (x * TILE - ox, y * TILE - oy), t)
    return big.convert("RGB").resize((W, H), Image.LANCZOS, box=(x0 - ox, y0 - oy, x0 - ox + w, y0 - oy + h))


def font(name: str, size: int, weight: int | None = None):
    f = ImageFont.truetype(str(FONTS / name), size, layout_engine=ImageFont.Layout.RAQM)
    if weight:
        f.set_variation_by_axes([weight])
    return f


def fit(d: ImageDraw.ImageDraw, text: str, name: str, size: int, width: int, weight: int | None = None):
    while True:
        f = font(name, size, weight)
        if d.textlength(text, font=f) <= width or size <= 12:
            return f
        size -= 2


def telugu(d: ImageDraw.ImageDraw, x: float, y: float, text: str, size: int, middle: bool = False, width: int = W, **how) -> float:
    """Writes Telugu; full stops and digits come from the Latin font, because the Telugu file has none. Returns the width."""
    runs = [r for r in re.split(r"([!-~]+)", text) if r]
    while True:
        fonts = [font("anek-latin.woff2", size, 700) if r[0].isascii() and r[0] != " " else font("anek-telugu-bold.woff2", size) for r in runs]
        parts = [d.textlength(r, font=f, language="te") for r, f in zip(runs, fonts)]
        if sum(parts) <= width or size <= 12:
            break
        size -= 2
    x -= sum(parts) / 2 if middle else 0
    for r, f, w in zip(runs, fonts, parts):
        d.text((x, y), r, font=f, anchor="ls", language="te", **how); x += w
    return sum(parts)


def make(unit: dict) -> tuple[str, bytes | None]:
    uid = unit["id"]; g = outline(uid, unit["bbox"])
    if g is None or g.is_empty:
        return uid, None
    x0, y0, x1, y1 = g.bounds
    room_w, room_h = W - 48, H - BAND - 22                    # the outline stands above the band with the name
    size = max((x1 - x0) / room_w, (y1 - y0) / room_h) * W    # world units over the width of the picture
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + size / W * (H / 2 - (12 + room_h / 2))
    im = picture(cx, cy, size)
    ring = lambda k: [[((x - cx) / size * W * k + W * k / 2, (y - cy) / size * W * k + H * k / 2) for x, y in r.coords]
                      for p in (g.geoms if hasattr(g, "geoms") else [g]) if p.area * (W / size) ** 2 > 3 for r in [p.exterior, *p.interiors] if len(r.coords) > 3]
    # everything outside is darker, the name stands on a dark band
    k = 3; mask = Image.new("L", (W * k, H * k), 0); md = ImageDraw.Draw(mask)
    for r in ring(k): md.polygon(r, fill=255)
    a = np.asarray(im, dtype=np.float32); inside = np.asarray(mask.resize((W, H), Image.BOX), dtype=np.float32)[..., None] / 255
    a = np.clip(a * (.6 + .5 * inside), 0, 255)
    ramp = np.clip((np.arange(H) - (H - BAND - 26)) / 40, 0, 1)[:, None, None] * .82
    im = Image.fromarray((a * (1 - ramp) + np.array([10, 16, 24], dtype=np.float32) * ramp).astype(np.uint8))
    line = Image.new("RGBA", (W * k, H * k), (*YELLOW, 0)); ld = ImageDraw.Draw(line)
    for r in ring(k): ld.line(r, fill=(*DARK, 220), width=5 * k, joint="curve")
    for r in ring(k): ld.line(r, fill=(*YELLOW, 255), width=int(2.3 * k), joint="curve")
    line = line.resize((W, H), Image.LANCZOS); im.paste(line, (0, 0), line)
    d = ImageDraw.Draw(im)
    te, en = unit["name"].get("te"), unit["name"]["en"]
    kind = ("మండలం", "mandal") if uid[0] == "m" else ("జిల్లా", "district")
    if te:
        telugu(d, W / 2, H - 58, te, 42, middle=True, width=W - 40, fill="white")
        k_font = font("anek-telugu-bold.woff2", 15); label = f"{en} {kind[1]}"
        e_font = fit(d, label, "anek-latin.woff2", 19, W - 140, 600)
        w1, w2 = d.textlength(kind[0], font=k_font, language="te"), d.textlength(label, font=e_font); x = (W - w1 - w2 - 14) / 2
        d.text((x, H - 27), kind[0], font=k_font, fill=YELLOW, anchor="ls", language="te"); d.text((x + w1 + 14, H - 27), label, font=e_font, fill="white", anchor="ls")
    else:
        d.text((W / 2, H - 50), en, font=fit(d, en, "anek-latin.woff2", 40, W - 40, 700), fill="white", anchor="ms")
    if unit.get("outline"):                                   # some mandals share one outline: say so
        together = f"ఒకే సరిహద్దులో {unit['shared']} మండలాలు"; more = f"one outline for {unit['shared']} mandals"
        telugu(d, 12, 20, together, 13, fill="white", stroke_width=2, stroke_fill=DARK)
        d.text((12, 37), more, font=font("anek-latin.woff2", 13, 600), fill="white", anchor="ls", stroke_width=2, stroke_fill=DARK)
    d.text((12, H - 7), "Bharat Atlas", font=font("anek-latin.woff2", 13, 700), fill=YELLOW, anchor="ls")
    d.text((W - 10, H - 7), "Contains modified Copernicus Sentinel data 2026", font=font("anek-latin.woff2", 10, 400), fill=(214, 220, 226), anchor="rs")
    for q in range(84, 20, -4):
        buf = io.BytesIO(); im.save(buf, "JPEG", quality=q, optimize=True, progressive=True)
        if buf.tell() <= MOST:
            break
    return uid, buf.getvalue()


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("out", type=Path); a.add_argument("--imagery", required=True); a.add_argument("--units", required=True)
    a.add_argument("--data", type=Path, default=ROOT / "out"); a.add_argument("--only", default="")
    o = a.parse_args(); t = time.time()
    if not features.check("raqm"):
        print("Pillow has no libraqm: Telugu letters would be joined wrongly. Stopped.", file=sys.stderr); return 2
    only = set(filter(None, o.only.split(",")))
    units = [u for f in ("districts", "mandals") for u in json.loads((o.data / f"units/{f}.json").read_text(encoding="utf-8"))["units"]]
    for u in units:
        if u.get("outline"):
            u["shared"] = sum(x.get("outline") == u["outline"] for x in units)
    units = [u for u in units if not only or u["id"][2:] in only]
    o.out.mkdir(parents=True, exist_ok=True); sizes, missing = {}, []
    with Pool(os.cpu_count(), setup, (o.imagery, o.units)) as pool, zipfile.ZipFile(o.out / "previews.zip", "w", zipfile.ZIP_STORED) as z:
        for uid, raw in pool.imap(make, units, chunksize=8):
            if raw is None:
                missing.append(uid); continue
            (o.out / f"{uid[2:]}.jpg").write_bytes(raw); z.writestr(f"{uid[2:]}.jpg", raw); sizes[uid] = len(raw)
    total, most = sum(sizes.values()), max(sizes.values(), default=0)
    print(f"{len(sizes)} pictures, {total / 1e6:.1f} MB, largest {most} bytes, without outline: {missing or 'none'}, {time.time() - t:.0f} s")
    return 0 if not missing and most < 30_000 and total < 20_000_000 else 1


if __name__ == "__main__":
    raise SystemExit(main())
