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


import shutil
shutil.rmtree(hand); hand.mkdir()
B = "https://www.apspdcl.in/files/regulatory/"
body = get(B + "Tariff%20Order%20for%20the%20year%202026-27.pdf", 300)
if body[:4] == b"%PDF":
    Path("t.pdf").write_bytes(body)
    pages = subprocess.run(["pdftotext", "-layout", "t.pdf", "-"], capture_output=True, timeout=400).stdout.decode("utf-8", "replace").split("\f")
    out = []
    for i in range(195, 212):
        p = pages[i - 1]
        if i in (195, 196) or re.search(r"domestic|solar|roof", p, re.I): out.append(f"## page {i}\n" + "\n".join(l for l in p.split("\n") if l.strip())[:3300])
    (hand / "schedule.txt").write_text("\n".join(out))
    (hand / "first.txt").write_text("\n".join(f"{i}: {' '.join(l.split())[:200]}" for i, p in enumerate(pages[:60], 1) for l in p.split("\n") if re.search(r"P ?& ?T|Seetham|Visakhapatnam.{0,4}53|Eastern Power Distribution|53\d ?\d{3}", l)))
    subprocess.run(["pdftoppm", "-r", "80", "-f", "196", "-l", "196", "-jpeg", "t.pdf", "hand/page"], timeout=100)
for name, url in [("south", "https://www.apspdcl.in/"), ("vizag", "https://visakhapatnam.ap.gov.in/apepdcl/"), ("vizag2", "https://visakhapatnam.ap.gov.in/public-utility/apepdcl/"), ("ntr", "https://www.apcpdcl.in/company-profile.jsp")]:
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", get(url).decode("utf-8", "replace")); t = [" ".join(l.split()) for l in re.sub("<[^>]+>", "\n", t).split("\n") if l.strip()]
    keep = set()
    for i, l in enumerate(t):
        if re.search(r"INDIA$|5\d\d.{0,4}\d{3}\b|Postal|P ?& ?T|Seetham", l): keep |= set(range(i - 7, i + 2))
    (hand / f"{name}.txt").write_text("\n".join(t[i][:160] for i in sorted(keep) if 0 <= i < len(t) and not re.search(r"@|\d{10}|\b(sri|smt|shri)\b|IAS", t[i], re.I))[:3000])
(hand / "log.json").write_text(json.dumps(log, indent=0))
