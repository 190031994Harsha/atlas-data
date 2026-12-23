"""Reads the pictures of tools/shots.mjs: missing, empty, twice the same, errors, load; and lays them out on sheets for the eye.

    python tools/check_pictures.py SHOTS_FOLDER [VIEWS.json] [--out REPORT_FOLDER]         needs: pillow

A program can only find empty and broken pictures. Whether names, places and heights are right needs somebody who looks at the sheets.
"""
from __future__ import annotations
import argparse, json, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_common as cc


def run(folder: Path, views: Path | None, r: cc.Report, sheets: bool = True) -> None:
    from PIL import Image, ImageDraw, ImageFilter, ImageStat
    report = [x for p in sorted(folder.rglob("report*.json")) for x in json.loads(p.read_text("utf-8"))]
    pics = {p.stem: p for p in sorted(folder.rglob("*.jpg")) if not p.stem.startswith("sheet-")}
    want = [v["name"] for v in json.loads(views.read_text("utf-8"))] if views else sorted(pics)
    r.note("views wanted / pictures there", f"{len(want)} / {len(pics)}")
    for n in want:
        if n not in pics: r.add("soon", n, "no picture")
    same = defaultdict(list)
    for n, p in pics.items():
        im = Image.open(p).convert("RGB"); w, h = im.size
        mid = im.crop((int(w * .05), int(h * .15), int(w * .95), int(h * .85)))      # without the bars of the page
        small = mid.resize((160, 100))
        spread = max(ImageStat.Stat(small).stddev); edges = ImageStat.Stat(small.convert("L").filter(ImageFilter.FIND_EDGES).crop((2, 2, 158, 98))).mean[0]
        if spread < 4: r.add("soon", n, "picture is empty (one colour)")
        elif edges < 1.5: r.add("small", n, "picture shows almost nothing")
        same[small.resize((24, 15)).tobytes()].append(n)
    for g in same.values():
        if len(g) > 1: r.add("soon", ", ".join(g), "these views give the same picture")
    errors = defaultdict(list)
    for x in report:
        if not x["ready"]: r.add("soon", x["name"], "page did not get ready")
        for e in x["errors"]:
            errors[(" ".join(e.split())[:110])].append(x["name"])
    for e, names in errors.items():      # one line for each kind of error
        r.add("small" if "Failed to load resource" in e else "soon", f"{len(names)} views, first {names[0]}", f"error: {e}")
    if report:
        r.note("ready, slowest", "%s, %.1f s" % max(((x["name"], x["readyMs"] / 1000) for x in report), key=lambda t: t[1]))
        r.note("loaded, largest", "%s, %.1f MB" % max(((x["name"], x["megabytes"]) for x in report), key=lambda t: t[1]))
    if sheets:
        names = [n for n in want if n in pics]
        for k in range(0, len(names), 9):
            sheet = Image.new("RGB", (3 * 640, 3 * 424), "white"); d = ImageDraw.Draw(sheet)
            for i, n in enumerate(names[k:k + 9]):
                im = Image.open(pics[n]).convert("RGB"); im.thumbnail((632, 396)); x, y = i % 3 * 640 + 4, i // 3 * 424
                sheet.paste(im, (x, y + 24)); d.text((x + 4, y + 5), n, fill="black", font_size=15)
            sheet.save(folder / f"sheet-{k // 9 + 1}.jpg", quality=85)


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("folder", type=Path); a.add_argument("views", type=Path, nargs="?"); a.add_argument("--out"); o = a.parse_args()
    rep = cc.Report("pictures"); run(o.folder, o.views, rep); sys.exit(rep.finish(o.out))
