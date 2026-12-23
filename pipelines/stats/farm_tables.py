"""Take the ruled tables of the crop chapter (5.3, 5.4) and of the 2011 population (1.3) out of the District Handbooks 2024.

python farm_tables.py FOLDER_WITH_PDFS PARTS_FOLDER      about two minutes on 4 processors; the result stays on the building machine, never in git
farm.py reads the parts. Prakasam is a scan and is left out.
"""
import pickle, re, sys
from multiprocessing import Pool
from pathlib import Path
import handbook_tables as ht
import pymupdf


def one(job):
    path, i = job
    page = pymupdf.open(path)[i]; text = page.get_text()
    ys = []
    for m in ht.HEAD.finditer(text):
        no = f"{int(m[1])}.{int(m[2])}"; hit = page.search_for(no)
        ys.append((min((r.y0 for r in hit), default=0), no, " ".join(m[3].split())[:160]))
    return path, {"page": i + 1, "heads": sorted(ys), "tables": [(t.bbox[1], t.extract()) for t in page.find_tables().tables], "text": text[:1500]}


CROPS = r"paddy|rice|maize|groundnut|cotton|chill"


def wanted(path):
    """the 2011 population, the land-use table with the cropped area, and the pages of table 5.4 that name one of the five crops"""
    t = [re.sub(r"[^a-z0-9.]", "", p.get_text().lower()) for p in pymupdf.open(path)]
    pop = [i for i in range(20, len(t)) if ("ruralandurbanpop" in t[i] or "table1.3" in t[i]) and "2011" in t[i]][:2]
    land = [i for i in range(40, len(t)) if "landutili" in t[i] and re.search("cropped|grossareasown", t[i]) and "category" not in t[i]][:2]
    crop = [i for i in range(40, len(t)) if re.search(r"mandalwise|seasonwise", t[i]) and re.search(r"principalcrop", t[i]) and re.search(CROPS, t[i])
            and "kharif" in t[i] and "irrigated" not in t[i]]
    gross = [i for i in range(60, len(t)) if "grossareasown" in t[i] and "principalcrop" in t[i] and "category" not in t[i]][:1]  # the last page of table 5.4; later ones are irrigated land
    return sorted({*pop, *land, *crop[:14], *gross})


if __name__ == "__main__":
    jobs = []
    for p in sorted(Path(sys.argv[1]).glob("*.pdf")):
        if "Prakasam" not in p.name:
            w = wanted(p); jobs += [(str(p), i) for i in w]; print(p.stem, [i + 1 for i in w], flush=True)
    res = {}
    with Pool(4) as pool:
        for path, r in pool.imap(one, jobs):
            res.setdefault(path, []).append(r)
    Path(sys.argv[2]).mkdir(exist_ok=True)
    for path, rows in res.items():
        (Path(sys.argv[2]) / f"{Path(path).stem}-0.pkl").write_bytes(pickle.dumps((path, rows)))
