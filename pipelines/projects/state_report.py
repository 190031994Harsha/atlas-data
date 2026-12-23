"""Read the state's Project Status Report (November 2026) by coordinates: 526 converted, 303 grounded, 188 to be converted.

python pipelines/projects/state_report.py REPORT.pdf OUT.json
Every row: list, n, name, department, district, crore, jobs, page. Compares the sums with the sums printed in the report.
"""
import json, re, sys
import pymupdf

doc = pymupdf.open(sys.argv[1])
HEAD_WORDS = {"#", "Project", "Name", "Department", "District", "Investment", "Potential", "(₹", "Cr)", "Jobs"}
rows, part, printed = [], None, {}
for pno, page in enumerate(doc, 1):
    words = [(w[0], (w[1] + w[3]) / 2, w[2], w[4]) for w in page.get_text("words")]
    text = " ".join(w[3] for w in sorted(words, key=lambda w: (round(w[1]), w[0])))
    if pno > 4:  # titles of the three lists
        for key, title in (("converted", "List of Projects Converted"), ("grounded", "Projects Grounded"), ("open", "Projects to be Converted")):
            if title in text:
                part = key
                printed[key] = text[:700]
    if part is None:
        continue
    head = [y for x, y, _, t in words if t == "#" and 60 < x < 80]
    if not head:
        continue
    body = [w for w in words if min(head) < w[1] < 880 and w[3] != "Page" and not (
        w[3] in HEAD_WORDS and any(-12 < w[1] - h < 9 for h in head))]
    nums = sorted((y, t) for x, y, x1, t in body if 60 < x < 82 and re.fullmatch(r"\d{1,3}", t))
    got = {i: {"name": [], "department": [], "district": [], "crore": [], "jobs": []} for i in range(len(nums))}
    for x, y, x1, t in body:
        if x < 84:
            continue
        i = min(range(len(nums)), key=lambda k: abs(nums[k][0] - y))
        if abs(nums[i][0] - y) > 14:
            continue
        mid = (x + x1) / 2
        col = "name" if x < 284 else "department" if mid < 388 else "district" if mid < 472 else "crore" if mid < 536 else "jobs"
        got[i][col].append((y, x, t))
    for i, (y, n) in enumerate(nums):
        def cell(c):
            # words of one printed line differ by up to 3 points in height (different fonts): group them, then sort by x
            lines, last = [], None
            for yy, x, t in sorted(got[i][c]):
                if last is None or yy - last > 4.5:
                    lines.append([])
                    last = yy
                lines[-1].append((x, t))
            return " ".join(t for ln in lines for _, t in sorted(ln)).replace("- ", "-").strip()
        def num(c):
            v = cell(c).replace(",", "").replace(" ", "")
            return float(v) if re.fullmatch(r"\d+(\.\d+)?", v) else (None if v in ("", "-", "–") else v)
        rows.append({"list": part, "n": int(n), "name": cell("name"), "department": cell("department"), "district": cell("district"),
                     "crore": num("crore"), "jobs": num("jobs"), "page": pno})
for key in ("converted", "grounded", "open"):
    r = [x for x in rows if x["list"] == key]
    ok = [x["n"] for x in r] == list(range(1, len(r) + 1))
    bad = [x for x in r if isinstance(x["crore"], str) or isinstance(x["jobs"], str)]
    print(key, len(r), "rows, numbered without gaps:", ok, "| crore", round(sum(x["crore"] or 0 for x in r if x not in bad), 2),
          "| jobs", round(sum(x["jobs"] or 0 for x in r if x not in bad)), "| unread cells", len(bad))
json.dump(rows, open(sys.argv[2], "w"), ensure_ascii=False, indent=0)
