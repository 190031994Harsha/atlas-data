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
page = "https://www.apspdcl.in/electricity-tariff.php"
links = []
if log[-1]["robots"]:
    text = get(page).decode("utf-8", "replace")
    for href, label in re.findall(r'(?is)<a[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', text):
        links.append([urllib.parse.urljoin(page, href).replace(" ", "%20"), re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", label)).strip()[:120]])
(hand / "links.json").write_text(json.dumps([l for l in links if re.search(r"tariff|TO_|20\d\d|pdf", " ".join(l), re.I)], indent=0))
want = [l for l in links if re.search(r"2026", " ".join(l)) and re.search(r"schedule|tariff order|TO_", " ".join(l), re.I) and l[0].lower().endswith(".pdf")]
want.sort(key=lambda l: "chedule" not in " ".join(l))
for n, (url, label) in enumerate(want[:3]):
    body = get(url, 240)
    if body[:4] != b"%PDF": continue
    Path("t.pdf").write_bytes(body)
    lines = subprocess.run(["pdftotext", "-layout", "t.pdf", "-"], capture_output=True, timeout=300).stdout.decode("utf-8", "replace").split("\f")
    out = [f"# {url} | {label} | pages {len(lines)}"]
    for i, p in enumerate(lines, 1):
        if re.search(r"domestic", p, re.I) and re.search(r"226|above 400|>\s*400|0\s*-\s*30\b", p, re.I): out.append(f"## page {i}\n{p[:3500]}")
    (hand / f"tariff{n}.txt").write_text("\n".join(out[:12]))
(hand / "log.json").write_text(json.dumps(log, indent=0))
