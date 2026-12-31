"""Compares every import of the repository with the two lists of packages.

    python tools/check_imports.py

tools/ and all tests must get along with requirements.txt alone, every other import may also stand in requirements-build.txt.
A listed package that nobody imports is reported too. Exit 1 on a difference.
"""
import ast, re, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CALLED = {"pillow": "PIL", "pyyaml": "yaml", "pyshp": "shapefile", "opencv-python-headless": "cv2"}       # the package has another name than the module
TEST = re.compile(r"^test_.*\.py$|_test\.py$")


def listed(name: str) -> set[str]:
    lines = (x.split("#")[0].strip() for x in (ROOT / name).read_text("utf-8").splitlines())
    return {CALLED.get(p, p.replace("-", "_")) for x in lines if x and (p := re.split(r"[=<>~!\[; ]", x)[0].lower())}


def imports(p: Path) -> set[str]:
    out = set()
    for n in ast.walk(ast.parse(p.read_text("utf-8"))):
        if isinstance(n, ast.Import): out |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level: out.add(n.module.split(".")[0])
    return out - set(sys.stdlib_module_names)


def main() -> int:
    files = [p for d in ("tools", "pipelines") for p in sorted((ROOT / d).rglob("*.py"))]
    ours = {p.stem for p in files} | {"tools", "pipelines"}
    base, build, used, bad = listed("requirements.txt"), listed("requirements-build.txt"), defaultdict(set), []
    for p in files:
        rel = p.relative_to(ROOT); need = base if rel.parts[0] == "tools" or TEST.search(p.name) else base | build
        for m in imports(p) - ours:
            used[m].add(rel)
            if m not in need: bad.append(f"{rel}: {m} is in no list" if m not in build else f"{rel}: {m} stands only in requirements-build.txt")
    bad += [f"{m}: listed, but nobody imports it" for m in sorted((base | build) - set(used))] + [f"{m}: in both lists" for m in sorted(base & build)]
    print(*bad, sep="\n", end="\n" if bad else "")
    print(f"{len(files)} files, {len(used)} packages, {len(bad)} differences")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
