"""Last step before the site is published: python pipelines/open/finish.py SITE --public no|yes

Not public (everything but exactly "yes"): each HTML page asks search engines to stay away, robots.txt too. Then the size: from 980 MB on it stops.
"""
from __future__ import annotations
import argparse, os, re, sys
from collections import Counter
from pathlib import Path
LIMIT = 980
ROBOTS = re.compile(r"""[ \t]*<meta\b(?=[^>]*\bname\s*=\s*["']?robots\b)[^>]*>[ \t]*\n?""", re.I)
HEAD = re.compile(r"<head\b[^>]*>", re.I)
CHARSET = re.compile(r"<meta\b[^>]*\bcharset\b[^>]*>", re.I)
TAG = '<meta name="robots" content="noindex">'


def page(text: str, public: bool) -> str | None:
    """The page with the right mark, None if there is no place for it."""
    found = ROBOTS.findall(text)
    if public: return ROBOTS.sub("", text) if any("noindex" in f.lower() for f in found) else text
    if len(found) == 1 and re.search(r"""content\s*=\s*["']?noindex\b""", found[0], re.I): return text
    text = ROBOTS.sub("", text); h = HEAD.search(text)
    if not h: return None
    c = CHARSET.search(text, h.end(), h.end() + 1000); at = c.end() if c else h.end()
    return f"{text[:at]}\n{TAG}{text[at:]}"


def pages(site: Path, public: bool) -> tuple[int, list[str]]:
    n, bad = 0, []
    for p in sorted(q for q in site.rglob("*") if q.suffix.lower() in (".html", ".htm") and q.is_file()):
        n += 1; old = p.read_bytes().decode("utf-8"); new = page(old, public)
        if new is None: bad.append(p.relative_to(site).as_posix()); continue
        if new != old: p.write_bytes(new.encode("utf-8"))
    return n, bad


def sizes(site: Path) -> Counter:
    c = Counter()
    for folder, _, files in os.walk(site, followlinks=True):
        top = Path(folder).relative_to(site).parts
        for f in files: c[top[0] + "/" if top else "(pages at the top)"] += os.path.getsize(os.path.join(folder, f))
    return c


def too_big(total: int) -> bool:
    return max(total / 1e6, total / 2**20) >= LIMIT


def finish(site: Path, public: bool) -> int:
    n, bad = pages(site, public)
    places = site / "robots-places.txt"          # written by pipelines/pages with the address of its sitemap
    allow = places.read_text("utf-8") if places.is_file() else "User-agent: *\nAllow: /\n"
    (site / "robots.txt").write_text(allow if public else "User-agent: *\nDisallow: /\n", "utf-8")
    c = sizes(site); total = sum(c.values())
    lines = ["### The site", "", f"Search engines: **{'allowed' if public else 'kept away'}**, {n} HTML pages.", "", "| Folder | MB |", "|---|---:|", *(f"| {k} | {v / 1e6:.1f} |" for k, v in c.most_common()), f"| **all, limit {LIMIT}** | **{total / 1e6:.1f}** |", ""]
    stop = []
    if bad: stop.append(f"{len(bad)} HTML pages have no head, so search engines cannot be kept away. First: {bad[0]}")
    if too_big(total): stop.append(f"The site has {total / 1e6:.0f} MB ({total / 2**20:.0f} MiB). GitHub Pages takes 1 GB, our limit is {LIMIT} MB. Nothing is published. Make the largest folder smaller: {c.most_common(1)[0][0]}")
    lines += [f"**STOP: {s}**" for s in stop]
    print("\n".join(lines)); [print(f"::error::{s}") for s in stop]
    if s := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(s, "a", encoding="utf-8") as f: f.write("\n".join(lines) + "\n")
    return 1 if stop else 0


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("site", type=Path); a.add_argument("--public", default="no"); o = a.parse_args()
    sys.exit(finish(o.site, o.public == "yes"))
