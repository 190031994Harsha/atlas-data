"""Changes the Protomaps profile so that zoom 14 holds everything that used to come at zoom 15: python pipelines/base/profile.py FOLDER_LAYERS

Without this, features with a first zoom of 15 (private roads, basins, names of small waters) would be missing and small fields would be dropped.
Stops if a line of the profile has changed: then look at the new profile before you go on.
"""
import re, sys
from pathlib import Path
LAST = 14
d = Path(sys.argv[1])


def change(name: str, pattern: str, new: str, times: int) -> None:
    p = d / f"{name}.java"; s, n = re.subn(pattern, new, p.read_text("utf-8"))
    if n != times: raise SystemExit(f"{name}: {n} places instead of {times} for {pattern}")
    p.write_text(s, "utf-8")


change("Roads", r"\.setMinZoom\(minZoom\)", f".setMinZoom(Math.min(minZoom, {LAST}))", 1)
change("Roads", r"setZoomRange\(minZoom, 15\)", f"setZoomRange(Math.min(minZoom, {LAST}), 15)", 1)
change("Water", r"\.setMinZoom\((minZoom|nameMinZoom)\)", rf".setMinZoom(Math.min(\1, {LAST}))", 3)
change("Landuse", r"if \(zoom == 15\)", f"if (zoom >= {LAST})", 1)
# joined lines are kept as fine on the ground as they were one zoom deeper
change("Roads", r"0\.5, // after merging", f"zoom >= {LAST} ? 0.25 : 0.5, // after merging", 1)
change("Roads", r"0\.1, // simplify", f"zoom >= {LAST} ? 0.05 : 0.1, // simplify", 1)
