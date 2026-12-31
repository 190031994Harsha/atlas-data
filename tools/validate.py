"""Check everything in out/ against the schemas, the source list and the no-label rules.

Usage: python tools/validate.py [--strict]     exit code 0 = fine, 1 = findings
Needs: jsonschema, pyyaml
"""
from __future__ import annotations
import csv, json, re, sys
from pathlib import Path
import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out"
MAX_BYTES = 2_000_000
RULES = [  # (glob, schema)
    ("stats/metrics.json", "metrics"), ("stats/matrix/*.json", "matrix"), ("stats/unit/*/*.json", "unit-stats"),
    ("stats/extra/*.json", "extra-stats"),
    ("projects/index.json", "project-index"), ("projects/india.json", "project-index"),
    ("projects/item/*.json", "project"), ("problems/index.json", "problem-index"), ("catalog.json", "catalog"),
    ("names/own.json", "own-names"),
    ("live/storms/index.json", "storm-index"), ("live/storms/[!i]*.json", "storm"),
]
PERSONAL = re.compile(r"(?<!\d)(?:\+91[- ]?)?[6-9]\d{9}(?!\d)")  # Indian mobile numbers

OSM_ID = re.compile(r'"(?:o:[nwr]\d+|ov:[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})(?=")')  # ids of places (contract, section 1) can hold ten digits in a row; nothing else is excused


def load_sources() -> dict[str, dict]:
    path = ROOT / "sources.csv"
    with path.open(encoding="utf-8", newline="") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def label_patterns() -> list[tuple[str, re.Pattern]]:
    rules = yaml.safe_load((ROOT / "rules/no_label.yaml").read_text(encoding="utf-8"))
    pats = []
    for g in rules["groups"]:
        if g["action"] == "strip":
            continue
        for w in g.get("name_words", []):
            pats.append((g["id"], re.compile(r"\b" + re.escape(w) + r"\b", re.I)))
        for w in g.get("name_regex", []):
            pats.append((g["id"], re.compile(w)))
    return pats


def names(node):
    """Every visible place or project name in a JSON tree."""
    if isinstance(node, dict):
        n = node.get("name")
        if isinstance(n, dict):
            yield from (v for v in n.values() if isinstance(v, str))
        elif isinstance(n, str):
            yield n
        for v in node.values():
            yield from names(v)
    elif isinstance(node, list):
        for v in node:
            yield from names(v)


def used_sources(node):
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "source" and isinstance(v, str):
                yield v
            elif k == "sources" and isinstance(v, list):
                yield from (s for s in v if isinstance(s, str))
            else:
                yield from used_sources(v)
    elif isinstance(node, list):
        for v in node:
            yield from used_sources(v)


def main() -> int:
    bad: list[str] = []
    sources = load_sources()
    pats = label_patterns()
    schemas = {p.name[:-12]: json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "schemas").glob("*.schema.json")}
    checked = 0
    for pattern, schema in RULES:
        v = Draft202012Validator(schemas[schema])
        for f in sorted(OUT.glob(pattern)):
            if schema == "extra-stats" and f.name == "index.json":
                continue
            data = json.loads(f.read_text(encoding="utf-8"))
            checked += 1
            for e in list(v.iter_errors(data))[:5]:
                bad.append(f"{f.relative_to(ROOT)}: {'/'.join(map(str, e.absolute_path))}: {e.message[:160]}")
    for f in sorted(OUT.rglob("*.json")) + sorted(OUT.rglob("*.geojson")):
        rel = f.relative_to(ROOT)
        if f.stat().st_size > MAX_BYTES:
            bad.append(f"{rel}: {f.stat().st_size} bytes, limit is {MAX_BYTES}")
        raw = f.read_text(encoding="utf-8")
        if PERSONAL.search(OSM_ID.sub('"', raw)):
            bad.append(f"{rel}: looks like a mobile number")
        data = json.loads(raw)
        for s in set(used_sources(data)):
            if s not in sources:
                bad.append(f"{rel}: source {s} is not in sources.csv")
            elif sources[s]["publish"] == "no":
                bad.append(f"{rel}: source {s} must not be published")
        for n in names(data):
            for group, p in pats:
                if p.search(n):
                    bad.append(f"{rel}: a name matches the no-label group '{group}'")  # never print the name
    for line in bad[:80]:
        print("BAD ", line)
    print(f"{checked} files checked against schemas, {len(bad)} findings")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
