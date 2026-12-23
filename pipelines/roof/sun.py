"""Yearly yield of a solar plant for each mandal, from the Global Solar Atlas (World Bank and Solargis, CC BY 4.0).

python pipelines/roof/sun.py HAND WORK     on a GitHub machine (the package has 890 MB); needs rasterio, numpy, shapely, poppler-utils
Done on 23 December 2026 by a one-job version of spare-2.yml on the throw-away branch try/home-roof: install, run this with
`hand work`, then `bash pipelines/common/handover.sh hand try/home-roof-out`. hand/pvout.json is kept as pipelines/roof/data/pvout.json.

Takes the GeoTIFF package of India, layer PVOUT, long-term yearly sum in kWh for each kWp of a free-standing system tilted
at the best angle. Value of a mandal = mean of the cells whose middle lies in its outline (without an outline: in its box).
"""
import json
import re
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

AGENT = "bharat-atlas-reader/0.1"
ROOT = Path(__file__).resolve().parents[2]
PACKAGES = [
    "https://api.globalsolaratlas.info/download/India/India_GISdata_LTAym_YearlyMonthlyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip",
    "https://api.globalsolaratlas.info/download/India/India_GISdata_LTAy_YearlyMonthlyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip",
    "https://api.globalsolaratlas.info/download/India/India_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip",
]


def get(url: str, to: Path) -> dict:
    row = {"url": url}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=120) as r, to.open("wb") as f:
            row |= {"status": r.status, "type": r.headers.get("Content-Type")}
            while chunk := r.read(1 << 20):
                f.write(chunk)
        row["bytes"] = to.stat().st_size
    except Exception as e:  # noqa: BLE001
        row["error"] = f"{type(e).__name__}: {str(e)[:160]}"
    print(row, flush=True)
    time.sleep(2)
    return row


def outlines() -> dict:
    """Mandal outlines, if a file of them lies in the repository."""
    from shapely.geometry import shape
    found = {}
    for path in sorted((ROOT / "out/units").glob("*mandal*.geojson")):
        for f in json.loads(path.read_text("utf-8"))["features"]:
            key = str(f["properties"].get("id") or f.get("id"))
            if key.startswith("m:"):
                found[key] = shape(f["geometry"])
    return found


def main() -> None:
    hand, work = Path(sys.argv[1]), Path(sys.argv[2])
    hand.mkdir(parents=True, exist_ok=True); work.mkdir(parents=True, exist_ok=True)
    report: dict = {"requests": []}
    try:
        package = None
        for url in PACKAGES:
            to = work / "package.zip"
            report["requests"].append(row := get(url, to))
            if "bytes" in row and zipfile.is_zipfile(to):
                package = to
                break
        if not package:
            return
        with zipfile.ZipFile(package) as z:
            report["files"] = [[i.filename, i.file_size] for i in z.infolist()]
            for name in z.namelist():
                if name.lower().endswith((".pdf", ".txt")) and "readme" in name.lower():
                    (hand / Path(name).name).write_bytes(z.read(name))
                if Path(name).name == "PVOUT.tif.xml":  # licence, date and meaning of the layer in their own words
                    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", z.read(name).decode("utf-8", "replace")))
                    (hand / "pvout_about.txt").write_text(text, "utf-8")
                if Path(name).name == "PVOUT.tif.pdf":
                    (work / "about.pdf").write_bytes(z.read(name))
                    subprocess.run(["pdftotext", "-layout", str(work / "about.pdf"), str(hand / "pvout_pdf.txt")], timeout=60, check=False)
            layer = [n for n in z.namelist() if Path(n).name.upper() == "PVOUT.TIF"]
            if not layer:
                return
            tif = work / "PVOUT.tif"
            tif.write_bytes(z.read(layer[0]))
        measure(tif, layer[0], report, hand)
    finally:
        (hand / "report.json").write_text(json.dumps(report, indent=1), "utf-8")


def measure(tif: Path, name: str, report: dict, hand: Path) -> None:
    import numpy as np
    import rasterio
    from rasterio.features import geometry_mask
    from rasterio.windows import from_bounds
    from shapely.geometry import box

    shapes, values = outlines(), {}
    with rasterio.open(tif) as src:
        report["raster"] = {"name": name, "crs": str(src.crs), "size": [src.width, src.height], "cell": src.res, "nodata": str(src.nodata), "tags": src.tags()}
        for unit in json.loads((ROOT / "out/units/mandals.json").read_text("utf-8"))["units"]:
            area = shapes.get(unit["id"]) or box(*unit["bbox"])
            w = from_bounds(*area.bounds, src.transform).round_offsets().round_lengths(op="ceil")
            grid = src.read(1, window=w, masked=True).astype("float64").filled(np.nan)
            if not grid.size:
                continue
            out = geometry_mask([area], grid.shape, src.window_transform(w), invert=False)
            cells = grid[~out & np.isfinite(grid)]
            if cells.size:
                values[unit["id"]] = [round(float(v), 2) for v in (cells.mean(), cells.min(), cells.max())] + [int(cells.size)]
    report["outlines"] = len(shapes)
    (hand / "pvout.json").write_text(json.dumps(values), "utf-8")


if __name__ == "__main__":
    main()
