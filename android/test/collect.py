"""collect.py GOT HAND: one folder for the public branch. Pictures as JPG. Stops if the account name stands anywhere."""
import glob, json, os, shutil, sys

from PIL import Image

got, hand = sys.argv[1:3]
owner = os.environ["GITHUB_REPOSITORY"].split("/")[0].lower().encode()
os.makedirs(hand, exist_ok=True)
md, check = ["# Android trial: what was seen", ""], f"{got}/packages/check.json"
if os.path.exists(check):
    c = json.load(open(check)); shutil.copy(check, f"{hand}/package.json")
    for name, r in c.items():
        if name != "wrong": md.append(f"- {name}: {r['bytes'] / 1e6:.1f} MB, version {r['version']}, {len(r['permissions'])} permissions, account name found: {r['holds_account_name']}")
    md += [f"- WRONG: {w}" for w in c["wrong"]]
report, blue = [], []
for folder in sorted(glob.glob(f"{got}/seen-*/api-*")):
    api = os.path.basename(folder); os.makedirs(f"{hand}/{api}", exist_ok=True)
    if os.path.exists(f"{folder}/log.txt"): shutil.copy(f"{folder}/log.txt", f"{hand}/{api}/log.txt")
    for p in sorted(glob.glob(f"{folder}/*.png")):
        i = Image.open(p).convert("RGB"); f = 540 / min(i.size)
        if any(k in p for k in ("6-drive", "17-", "17b-", "13b-", "7-after")):
            # The route is drawn in a strong blue; share of it in the map part of the picture.
            part = i.crop((0, int(i.height * 0.25), i.width, int(i.height * 0.72))).resize((270, 280)); n = sum(1 for r, g, b in part.getdata() if b > 190 and r < 100 and 95 < g < 190 and b - r > 120)
            blue.append(f"{api} {os.path.basename(p)[:-4]}: {n / 756:.1f} % of the map is route blue")
        i.resize((round(i.width * f), round(i.height * f))).save(f"{hand}/{api}/{os.path.basename(p)[:-4]}.jpg", quality=82)
    if not os.path.exists(f"{folder}/report.json"): continue
    r = json.load(open(f"{folder}/report.json")); report.append(r)
    md += ["", f"## Android {r['facts'].get('android')} (API {r['api']}), WebView {r['facts'].get('webview')}, {r.get('minutes', '?')} minutes", ""]
    for t in r["tests"]: md.append(f"- **{'passed' if t['ok'] else 'open' if t['ok'] is None else 'FAILED'}** {t['name']} ({t.get('seconds', 0)} s){': ' + t['note'] if t.get('note') else ''}")
md += ["", "## Blue line of the route in the pictures", ""] + [f"- {b}" for b in blue]
for b in blue: print("RESULT", b)
json.dump(report, open(f"{hand}/report.json", "w"), indent=1, ensure_ascii=False)
open(f"{hand}/report.md", "w").write("\n".join(md) + "\n")
bad = 0
for folder, _, files in os.walk(hand):
    for f in files:
        if owner in open(os.path.join(folder, f), "rb").read().lower() or owner in f.lower().encode(): bad += 1
if bad: print(f"RESULT WRONG the account name stands in {bad} files: nothing is published"); sys.exit(1)
print("RESULT collected", sum(len(f) for _, _, f in os.walk(hand)), "files")
