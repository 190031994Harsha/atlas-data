"""Throw-away reader: links of the tariff page of a public electricity company and the domestic table of the order of 2026-27."""
import json, re, subprocess, sys, time, urllib.parse, urllib.request, urllib.robotparser
from pathlib import Path
AGENT = "bharat-atlas-reader/0.1"
hand = Path("hand"); hand.mkdir(exist_ok=True); log = []
def get(url, limit=90):
    row = {"url": url}; log.append(row)
    try:
        t = time.time(); body = b""
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=40) as r:
            while c := r.read(1 << 18):
                body += c
                if time.time() - t > limit: row["cut"] = True; break
        row |= {"bytes": len(body), "seconds": round(time.time() - t)}; time.sleep(2); return body
    except Exception as e:
        row["error"] = str(e)[:150]; return b""
robots = urllib.robotparser.RobotFileParser(); robots.parse(get("https://www.apspdcl.in/robots.txt", 15).decode("utf-8", "replace").splitlines() or ["User-agent: *", "Allow: /"])
log.append({"robots": robots.can_fetch(AGENT, "https://www.apspdcl.in/electricity-tariff.php")})

B = "https://www.apspdcl.in/files/regulatory/"
for n, url in enumerate([B + "Tariff%20schedule%20&%20Cross%20subsidy%20surcharge%20for%20FY%202026-27%20(Page%20171%20to%20240).pdf", B + "Tariff%20Order%20for%20the%20year%202026-27.pdf"]):
    body = get(url, 300)
    if body[:4] != b"%PDF": continue
    Path("t.pdf").write_bytes(body)
    pages = subprocess.run(["pdftotext", "-layout", "t.pdf", "-"], capture_output=True, timeout=400).stdout.decode("utf-8", "replace").split("\f")
    out = [f"# {url} | pages {len(pages)} | characters {sum(map(len, pages))}"]
    for i, p in enumerate(pages, 1):
        if n == 0 and i <= 4 or (re.search(r"domestic", p, re.I) and re.search(r"226|above 400|>\s*400|0\s*-\s*30\b", p, re.I)): out.append(f"## page {i}\n{p[:4000]}")
    (hand / f"tariff{n}.txt").write_text("\n".join(out[:14]))
    if n: (hand / "where.txt").write_text("\n".join(f"{i}: {' '.join(l.split())[:260]}" for i, p in enumerate(pages, 1) for l in p.split("\n") if re.search(r"Corporate Office|P&T Colony|Seethammadhara|jurisdiction|comes into force|shall be effective|with effect from 01", l, re.I))[:9000])
for name, url in [("south", "https://www.apspdcl.in/"), ("central", "https://www.apcpdcl.in/"), ("vizag", "https://visakhapatnam.ap.gov.in/apepdcl/"), ("srikakulam", "https://srikakulam.ap.gov.in/apepdcl/")]:
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", get(url).decode("utf-8", "replace")); t = [" ".join(l.split()) for l in re.sub("<[^>]+>", "\n", t).split("\n") if l.strip()]
    keep = set()
    for i, l in enumerate(t):
        if re.search(r"5\d\d ?-? ?\d{3}\b", l) and re.search(r"[A-Za-z]", l): keep |= set(range(i - 5, i + 3))
    lines = [t[i] for i in sorted(keep) if 0 <= i < len(t)]
    (hand / f"{name}.txt").write_text("\n".join(l[:160] for l in lines if not re.search(r"@|\d{10}|\b(sri|smt|shri)\b|IAS", l, re.I))[:3000])
(hand / "log.json").write_text(json.dumps(log, indent=0))
