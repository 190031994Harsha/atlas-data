"""Everyday and old names -> out/ask/alias.json. The list is aliases.psv; each row is checked here against the published data.

A name is left out if out/search/top.json, a sight or a project already has it (same sound key), if the no-label filter
refuses it, or if a village has the same name (unless marked with !). An unknown id, an id whose name is not the expected
one, or one name for two ids stops the build.
"""
from __future__ import annotations
import json
from collections import defaultdict
from pathlib import Path
from pipelines.base.fold import fold
from pipelines.common.no_label import NoLabel

ROOT = Path(__file__).resolve().parents[2]
read = lambda name: json.loads((ROOT / "out" / name).read_text(encoding="utf-8"))


def known() -> tuple[dict[str, set[str]], set[str], dict[str, set[str]]]:
    """All names per id, the sound keys that the app finds already, and the ids of the villages per sound key."""
    names, found, villages = defaultdict(set), set(), defaultdict(set)
    for r in read("search/top.json")["rows"]:
        mine = {x for x in [r[1], r[2] if len(r) > 2 else "", *(r[7].split("|") if len(r) > 7 and isinstance(r[7], str) else [])] if x}
        names[r[0]] |= mine; found |= {fold(x) for x in mine}
    for item in read("travel/sights.json")["items"] + read("projects/index.json"):
        mine = {x for x in item["name"].values() if x}
        names[item["id"]] |= mine; found |= {fold(x) for x in mine}
    for f in sorted((ROOT / "out/search/id").glob("*.json")):
        for r in json.loads(f.read_text(encoding="utf-8"))["rows"]:
            mine = {x for x in r[1:3] if x}; names[r[0]] |= mine
            if r[0].startswith("v:"):
                for x in mine: villages[fold(x)].add(r[0])
    return names, found, villages


def rows(text: str):
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("#"): continue
        oid, word, others = (x.strip() for x in line.split("|"))
        yield n, oid, word, [x.strip() for x in others.split(";") if x.strip()]


def select(text: str, names, found, villages, rules) -> tuple[list[list[str]], dict[str, int]]:
    out, seen, taken, left = [], set(), {}, defaultdict(int)
    for n, oid, word, others in rows(text):
        if oid not in names: raise SystemExit(f"aliases.psv line {n}: id {oid} is not in the data")
        if not any(word.lower() in x.lower() for x in names[oid]): raise SystemExit(f"aliases.psv line {n}: the name of {oid} does not contain the expected word")
        for a in others:
            sure, a = a.startswith("!"), a.lstrip("!")
            if fold(a) in found: left["already found"] += 1; continue
            if not sure and fold(a) in villages: left["is also a village"] += 1; continue
            if not rules.name_ok(a): left["refused by the no-label filter"] += 1; continue
            if a.casefold() in seen: raise SystemExit(f"aliases.psv line {n}: '{a}' stands there twice")
            if taken.get(fold(a), oid) != oid: raise SystemExit(f"aliases.psv line {n}: '{a}' sounds like a name of {taken[fold(a)]}")
            if fold(a) in taken and a.isascii(): left["same sound as another row"] += 1; continue
            seen.add(a.casefold()); taken[fold(a)] = oid
            out.append([a, oid])
    return out, dict(left)


def build(path: Path) -> None:
    names, found, villages = known()
    out, left = select((Path(__file__).parent / "aliases.psv").read_text(encoding="utf-8"), names, found, villages, NoLabel())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"rows": out}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("alias", len(out), "rows for", len({r[1] for r in out}), "ids; left out:", left)


if __name__ == "__main__":
    build(ROOT / "out/ask/alias.json")
