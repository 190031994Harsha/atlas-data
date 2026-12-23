"""Colours of the yearly EOX pictures over the same land tiles of Andhra Pradesh (zoom 10): percentiles of red, green, blue for each year, as numbers only."""
import io, json, math, time, urllib.request
from pathlib import Path
import numpy as np
from PIL import Image

LAND = [(77.6, 14.2), (78.3, 15.6), (79.5, 13.6), (80.4, 16.4), (81.3, 16.9), (82.9, 18.1), (78.8, 14.5), (79.6, 15.5), (77.9, 14.9), (80.0, 14.4), (83.4, 18.4), (81.8, 17.4)]
Z = 10


def tile(lon, lat): return int((lon + 180) / 360 * 2 ** Z), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * 2 ** Z)


if __name__ == "__main__":
    out = {}
    for year in [2016, *range(2018, 2026)]:
        name = "s2cloudless" if year == 2016 else f"s2cloudless-{year}"; got = []
        for x, y in map(lambda p: tile(*p), LAND):
            u = f"https://tiles.maps.eox.at/wmts/1.0.0/{name}_3857/default/g/{Z}/{y}/{x}.jpg"
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "bharat-atlas-build/0.1"}), timeout=40) as r: got.append(np.asarray(Image.open(io.BytesIO(r.read())).convert("RGB")).reshape(-1, 3))
            time.sleep(0.15)
        out[year] = np.percentile(np.concatenate(got), [5, 25, 50, 75, 95], axis=0).round(1).T.tolist()
    Path("hand").mkdir(exist_ok=True); Path("hand/tones.json").write_text(json.dumps(out))
