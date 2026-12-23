"""Second reading of random entries with another PDF tool.   python sample_check.py STATE_REPORT.pdf MOSPI_2026-10.pdf [seed]"""
import json, random, re, subprocess, sys
from pathlib import Path
D = Path(__file__).parent / "data"
squash = lambda s: re.sub(r"[^a-z0-9.]", "", s.lower())  # noqa: E731
random.seed(int(sys.argv[3]) if len(sys.argv) > 3 else 7)


def lines(pdf, page, before, after):
    return subprocess.run(["pdftotext", "-layout", "-f", str(page), "-l", str(page), pdf, "-"], capture_output=True, text=True, timeout=60).stdout.splitlines()


def ind(v):
    n = f"{v:.2f}".rstrip("0").rstrip("."); whole, _, frac = n.partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        whole = re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", head) + "," + tail
    return whole + ("." + frac if frac else "")


good = 0
for r in random.sample(json.loads((D / "state.json").read_text("utf-8")), 20):
    t = lines(sys.argv[1], r["page"][0], 0, 0)
    word = squash(r["name"].split()[0])
    hits = [i for i, x in enumerate(t) if word in squash(x)]
    ok = any(ind(r["crore"] or 0) in " ".join(t[max(0, i - 3):i + 4]) and r["district"].split()[0] in " ".join(t[max(0, i - 3):i + 4]) and (not r["jobs"] or ind(r["jobs"]) in " ".join(t[max(0, i - 3):i + 4])) for i in hits)
    good += ok; print("ok " if ok else "LOOK", r["page"][0], r["name"][:50], r["district"], r["crore"], r["jobs"])
print(good, "of 20 rows of the state's list agree")
good = 0
for r in random.sample(json.loads((D / "mospi_ap.json").read_text("utf-8")), 12) + random.sample(json.loads((D / "mospi_india.json").read_text("utf-8")), 8):
    t = " ".join(lines(sys.argv[2], r["page"], 0, 0)); i = t.find(f"({r['code']})"); w = t[max(0, i - 900):i + 900]
    ok = f"{r['percent']:.2f}" in w and f"{r['cost']:,.2f}" in w and (not r["doc"] or f"{r['doc'][5:]}/{r['doc'][:4]}" in w)
    good += ok; print("ok " if ok else "LOOK", r["page"], r["code"], r["percent"], r["cost"], r["doc"])
print(good, "of 20 rows of the central report agree")
