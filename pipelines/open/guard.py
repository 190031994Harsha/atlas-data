"""Last look at the files that are handed out: python pipelines/open/guard.py DIR       (DIR = folder with files/, downloads.json, trust.json)

Looks for names that no map may show, names that contradict the outline of India, telephone numbers, mail addresses, keys and the account name.
Prints only file, kind and count, never what was found. Exit 1 on a find.
"""
from __future__ import annotations
import csv, io, json, re, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import check_common as cc  # noqa: E402
from check_privacy import owner_words  # noqa: E402
from pipelines.common.no_label import BORDER, CONTACT, NoLabel  # noqa: E402
CONTEXT = {"fuel": {"amenity": "fuel"}, "station": {"railway": "station"}}
UNIT = re.compile(r"^[sdmtv]:[\w-]+$")
WEATHER = re.compile(r"(?i)\brain[- ]radar\b")       # the picture of the rain, not a building
DATE = re.compile(r"\b(?:19|20)\d\d-\d\d-\d\d(?:\.\d+)?\b")
NUMBERS = re.compile(r"^-?\d+(?:\.\d+)?$|^\d{4}(?:-\d\d(?:-\d\d)?)?(?:/\d{4}(?:-\d\d(?:-\d\d)?)?)?$")


class Guard:
    def __init__(self):
        self.rules, self.labels, self.words, self.found, self.known = NoLabel(), cc.Labels(), owner_words([ROOT]), Counter(), {}

    def text(self, x: str, context: tuple) -> tuple:
        """Kinds of finds in one text."""
        if (x, context) in self.known: return self.known[x, context]
        tags, out = dict(context), []
        kind = {"kind": next(iter(tags.values()), "")}
        plain = WEATHER.sub(" ", re.sub(r"https?://\S+", " ", x))
        g = self.labels.hit(plain)
        if (g and not cc.forgiven(g, "", kind | tags)) or not self.rules.name_ok(plain, **tags): out.append("name that may not be shown")
        if cc.BORDER_NAMES.search(plain) or BORDER.search(plain): out.append("name that contradicts the outline of India")
        out += cc.personal(x, self.words)
        if CONTACT.search(DATE.sub(" ", plain)) and not {"mobile number", "e-mail address", "address of an authority"} & set(out): out.append("telephone number")
        self.known[x, context] = tuple(out)
        return self.known[x, context]

    def look(self, file: str, x, context: dict | None = None) -> None:
        if isinstance(x, str) and x and not NUMBERS.match(x):
            for k in self.text(x, tuple(sorted((context or {}).items()))): self.found[file, k] += 1

    def tree(self, file: str, x) -> None:
        if isinstance(x, dict):
            for k, v in x.items():
                self.look(file, k)
                if k != "geometry": self.tree(file, v)
        elif isinstance(x, list):
            for v in x: self.tree(file, v)
        else: self.look(file, x)

    def file(self, p: Path, name: str) -> None:
        self.look(name, p.name); raw = p.read_bytes()
        if p.suffix == ".csv":
            if not raw.startswith(b"\xef\xbb\xbf"): self.found[name, "no byte order mark: Excel shows Telugu wrongly"] += 1
            for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")):
                context = {"place": "village"} if UNIT.match(r.get("id") or "") else CONTEXT.get(r.get("type"), {})
                for k, v in r.items():
                    if k is None or v is None: self.found[name, "row does not fit its columns"] += 1; continue
                    if k == "wikidata" and re.fullmatch(r"Q\d+", v): continue
                    self.look(name, v, context if k.startswith(("name_", "mandal_", "district_")) else None)
                    if v[:1] in ("=", "+", "@", "\t") or v[:1] == "-" and not NUMBERS.match(v): self.found[name, "cell that a spreadsheet would run"] += 1
                if not (r.get("source") and r.get("licence") and r.get("as_of") and r.get("kind")): self.found[name, "row without source, date, kind or licence"] += 1
        elif p.suffix == ".geojson":
            x = json.loads(raw)
            for k in ("source", "date", "licence", "credit"):
                if not x.get(k): self.found[name, f"no {k}"] += 1
            for f in x["features"]:
                for k, v in f["properties"].items(): self.look(name, v, {"place": "village"} if k.startswith("name_") else None)
            self.tree(name, {k: v for k, v in x.items() if k != "features"})
        elif p.suffix == ".json": self.tree(name, json.loads(raw))
        else: self.found[name, "kind of file that is not expected"] += 1


def run(folder: Path) -> int:
    g = Guard(); files = sorted(p for p in folder.rglob("*") if p.is_file())
    for p in files: g.file(p, p.relative_to(folder).as_posix())
    if not files: print("STOP  nothing to look at"); return 1
    listed = json.loads((folder / "downloads.json").read_text("utf-8"))["files"] if (folder / "downloads.json").exists() else []
    if {f["file"] for f in listed} != {p.name for p in files if p.parent.name == "files"}: g.found["downloads.json", "list and folder differ"] += 1
    for (f, k), n in sorted(g.found.items()): print(f"STOP  {f}: {k} ({n}x)")
    print(f"{len(files)} files looked at, {sum(g.found.values())} finds; words of the owner known: {'yes' if g.words else 'no'}")
    return 1 if g.found else 0


if __name__ == "__main__":
    sys.exit(run(Path(sys.argv[1])))
