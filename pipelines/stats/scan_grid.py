"""The handbook of Prakasam is a scan. This reader finds the ruled lines of a table, cuts out every cell and reads the cells one by one.

It is safer than ocr_pages.py + ocr_grid.py, because a number can not slip into the next column. Needs rapidocr-onnxruntime and opencv.
A cell that cannot be read is filled only from the printed sums: kharif + rabi = total in the same row, the division total if it is the only gap of the division, or as 0 if the column adds up to the printed
division totals and district total without it. EYE holds cells read in the picture by eye (31 December 2026); the sums prove them as well.
"""
import json, re, unicodedata
from collections import Counter
from pathlib import Path

EYE = {(221, "Veligandla", 5): 4, (221, "Marripudi", 5): 7, (221, "Komarolu", 5): 7, (222, "Pedacherlopalle", 6): 7, (127, "Kondapi", 5): 68}
SEASONS = {94: 12, 97: 12, 98: 12, 101: 9}  # table 5.4: columns in threes, kharif, rabi, total
MODEL = None


def image(pdf, page, dpi=250):
    import numpy as np, pymupdf
    x = pymupdf.open(pdf)[page - 1].get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
    return np.frombuffer(x.samples, np.uint8).reshape(x.h, x.w).copy()


def cells(g):
    """straighten the page and give the boxes between the ruled lines"""
    import cv2, numpy as np
    dark = lambda g: cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]  # noqa: E731
    ln = cv2.HoughLinesP(dark(g), 1, np.pi / 1800, 400, minLineLength=g.shape[1] // 3, maxLineGap=15)
    a = [np.degrees(np.arctan2(y2 - y1, x2 - x1)) for x1, y1, x2, y2 in ln.reshape(-1, 4)] if ln is not None else [0]
    m = cv2.getRotationMatrix2D((g.shape[1] / 2, g.shape[0] / 2), float(np.median([x for x in a if abs(x) < 4] or [0])), 1)
    g = cv2.warpAffine(g, m, (g.shape[1], g.shape[0]), borderValue=255, flags=cv2.INTER_CUBIC); b = dark(g)
    h = cv2.dilate(cv2.morphologyEx(b, cv2.MORPH_OPEN, np.ones((1, 60), np.uint8)), np.ones((3, 9), np.uint8))
    v = cv2.dilate(cv2.morphologyEx(b, cv2.MORPH_OPEN, np.ones((45, 1), np.uint8)), np.ones((9, 3), np.uint8))
    st = cv2.connectedComponentsWithStats(255 - cv2.bitwise_or(h, v), connectivity=4)[2]
    return g, [tuple(int(v) for v in s[:4]) for s in st[1:] if 18 < s[3] < 90 and 25 < s[2] < 700 and s[4] > .75 * s[2] * s[3]]


def read(pdf, work, page):
    """rows of texts, kept in the work folder"""
    f = Path(work) / f"grid_{page}.json"
    if f.exists():
        return [[c[1] for c in r] for r in json.loads(f.read_text())]
    import cv2, numpy as np
    from rapidocr_onnxruntime import RapidOCR
    global MODEL
    MODEL = MODEL or RapidOCR(intra_op_num_threads=1)
    g, boxes = cells(image(pdf, page)); rows = []
    for r in sorted(boxes, key=lambda r: r[1] + r[3] / 2):
        y = r[1] + r[3] / 2
        if rows and abs(y - rows[-1][0]) < 12:
            rows[-1][1].append(r); rows[-1][0] = float(np.mean([q[1] + q[3] / 2 for q in rows[-1][1]]))
        else:
            rows.append([y, [r]])
    rows = [sorted(r) for _, r in rows if len(r) >= 3]; out = [[[c, "", 1.0] for c in r] for r in rows]; ims, at = [], []
    for i, r in enumerate(rows):
        for j, (x, y, w, h) in enumerate(r):
            s = g[y + 2:y + h - 2, x + 2:x + w - 2]; ys, xs = np.where(s < 130)
            if len(ys) >= 8:
                s = s[max(0, ys.min() - 6):ys.max() + 7, max(0, xs.min() - 10):xs.max() + 11]
                ims.append(cv2.cvtColor(cv2.copyMakeBorder(s, 4, 4, 8, 8, cv2.BORDER_CONSTANT, value=255), cv2.COLOR_GRAY2BGR)); at.append((i, j))
    res = (getattr(MODEL, "text_rec", None) or MODEL.text_recognizer)(ims); res = res[0] if isinstance(res, tuple) else res
    for (i, j), t in zip(at, res):
        out[i][j][1:] = [t[0], round(float(t[1]), 2)]
    f.write_text(json.dumps(out))
    return [[c[1] for c in r] for r in out]


def number(t):
    t = re.sub(r"[' ,]", "", unicodedata.normalize("NFKC", t)); t = re.sub(r"^[oO。.θ]$", "0", t)
    return float(t) if re.fullmatch(r"\d+(\.\d+)?|\.\d+", t) else None


def columns(folder, work, page, who):
    """[(heading, {mandal: value}, printed total, [cells not read])] like regroup.columns"""
    rows = read(f"{folder}/Prakasam-2024.pdf", work, page); w = Counter(map(len, rows)).most_common(1)[0][0]
    body, block, blocks, total = [], [], [], None
    for r in rows:
        if len(r) != w or not re.search("[A-Za-z]{3}", r[1]):
            continue
        name = re.sub(r"\s", "", r[1]).lower(); v = [number(c) for c in r[2:]]
        if page in SEASONS:
            for a in range(0, w - 2, 3):
                k, b, t = v[a:a + 3]
                v[a:a + 3] = [t - b if k is None and None not in (b, t) else k, t - k if b is None and None not in (k, t) else b, k + b if t is None and None not in (k, b) else t]
        if re.fullmatch("sub-?tota[lit]", name):
            blocks.append((v, block)); block = []
        elif name in ("total", "grandtotal"):
            total = v
        else:
            m = who(r[1].strip())
            if m not in (None, "sub", "total"):
                body.append((m, v)); block.append((m, v))
    out = []
    for j in range(w - 2):
        for m, v in body:
            for (p, n, c), x in EYE.items():
                if (p, c) == (page, j) and who(n) == m:
                    v[j] = x
        for t, b in blocks:  # one unread cell in a division: the printed division total minus the others
            gap = [v for _, v in b if v[j] is None]
            if len(gap) == 1 and t[j] is not None and t[j] >= sum(v[j] or 0 for _, v in b):
                gap[0][j] = round(t[j] - sum(v[j] or 0 for _, v in b), 2)
        miss = [m for m, v in body if v[j] is None]; s = lambda b: round(sum(v[j] or 0 for _, v in b), 2)  # noqa: B023,E731
        proven = total and s(body) == (total[j] or 0) and all(s(b) == (t[j] or 0) for t, b in blocks)
        out.append((f"column {j + 3}", add(body, j), total[j] or 0.0 if proven else total and total[j], [] if proven else miss))
    return out


def add(body, j):
    out = {}
    for m, v in body:  # town and country part of one mandal
        out[m] = out.get(m, 0.0) + (v[j] or 0.0)
    return out


def column(folder, work, page, j, who):
    return columns(folder, work, page, who)[j]
