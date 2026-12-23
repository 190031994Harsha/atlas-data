"""District tables of the Season and Crop Report 2024-25 and of the Statistical Abstract 2024, read from the text of the PDF.

A table is used only if all 26 districts and the state row are there in the printed order and the districts add up to the printed state total.
"""
import re, subprocess

ORDER = [("srikakulam", 519), ("vizianagaram", 521), ("parvathipuram", 743), ("alluri|asr", 745), ("visakhapatnam", 520), ("anakapalli", 744), ("kakinada", 746),
         ("ambed|konaseema", 747), ("eastgod", 505), ("west|godavari", 523), ("eluru", 748), ("krishna", 510), ("ntr", 749), ("guntur", 506), ("bapatla", 750),
         ("palnadu", 751), ("prakasam", 517), ("nellore", 515), ("kurnool", 511), ("nandyal", 755), ("anan?tha?puramu", 502), ("srisat", 754), ("ysr", 504),
         ("annamayya", 753), ("chittoor", 503), ("tirupati", 752), ("andhrapradesh", 0)]


def pages(pdf):
    return subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, timeout=300).stdout.decode("utf-8", "replace").split("\f")


def num(s):
    return 0.0 if s in "-–" else float(s.replace(",", ""))


def table(text, title, cols):
    """rows {district code: [cols numbers]}, state under 0; every row must carry the name of its district on its own line or on a neighbour"""
    if not re.search(title, re.sub(r"\s+", " ", text)):
        raise ValueError(f"title {title} is not on the page")
    lines = [x for x in text.split("\n") if x.strip()]; rows = []
    for i, x in enumerate(lines):
        x = re.sub(r"(\d)\s*%", r"\1", x)
        m = re.search(r"((?:(?:^|(?<=[\sA-Za-z.]))(?:-?\d[\d,]*(?:\.\d+)?|[-–])\s+){%d}(?:-?\d[\d,]*(?:\.\d+)?|[-–]))\s*$" % (cols - 1) if cols > 1 else r"((?<=\s)(?:-?\d[\d,]*(?:\.\d+)?|[-–]))\s*$", x)
        if m and not re.fullmatch(r"[\s\d()]+", x):
            rows.append((i, [num(c) for c in m[1].split()]))
    out, k = {}, 0
    for i, v in rows:
        if k == len(ORDER):
            break
        near = re.sub(r"[^a-z]", "", "".join(re.sub(r"[-\d,.()]+", " ", lines[j]) for j in (i - 1, i, i + 1) if 0 <= j < len(lines)).lower())
        own = re.sub(r"[^a-z]", "", lines[i].lower())
        pat, code = ORDER[k]
        if re.search(pat, own) or (not own or k in (2, 3, 7, 9, 8)) and re.search(pat, near):
            out[code] = v; k += 1
        elif k:
            raise ValueError(f"{title}: expected {pat}, line {lines[i].strip()[:90]}")
    if k != len(ORDER):
        raise ValueError(f"{title}: only {k} rows")
    return out


def column(text, title, cols, i, slack=30.0, total=True):
    """one column (0 = first number after the name); the 26 districts must add up to the state row"""
    t = {c: v[i] for c, v in table(text, title, cols).items()}
    s = sum(v for c, v in t.items() if c)
    if total and abs(s - t[0]) > slack:
        raise ValueError(f"{title} column {i}: districts {s:.0f}, printed state {t[0]:.0f}")
    if total:
        print(f"{title[:44]:46} col {i}: 26 districts {s:12,.0f}   printed state {t[0]:12,.0f}   difference {s - t[0]:+.0f}")
    return t
