"""Colours of the season: the usual greenness (NDVI) of the land in each of the twelve months, for south-east India.

fetch DIR   pictures of the 16-day vegetation index of VIIRS on NOAA-20 (NASA GIBS, about 600 m a pixel here) for five years;
            the colour table is turned back into numbers; middle value (median) of the years, then the mean of each month: DIR/01.png ... 12.png
            (grey = NDVI * 200, 255 = no value). Runs on a GitHub machine: workflow spare-2 on the branch d/far-season -> branch try/season-ndvi.
build DIR IMAGERY.pmtiles
            out/season/01.webp ... 12.webp: the tint of each month, laid over the pictures by the app. It shows mostly the DIFFERENCE between the month
            and January to March, when the scenes of our own picture were taken (green where the month is greener, straw where it is drier), and a
            little the greenness of the month itself. out/season/own-edge.webp: soft edge for our own picture; out/season/around.webp: soft darkening around the state;
            out/season/index.json: corners, years, source.
"""
import io, json, re, sys, time, urllib.parse, urllib.request
from datetime import date, timedelta
from pathlib import Path
import numpy as np
from PIL import Image

LAYER, YEARS = "VIIRS_NOAA20_L3_NDVI_16Day", range(2021, 2026)
Z = 8  # the finest grid the server has; one of its pixels is 611 m
WORLD = 20037508.342789244
UA = {"User-Agent": "atlas-data build (open data)"}
# Whole tiles of zoom 8 around 76.5 to 85 E, 12.4 to 19.5 N: columns 182 to 188, rows 113 to 119.
X0, X1, Y0, Y1 = 182, 189, 113, 120


def get(url: str, start: bytes = b"") -> bytes:
    for wait in (5, 20, 60, 0):
        try:
            body = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
            if not body.startswith(start): raise ValueError(f"no picture but {body[:300]!r}")   # the server reports its troubles with status 200
            return body
        except Exception as e:
            print("again:", e, flush=True)
            if not wait: raise
            time.sleep(wait)


def table() -> np.ndarray:
    """Colour (24 bit) -> NDVI * 200; 255 where the table has no such colour."""
    xml = get("https://gibs.earthdata.nasa.gov/colormaps/v1.3/MODIS_L3_NDVI.xml").decode()
    back = np.full(1 << 24, 255, np.uint8)
    n = 0
    for entry in re.findall(r"<ColorMapEntry [^>]*>", xml):
        a = dict(re.findall(r'(\w+)="([^"]*)"', entry))
        ends = [float(v) for v in re.findall(r"-?\d+\.?\d*", a.get("value", ""))]
        if a.get("transparent") == "true" or not ends: continue
        r, g, b = (int(v) for v in a["rgb"].split(","))
        value = sum(ends[:2]) / len(ends[:2])
        if value > 1.5: value /= 10000
        back[r << 16 | g << 8 | b] = round(min(1, max(0, value)) * 200); n += 1
    print(n, "colours in the table", flush=True)
    return back


def picture(day: date, back: np.ndarray) -> np.ndarray:
    step = 2 * WORLD / 2 ** Z
    box = (X0 * step - WORLD, WORLD - Y1 * step, X1 * step - WORLD, WORLD - Y0 * step)
    q = dict(SERVICE="WMS", REQUEST="GetMap", VERSION="1.1.1", LAYERS=LAYER, STYLES="", SRS="EPSG:3857", BBOX=",".join(map(str, box)),
             WIDTH=(X1 - X0) * 256, HEIGHT=(Y1 - Y0) * 256, FORMAT="image/png", TRANSPARENT="TRUE", TIME=day.isoformat())
    im = np.asarray(Image.open(io.BytesIO(get("https://gibs.earthdata.nasa.gov/wms/epsg3857/best/wms.cgi?" + urllib.parse.urlencode(q), b"\x89PNG"))).convert("RGBA")).astype(np.uint32)
    out = back[im[..., 0] << 16 | im[..., 1] << 8 | im[..., 2]]
    seen = im[..., 3] > 0
    print(day, f"seen {seen.mean():.3f}, of it without a number {((out == 255) & seen).sum() / max(1, seen.sum()):.4f}", flush=True)
    return np.where(seen, out, 255).astype(np.uint8)


def fetch(to: Path) -> None:
    to.mkdir(parents=True, exist_ok=True)
    back = table()
    total, weight = None, None
    for k in range(23):
        years = []
        for y in YEARS:
            try: years.append(picture(date(y, 1, 1) + timedelta(16 * k), back))
            except Exception as e: print("left out:", y, k, e, flush=True)
            time.sleep(0.7)
        if len(years) < 3: raise SystemExit("fewer than three years: no usual value")
        a = np.stack(years).astype(np.float32); a[a == 255] = np.nan
        with np.errstate(all="ignore"): mid = np.nanmedian(a, axis=0)
        if total is None: total, weight = np.zeros((12, *mid.shape), np.float32), np.zeros((12, *mid.shape), np.float32)
        ok = np.isfinite(mid)
        for d in range(16):  # each day of the sixteen counts for its month
            m = (date(2023, 1, 1) + timedelta(min(364, 16 * k + d))).month - 1
            total[m][ok] += mid[ok]; weight[m][ok] += 1
    for m in range(12):
        Image.fromarray(np.where(weight[m] > 0, np.rint(total[m] / np.maximum(1, weight[m])), 255).astype(np.uint8)).save(to / f"{m + 1:02}.png", optimize=True)


def others(to: Path) -> None:
    """The two free pictures the app shows under ours, zoom 7 around the state: only to measure their colours against ours."""
    to.mkdir(parents=True, exist_ok=True)
    for name, url in (("earth", "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/BlueMarble_ShadedRelief_Bathymetry/default/GoogleMapsCompatible_Level8/7/{y}/{x}.jpeg"),
                      ("s2016", "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/7/{y}/{x}.jpg")):
        im = Image.new("RGB", (4 * 256, 4 * 256))
        for x in range(4):
            for y in range(4):
                im.paste(Image.open(io.BytesIO(get(url.format(x=91 + x, y=56 + y)))).convert("RGB"), (256 * x, 256 * y)); time.sleep(0.5)
        im.save(to / f"{name}.png")


OUT = Path(__file__).resolve().parents[2] / "out"
GREEN = ([0.15, 0.35, 0.55, 0.8], [(124, 126, 66), (98, 118, 50), (72, 104, 38), (38, 72, 30)])   # NDVI -> colour, fields to forest
STRAW = ([0.1, 0.25, 0.4, 0.6], [(176, 142, 100), (172, 146, 98), (150, 134, 82), (118, 114, 66)])


def step(a, lo, hi):
    t = np.clip((a - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def lonlat(px, py):
    """Whole-world Mercator 0..1 -> degrees."""
    return px * 360 - 180, np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * py))))


def merc(lon, lat):
    return (lon + 180) / 360, (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2


def corners(x0, x1, y0, y1):
    (w, n), (e, s) = lonlat(x0, y0), lonlat(x1, y1)
    return [[round(float(v), 6) for v in c] for c in ((w, n), (e, n), (e, s), (w, s))]


def state_mask(size, box):
    """The official outline of the state as a picture: only for distances, nothing of it is drawn as a line."""
    from PIL import ImageDraw
    x0, x1, y0, y1 = box
    im = Image.new("L", (size, size))
    for poly in json.loads((OUT / "units/ap.geojson").read_text())["features"][0]["geometry"]["coordinates"]:
        px, py = merc(*np.array(poly[0])[:, :2].T)
        ImageDraw.Draw(im).polygon(list(zip((px - x0) / (x1 - x0) * size, (py - y0) / (y1 - y0) * size)), fill=255)
    return np.asarray(im) > 0


def tints(src: Path, to: Path) -> None:
    from scipy.ndimage import gaussian_filter, uniform_filter
    raw = np.stack([np.asarray(Image.open(src / f"{m:02}.png")) for m in range(1, 13)]).astype(np.float32)
    ok = (raw < 255).all(0)
    a = np.where(raw < 255, raw / 200, 0)
    land = ok & (a.max(0) > 0.17)                       # open water stays below that all year
    w = gaussian_filter(land.astype(np.float32), 1.2)
    a = np.stack([gaussian_filter(np.where(land, m, 0), 1.2) / np.maximum(w, 1e-3) for m in a])   # no bleeding of the sea into the land
    n = a.shape[1]; i = (np.arange(n) + 0.5) / n
    lon, lat = lonlat((X0 + i * (X1 - X0)) / 2 ** Z, (Y0 + i * (Y1 - Y0)) / 2 ** Z)
    edge = np.minimum(step(np.minimum(lon - 75.95, 85.75 - lon), 0, 1.3)[None, :], step(np.minimum(lat - 11.2, 20.6 - lat), 0, 1.5)[:, None])
    shore = step(w, 0.45, 0.95) * edge
    ref = a[:3].mean(0)
    for m in range(12):
        # Mostly the difference; a little for the month itself, so that ripe paddy and forest are green and bare fields pale where nothing changes.
        v = (a[m] - ref) / 0.27 + 0.45 * step(a[m], 0.52, 0.8) - 0.45 * step(-a[m], -0.42, -0.26)
        strength = step(np.abs(v), 0.04, 1.0)
        rgb = np.stack([np.where(v >= 0, np.interp(a[m], GREEN[0], [c[k] for c in GREEN[1]]), np.interp(a[m], STRAW[0], [c[k] for c in STRAW[1]])) for k in range(3)], -1)
        alpha = strength * np.where(v >= 0, 0.42, 0.40) * shore
        # Colours are smoothed with their own strength as weight: small files, and no wrong colour shines through at the edges.
        weight = gaussian_filter(alpha, 2) + 1e-4
        rgb = np.stack([gaussian_filter(rgb[..., k] * (alpha + 1e-4), 2) / weight for k in range(3)], -1)
        small = lambda c: np.asarray(Image.fromarray(c.astype(np.float32)).resize((768, 768), Image.BOX))
        im = Image.fromarray(np.rint(np.dstack([*(small(rgb[..., k]) for k in range(3)), small(alpha) * 255])).clip(0, 255).astype(np.uint8))
        im.save(to / f"{m + 1:02}.webp", quality=45, alpha_quality=45, method=6)
        print(f"{m + 1:02}", f"{(to / f'{m + 1:02}.webp').stat().st_size // 1024} KB, greenness of the land {a[m][land].mean():.2f}")


def own_edge(imagery: Path, to: Path) -> None:
    """Our own picture ends 10 to 30 km outside the state in a hard step. From the state's outline (all) to its own end (nothing) it fades."""
    from pmtiles.reader import MmapSource, Reader
    from scipy.ndimage import distance_transform_edt, label
    r = Reader(MmapSource(open(imagery, "rb")))
    z, k = 7, 128
    xs, ys = range(X0 // 2, (X1 + 1) // 2 + 1), range(Y0 // 2, (Y1 + 1) // 2 + 1)
    n = max(len(xs), len(ys)); seen = np.zeros((n * k, n * k), bool)
    for x in xs:
        for y in ys:
            b = r.get(z, x, y)
            if b: seen[(y - ys[0]) * k:(y - ys[0] + 1) * k, (x - xs[0]) * k:(x - xs[0] + 1) * k] = np.asarray(Image.open(io.BytesIO(b)).convert("RGBA").resize((k, k), Image.BOX))[..., 3] > 250
    parts, _ = label(seen); seen = parts == np.bincount(parts.ravel())[1:].argmax() + 1
    box = (xs[0] / 128, (xs[0] + n) / 128, ys[0] / 128, (ys[0] + n) / 128)
    state = state_mask(n * k, box)
    out_in = distance_transform_edt(seen); to_state = distance_transform_edt(~state)
    fade = np.where(seen, step(np.maximum(0, out_in - 1) / np.maximum(1e-3, out_in - 1 + to_state), 0, 0.9), 0)
    print("pixels of the state without our picture:", (state & ~seen).sum(), "of", state.sum())
    a = np.rint(fade * 255).astype(np.uint8)
    Image.fromarray(np.dstack([a, a, a])).save(to / "own-edge.webp", quality=85, method=6)
    return dict(x=xs[0], y=ys[0], z=z, tiles=n)


def around(to: Path) -> list:
    """The land around the state is a little darker, on purpose. Not from the outline on like a cut-out, but softly over some 50 km."""
    from scipy.ndimage import distance_transform_edt
    x0, y0 = merc(62.0, 32.0); x1 = merc(100.0, 0)[0]; y1 = y0 + x1 - x0
    n = 768; state = state_mask(n, (x0, x1, y0, y1))
    km = distance_transform_edt(~state) * 40075 * (x1 - x0) / n * 0.96
    i = (np.arange(n) + 0.5) / n; e = step(np.minimum(i, 1 - i), 0, 0.16)
    alpha = step(km, 0, 55) * np.minimum(e[None, :], e[:, None])
    rgb = np.broadcast_to(np.array([10, 20, 32], np.uint8), (n, n, 3))
    Image.fromarray(np.dstack([rgb, np.rint(alpha * 255).astype(np.uint8)])).save(to / "around.webp", quality=50, alpha_quality=90, method=6)
    return corners(x0, x1, y0, y1)


def build(src: Path, imagery: Path) -> None:
    to = OUT / "season"; to.mkdir(exist_ok=True)
    tints(src, to)
    index = {"years": [YEARS[0], YEARS[-1]], "source": "src:gibs-viirs-ndvi", "reference_months": [1, 2, 3],
             "corners": corners(X0 / 2 ** Z, X1 / 2 ** Z, Y0 / 2 ** Z, Y1 / 2 ** Z), "around": around(to), "own_edge": own_edge(imagery, to)}
    (to / "index.json").write_text(json.dumps(index, separators=(",", ":")))
    for p in sorted(to.iterdir()): print(p.name, p.stat().st_size)


if __name__ == "__main__":
    {"fetch": lambda: fetch(Path(sys.argv[2])), "others": lambda: others(Path(sys.argv[2])), "build": lambda: build(Path(sys.argv[2]), Path(sys.argv[3]))}[sys.argv[1]]()
