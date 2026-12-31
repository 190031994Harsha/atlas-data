"""Looks for personal data, keys and private paths in repositories (all branches, all history, all messages) and in the built site.

    python tools/check_privacy.py [--repo FOLDER ...] [--site FOLDER ...] [--tree] [--out REPORT_FOLDER]

Without --repo: this repository and, if it is there, `../atlas`. --tree looks only at the files of the present check-out (fast).
The words to look for are never written down: the account name comes from the address of the repository at run time; more words
(name, e-mail address) can be given in the environment variable ATLAS_PRIVATE_WORDS, separated by commas. Do not put them into any file.
The report holds only file, kind and count.
"""
from __future__ import annotations
import argparse, io, json, os, re, subprocess, sys, zipfile
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_common as cc

BUILDER = ("Bharat Atlas", "builder@bharatatlas.invalid")
ROBOT = re.compile(r"^(?:GitHub|github-actions(?:\[bot\])?|Claude)$")
SKIP = re.compile(r"(?:^|/)(?:package-lock\.json|node_modules/.*)$")
VENDOR = re.compile(r"(?:^|/)assets/[^/]+\.(?:js|css|mjs)$|\.(?:geojson|pbf|pmtiles)$")   # bundled libraries, plain coordinates
IMAGE = re.compile(r"\.(?:jpe?g|png|webp|heic|tiff?)$", re.I)
MAX = 30_000_000


def git(repo: Path, *a: str, data: bytes | None = None) -> bytes:
    return subprocess.run(["git", "-C", str(repo), *a], input=data, check=True, capture_output=True, timeout=900).stdout


def owner_words(repos: list[Path]) -> re.Pattern | None:
    w = {x.strip() for x in os.environ.get("ATLAS_PRIVATE_WORDS", "").split(",") if len(x.strip()) >= 4}
    if o := os.environ.get("GITHUB_REPOSITORY_OWNER"):
        w.add(o)
    for r in repos:
        try:
            m = re.search(r"[/:]([\w-]+)/[\w.-]+?(?:\.git)?/?$", git(r, "remote", "get-url", "origin").decode().strip())
            if m: w.add(m.group(1))
        except subprocess.CalledProcessError:
            pass
    # A long number inside the account name identifies the person as well.
    w |= {d for x in list(w) for d in re.findall(r"\d{7,}", x)}
    return re.compile("|".join(sorted(map(re.escape, w), key=len, reverse=True)), re.I) if w else None


# Public complaint lines of offices. They are let through only in these files, only as the value of a way of an office, and only if the same
# record names an official page of that office. The same number anywhere else, or a second time, is still found.
DESK_FILES = re.compile(r"^(?:out|data)/report/index\.json$|^pipelines/report/data/channels_\d{4}-\d\d-\d\d\.json$")
DESK_HOSTS = re.compile(r"(?:^|\.)(?:gov\.in|nic\.in|apspdcl\.in|apcpdcl\.in|apeasternpower\.com)$")
# No official page opened, but a newspaper names it as the public line of the power company; it is kept there marked as not to be shown.
DESK_PRESS = {("pipelines/report/data/channels_2026-12-23.json", "power-east", "whatsapp")}
# The app repeats lines of that list, and a test names one that must not be shown. Only numbers that passed above.
DESK_COPIES = {"app/src/modules/report/offices.ts", "app/tests/report.test.ts"}
TEST_FILE = re.compile(r"(?:^|/)test_\w+\.py$|_test\.py$|\.test\.ts$")
COUNTED = re.compile(r"(?<!\d)91234 ?56789(?!\d)")      # counted up on the keyboard: an invented number, but only inside a test


def desk_values(blob: str, name: str) -> list[str]:
    """Numbers and addresses of offices in a list of complaint lines, one entry for each time they may stand there."""
    if not DESK_FILES.search(name):
        return []
    try:
        data = json.loads(blob)
        rows = data.get("offices") or data.get("channels") or []
        out = []
        for o in rows:
            hosts = [h for p in o.get("pages", []) if p.get("kind") == "official" and (h := urlsplit(p.get("url", "")).hostname) and DESK_HOSTS.search(h)]
            for w in o.get("ways", []):
                v = str(w.get("value", ""))
                if w.get("way") in {"call", "whatsapp"} and (hosts or (name, o.get("id"), w["way"]) in DESK_PRESS):
                    out.append(v)
                elif w.get("way") == "mail" and any(h == (d := v.rpartition("@")[2]) or h.endswith("." + d) for h in hosts) and not re.match(r"[A-Za-z]+\.[A-Za-z]+@", v):      # first.last@ is a person
                    out.append(v)
        return out
    except (ValueError, AttributeError, TypeError, KeyError):
        return []


def allowed(t: str, name: str) -> str:
    """The text without the few things that may stand in this very file."""
    for v in desk_values(t, name):
        t = t.replace(f'"{v}"', '""', 1)
    if name in DESK_COPIES:
        for p in sorted((cc.ROOT / "pipelines/report/data").glob("channels_*.json")):
            for v in desk_values(p.read_text("utf-8"), str(p.relative_to(cc.ROOT))):
                t = t.replace(f"'{v}'", "''")
    return COUNTED.sub(" ", t) if TEST_FILE.search(name) else t


def text(blob: bytes, name: str) -> str:
    if name.endswith((".zip", ".docx", ".xlsx")):
        try:
            z = zipfile.ZipFile(io.BytesIO(blob))
            return "\n".join(z.read(i).decode("utf-8", "ignore") for i in z.infolist() if i.file_size < 5_000_000)
        except (zipfile.BadZipFile, RuntimeError):
            return ""
    return blob.decode("utf-8", "ignore")


def look(blob: bytes, name: str, words: re.Pattern | None) -> dict[str, int]:
    if SKIP.search(name) or len(blob) > MAX:
        return {}
    if IMAGE.search(name):
        out = {}
        if b"Exif\0\0" in blob[:200_000] or b"eXIf" in blob[:200_000] or b"EXIF" in blob[:200_000] or b"<x:xmpmeta" in blob[:400_000]:
            from PIL import Image
            try:
                exif = Image.open(io.BytesIO(blob)).getexif()
                if exif.get_ifd(0x8825): out["photo with its place in the camera data"] = 1
                elif len(exif): out["picture with camera data"] = 1
            except Exception:  # noqa: BLE001
                out["picture with camera data"] = 1
        return out
    if b"\0" in blob[:8000] and not name.endswith((".zip", ".docx", ".xlsx")):
        return {}
    c = cc.personal(allowed(text(blob, name), name), words)
    if VENDOR.search(name):
        c.pop("mobile number", None)      # long numbers in program code and coordinates
    if name.endswith("tools/check_selftest.py"):
        return {}                         # invented examples of the checker
    return dict(c)


LEVEL = {"e-mail address": "stop", "mobile number": "stop", "private path": "soon", "session link": "soon", "picture with camera data": "small", "address of an authority": "small",
         "name or account of the owner": "stop", "photo with its place in the camera data": "stop"}


def level(kind: str, private: bool, name: str) -> str | None:
    if private and kind == "name or account of the owner":
        return None if name.startswith("docs/") else "soon"      # the one exception of CLAUDE.md: addresses of the repositories in docs/
    if private and kind in {"session link", "private path"}:
        return "small"
    return LEVEL.get(kind, "stop")


def repo_history(repo: Path, r: cc.Report, words, private: bool) -> None:
    """Every version of every file in every branch, each content once."""
    label = repo.name
    refs = [x for x in git(repo, "for-each-ref", "--format=%(refname)", "refs/remotes", "refs/heads", "refs/tags").decode().split() if not x.endswith("/HEAD")]
    r.note(f"{label}: branches and tags", len(refs))
    now = defaultdict(set)
    for ref in refs:
        for line in git(repo, "ls-tree", "-r", "-z", ref).decode("utf-8", "replace").split("\0"):
            if line and " blob " in line:
                now[line.split("\t")[0].split()[2]].add(ref.split("/", 2)[-1].removeprefix("origin/"))
    names = {}
    for line in git(repo, "rev-list", "--objects", *refs).decode("utf-8", "replace").splitlines():
        sha, _, name = line.partition(" ")
        if name: names[sha] = name
    p = subprocess.Popen(["git", "-C", str(repo), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    n = 0
    for sha, name in names.items():
        p.stdin.write(sha.encode() + b"\n"); p.stdin.flush()
        _, kind, size = p.stdout.readline().split()
        blob = p.stdout.read(int(size)); p.stdout.read(1)
        if kind != b"blob":
            continue
        n += 1
        for k, c in look(blob, name, words).items():
            if lv := level(k, private, name):
                where = f"{label}:{"main" if "main" in now[sha] else sorted(now[sha])[0]}" if now[sha] else f"{label}: only in old versions"
                r.add(lv, f"{where}:{name}", k, c)
        if words and words.search(name) and (lv := level("name or account of the owner", private, "")):
            r.add(lv, f"{label}: a file name", "name or account of the owner")
    p.stdin.close(); p.wait()
    r.note(f"{label}: file versions read", n)
    log = git(repo, "log", *refs, "--format=%an%x1f%ae%x1f%cn%x1f%ce%x1f%B%x1e").decode("utf-8", "replace").split("\x1e")
    r.note(f"{label}: commits read", len(log) - 1)
    for c in log[:-1]:
        an, ae, cn, ce, body = c.strip("\n").split("\x1f")
        if ((an, ae) != BUILDER and not ROBOT.match(an)) or ((cn, ce) != BUILDER and not ROBOT.match(cn)):
            r.add("soon" if private else "stop", f"{label}: commits", "author or committer is not the builder identity")
        for k, x in cc.personal(body, words).items():
            if lv := level(k, private, ""):
                r.add(lv, f"{label}: commit messages", k, x)
    if not private:
        rx = cc.Labels()
        if n := sum(bool(rx.hit(re.sub(r"(?i)no[- ]label|military|nuclear|radar", " ", c.split("\x1f")[-1]))) for c in log[:-1]):
            r.add("small", f"{label}: commit messages", "word from the no-label list: read by hand whether a place is hinted at", n)


def tree(folder: Path, r: cc.Report, words, private: bool, label: str) -> None:
    files = [folder / x for x in git(folder, "ls-files", "-z").decode().split("\0") if x] if (folder / ".git").exists() else [p for p in folder.rglob("*") if p.is_file()]
    n = 0
    for p in files:
        if not p.is_file() or p.stat().st_size > MAX:
            continue
        rel = str(p.relative_to(folder)); n += 1
        for k, c in look(p.read_bytes(), rel, words).items():
            if lv := level(k, private, rel):
                r.add(lv, f"{label}:{rel}", k, c)
    r.note(f"{label}: files read", n)


def run(repos: list[Path], sites: list[Path], r: cc.Report, only_tree: bool = False) -> None:
    words = owner_words(repos)
    r.note("words of the owner known", "yes" if words else "no")
    for repo in repos:
        private = repo.name == "atlas"
        if only_tree or not (repo / ".git").exists():
            tree(repo, r, words, private, repo.name)
        else:
            if (git(repo, "rev-parse", "--is-shallow-repository").strip() == b"true"):
                r.add("small", repo.name, "shallow copy: old versions were not read")
            repo_history(repo, r, words, private)
    for s in sites:
        tree(s, r, words, False, "site")


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--repo", type=Path, action="append"); a.add_argument("--site", type=Path, action="append", default=[]); a.add_argument("--tree", action="store_true")
    a.add_argument("--out"); a.add_argument("--fail-on", default="stop"); o = a.parse_args()
    repos = [x.resolve() for x in o.repo] if o.repo else [x for x in (cc.ROOT, cc.ROOT.parent / "atlas") if x.is_dir()]
    rep = cc.Report("privacy"); run(repos, [s.resolve() for s in o.site], rep, o.tree); sys.exit(rep.finish(o.out, o.fail_on))
