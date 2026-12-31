"""Colours of the season: the usual greenness (NDVI) of the land in each of the twelve months, for south-east India.

fetch DIR   pictures of the 16-day vegetation index of VIIRS on NOAA-20 (NASA GIBS, about 600 m a pixel here) for five years;
            the colour table is turned back into numbers; middle value (median) of the years, then the mean of each month: DIR/01.png ... 12.png
            (grey = NDVI * 200, 255 = no value)
"""
import io, re, sys, time, urllib.parse, urllib.request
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


def get(url: str) -> bytes:
    for wait in (5, 20, 60, 0):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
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
    im = np.asarray(Image.open(io.BytesIO(get("https://gibs.earthdata.nasa.gov/wms/epsg3857/best/wms.cgi?" + urllib.parse.urlencode(q)))).convert("RGBA")).astype(np.uint32)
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
            years.append(picture(date(y, 1, 1) + timedelta(16 * k), back)); time.sleep(1)
        a = np.stack(years).astype(np.float32); a[a == 255] = np.nan
        with np.errstate(all="ignore"): mid = np.nanmedian(a, axis=0)
        if total is None: total, weight = np.zeros((12, *mid.shape), np.float32), np.zeros((12, *mid.shape), np.float32)
        ok = np.isfinite(mid)
        for d in range(16):  # each day of the sixteen counts for its month
            m = (date(2023, 1, 1) + timedelta(min(364, 16 * k + d))).month - 1
            total[m][ok] += mid[ok]; weight[m][ok] += 1
    for m in range(12):
        Image.fromarray(np.where(weight[m] > 0, np.rint(total[m] / np.maximum(1, weight[m])), 255).astype(np.uint8)).save(to / f"{m + 1:02}.png", optimize=True)


if __name__ == "__main__":
    {"fetch": lambda: fetch(Path(sys.argv[2]))}[sys.argv[1]]()
