"""Joins a stopped merge of `d/telugu` with the work of others: sources text by text, everything in out/ from the other side with the Telugu put in again.

    git merge origin/d/telugu            (stops with conflicts)
    python -m pipelines.telugu.merge     (if it is not there yet: git checkout origin/d/telugu -- pipelines/telugu pipelines/names pipelines/projects/lines.py)

Sources: the corrections of fixes.json are put into the common ancestor and into the other side, then the three-way merge runs again; only real conflicts of
code stay and are named. out/: the other side stays (it was built with newer data); then the corrections, the lines of the project cards and the names are
applied. `out/` of a pipeline whose sources both sides changed is complete only after that pipeline has run again.
"""
import json, re, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
git = lambda *a, check=True: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, check=check).stdout
FIXES = json.loads((ROOT / "pipelines/telugu/fixes.json").read_text(encoding="utf-8"))
EDGE = r"""(?<=["'|\t\n])""", r"""(?=["'|\t\r\n\\]|$)"""       # only a whole text, never a part of a longer one


def better(path: str, s: str) -> str:
    """The text of a source with the corrections that belong to it; `{0}` stands for any `{...}` there."""
    for f in FIXES:
        if path not in ("pipelines/" + f["id"][5:].split("#")[0], f["id"][5:].split("#")[0]): continue
        if "{0}" not in f["was"]:
            s = re.sub(EDGE[0] + re.escape(f["was"]) + EDGE[1], lambda m: f["te"], s); continue
        parts, seen = re.split(r"\{(\d+)\}", f["was"]), []
        rx = "".join(re.escape(p) if n % 2 == 0 else (seen.append(p) or r"(\{[^{}]*\})") for n, p in enumerate(parts))
        s = re.sub(EDGE[0] + rx + EDGE[1], lambda m: re.sub(r"\{(\d+)\}", lambda h: m[seen.index(h[1]) + 1] if h[1] in seen else h[0], f["te"]), s)
    return s


def main() -> None:
    files = git("diff", "--name-only", "--diff-filter=U", "-z").decode().split("\0")[:-1]
    left, joined, others = [], 0, 0
    for path in files:
        if path.startswith("out/"):
            if subprocess.run(["git", "-C", str(ROOT), "checkout", "--ours", "--", path], capture_output=True).returncode == 0: git("add", "--", path); others += 1
            else: left.append(path)
            continue
        try: base, ours, theirs = (git("show", f":{n}:{path}").decode("utf-8") for n in (1, 2, 3))
        except (subprocess.CalledProcessError, UnicodeDecodeError): left.append(path); continue
        with tempfile.TemporaryDirectory() as tmp:
            names = []
            for n, t in (("ours", better(path, ours)), ("base", better(path, base)), ("theirs", theirs)):
                names.append(Path(tmp) / n); names[-1].write_text(t, encoding="utf-8", newline="")
            r = subprocess.run(["git", "merge-file", "-p", "-L", "others", "-L", "base", "-L", "telugu", *map(str, names)], capture_output=True)
        (ROOT / path).write_bytes(r.stdout)
        if r.returncode: left.append(f"{path} ({r.returncode} places)")
        else: git("add", "--", path); joined += 1
    print(f"sources joined: {joined}; out/ taken from the other side: {others}; still to do by hand: {len(left)}", *left, sep="\n  ")
    if [x for x in left if not x.startswith("CONTRACT")] and "force" not in sys.argv: print("Do these by hand, then: sh pipelines/telugu/again.sh")
    else: print("Now: sh pipelines/telugu/again.sh")


if __name__ == "__main__": main()
