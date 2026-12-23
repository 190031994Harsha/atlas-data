"""Unpacks zip files of the release `tiles` into the site: python pipelines/open/unpack.py DEST ZIP [ZIP ...]

A folder around everything (data/space/, space/ or the name of the zip) is taken off. A path that leaves DEST or a link stops the job.
"""
from __future__ import annotations
import shutil, stat, sys, zipfile
from pathlib import Path, PurePosixPath


def unpack(z: Path, dest: Path) -> int:
    dest = dest.resolve(); n = 0
    with zipfile.ZipFile(z) as f:
        items = [i for i in f.infolist() if not i.is_dir()]; paths = [PurePosixPath(i.filename.replace("\\", "/")) for i in items]
        for i, p in zip(items, paths):
            if p.is_absolute() or ".." in p.parts or ":" in p.parts[0] or stat.S_ISLNK(i.external_attr >> 16): raise SystemExit(f"{z.name}: a path leaves the folder, nothing unpacked")
        cut = next((len(w.parts) for w in (PurePosixPath("data") / dest.name, PurePosixPath(dest.name), PurePosixPath(z.stem)) if paths and all(p.parts[: len(w.parts)] == w.parts and len(p.parts) > len(w.parts) for p in paths)), 0)
        for i, p in zip(items, paths):
            to = dest.joinpath(*p.parts[cut:]); to.parent.mkdir(parents=True, exist_ok=True)
            with f.open(i) as a, to.open("wb") as b: shutil.copyfileobj(a, b)
            n += 1
    return n


if __name__ == "__main__":
    for z in sys.argv[2:]: print(Path(z).name, unpack(Path(z), Path(sys.argv[1])), "files")
