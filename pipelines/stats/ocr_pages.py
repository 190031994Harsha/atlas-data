"""Text recognition for the one handbook that is a scan (Prakasam). python ocr_pages.py PDF OUT_FOLDER [FIRST]   needs rapidocr-onnxruntime
Writes the found words with their place, one JSON per page. Nothing from here is used unless its sums agree (see handbook.py, build.py)."""
import json, os, sys
from multiprocessing import Pool
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np, pymupdf
from pathlib import Path
E, DOC = None, None


def one(job):
    global E, DOC
    pdf, out, i = job
    f = Path(out) / f"{i + 1}.json"
    if f.exists():
        return i
    if E is None:
        from rapidocr_onnxruntime import RapidOCR
        E, DOC = RapidOCR(intra_op_num_threads=1), pymupdf.open(pdf)
    p = DOC[i].get_pixmap(dpi=200)
    im = np.frombuffer(p.samples, dtype=np.uint8).reshape(p.h, p.w, p.n)[:, :, :3]
    r, _ = E(im)
    f.write_text(json.dumps({"w": p.w, "h": p.h, "words": [[[round(v) for v in (min(q[0] for q in b), min(q[1] for q in b), max(q[0] for q in b), max(q[1] for q in b))], t, round(float(s), 3)] for b, t, s in (r or [])]}))
    return i


if __name__ == "__main__":
    pdf, out = sys.argv[1:3]
    n = len(pymupdf.open(pdf))
    with Pool(4) as pool:
        for i in pool.imap_unordered(one, [(pdf, out, i) for i in range(int(sys.argv[3]) if len(sys.argv) > 3 else 0, n)]):
            pass
