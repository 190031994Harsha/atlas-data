"""Turn recognised words (ocr_pages.py) into the same page tables that handbook_tables.py gives. python ocr_grid.py OCR_FOLDER PARTS_FOLDER PDF_NAME"""
import json, pickle, re, sys
from pathlib import Path

NUM = re.compile(r"^-?[\d,.]*\d[\d,.]*$|^-+$")


def fix(t):
    t = t.strip()
    t = re.sub(r"(?<=[A-Za-z])!", "l", t)
    u = re.sub(r"[oOQ]", "0", t) if re.fullmatch(r"[\doOQ,.\-lI|]+", t) else t
    u = re.sub(r"[lI|]", "1", u) if re.fullmatch(r"[\d,.\-lI|]+", u) else u
    return u


def grid(page):
    words = [(b, fix(t), s) for b, t, s in page["words"]]
    nums = [w for w in words if NUM.match(w[1])]
    if len(nums) < 40:
        return None, words
    rows = []  # lines of words by the middle of their height
    for w in sorted(words, key=lambda w: (w[0][1] + w[0][3]) / 2):
        y = (w[0][1] + w[0][3]) / 2
        if rows and y - rows[-1][0] < 0.55 * (w[0][3] - w[0][1]):
            rows[-1][1].append(w); n = len(rows[-1][1]); rows[-1][0] += (y - rows[-1][0]) / n
        else:
            rows.append([y, [w]])
    def is_data(ws):
        return sum(bool(NUM.match(w[1])) for w in ws) >= 2 and any(re.search(r"[A-Za-z]{3}", w[1]) for w in ws)
    good = [is_data(ws) and not re.search(r"(?i)table|census|wise|\b20\d\d-|number", " ".join(w[1] for w in ws)) for _, ws in rows]
    first = next((i for i in range(len(rows) - 3) if good[i] and sum(good[i:i + 4]) >= 3), None)
    if first is None:
        return None, words
    data = [ws for _, ws in rows[first:] if is_data(ws)]
    left = max((max(w[0][2] for w in ws if re.search(r"[A-Za-z]{3}", w[1])) for ws in data if any(re.search(r"[A-Za-z]{3}", w[1]) for w in ws)), default=0)
    names_x = sorted(min(w[0][0] for w in ws if re.search(r"[A-Za-z]{3}", w[1])) for ws in data)
    nx = names_x[len(names_x) // 2]
    xs = sorted(((w[0][0] + w[0][2]) / 2, w[0][2] - w[0][0]) for ws in data for w in ws if NUM.match(w[1]) and w[0][0] > nx + 20)
    cols = []
    for x, wd in xs:
        if cols and x - cols[-1][-1] < 24:
            cols[-1].append(x)
        else:
            cols.append([x])
    cols = [c for c in cols if len(c) >= 0.4 * len(data)]
    mid = [sum(c) / len(c) for c in cols]
    if len(mid) < 1:
        return None, words
    def col(b):
        x = (b[0] + b[2]) / 2
        j = min(range(len(mid)), key=lambda j: abs(mid[j] - x))
        return j if abs(mid[j] - x) < 60 else None
    out = []
    head = ["" for _ in mid]
    gap = min([b - a for a, b in zip(mid, mid[1:])], default=100)
    for _, ws in rows[:first]:
        if sum(bool(re.fullmatch(r"\(?\d{1,2}\)?", w[1])) for w in ws) >= 2:
            continue
        for b, t, _s in sorted(ws, key=lambda w: w[0][0]):
            if b[2] < nx + 30 or re.search(r"(?i)^table|wise|census|^\(?in |2023|year", t) or b[2] - b[0] > 0.5 * page["w"]:
                continue
            hit = [j for j, m in enumerate(mid) if b[0] - 0.15 * gap <= m <= b[2] + 0.15 * gap] or ([col(b)] if col(b) is not None else [])
            for j in hit:
                head[j] = (head[j] + " " + t).strip()
    out.append(["Mandal Name"] + head)
    for ws in data:
        name = " ".join(w[1] for w in sorted(ws, key=lambda w: w[0][0]) if re.search(r"[A-Za-z]{2}", w[1]))
        r = [name] + [""] * len(mid)
        for b, t, s in ws:
            if NUM.match(t) and b[0] > nx + 20:
                j = col(b)
                if j is not None:
                    r[j + 1] = "" if r[j + 1] else t
        out.append(r)
    return out, words


def main(src, parts, name):
    pages = []
    for f in sorted(Path(src).glob("*.json"), key=lambda f: int(f.stem)):
        p = json.loads(f.read_text())
        g, words = grid(p)
        top = [t for b, t, _ in sorted(words, key=lambda w: w[0][1])[:8]]
        text = " ".join(top)
        m = re.search(r"(?i)table\s*[-–:.]*\s*(\d+)\s*\.\s*(\d+)", text)
        title = next((t for t in top if re.search(r"(?i)wise|land util|rainfall", t)), "")
        # a title in two lines: add the line below
        i = top.index(title) if title else 0
        title = " ".join(top[i:i + 2])
        pages.append({"page": int(f.stem), "heads": [(0, f"{int(m[1])}.{int(m[2])}" if m else "", title)] if m or title else [], "tables": [(100, g)] if g else [], "chars": 999})
    for f in Path(parts).glob(f"{name}-*.pkl"):
        f.unlink()
    (Path(parts) / f"{name}-0.pkl").write_bytes(pickle.dumps((name + ".pdf", pages)))
    print(len(pages), "pages", sum(bool(p["tables"]) for p in pages), "with a table")


if __name__ == "__main__":
    main(*sys.argv[1:4])
