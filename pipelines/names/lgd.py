"""Village names in Telugu from the village list of the Local Government Directory, joined by its own code.

    python -m pipelines.names.lgd FILE [all]     FILE = the downloaded list (.csv, .xlsx, or the web page that the site calls .xls)

The directory asks for a captcha, so a person fetches the list (state Andhra Pradesh, all villages). It may be reproduced free of charge with the source shown.
Fills only villages without a sourced name (`all`: prints also where the list differs from the name we have; nothing is changed there).
A name is refused if it is not plain Telugu, does not sound like the English name, or the no-label rules refuse it. `join` writes names.json anew: run this after it.
Afterwards:
    python -m pipelines.names.apply && python pipelines/names/own.py && python tools/catalog.py && python tools/validate.py
"""
from __future__ import annotations
import csv, html, json, re, sys
from collections import Counter
from pathlib import Path
from pipelines.base.telugu_names import sounds_like
from pipelines.names.join import DATA, ROOT, RULES, clean


def table(f: Path) -> list[list[str]]:
    raw = f.read_bytes()
    if raw[:2] == b"PK":
        import openpyxl
        book = openpyxl.load_workbook(f, read_only=True, data_only=True)
        return [["" if c is None else str(c).strip() for c in r] for s in book for r in s.iter_rows(values_only=True)]
    if raw[:4] == b"\xd0\xcf\x11\xe0": raise SystemExit("an old Excel file: open it and save it as .xlsx or .csv first")
    text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace")
    if re.search(r"<t[dr][ >]", text, re.I):
        cell = lambda c: " ".join(html.unescape(re.sub(r"<[^>]+>", " ", c)).split())
        return [[cell(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S | re.I)] for r in re.findall(r"<tr[^>]*>(.*?)</tr>", text, re.S | re.I)]
    first = next((l for l in text.splitlines() if "ode" in l), "")
    return [[c.strip() for c in r] for r in csv.reader(text.splitlines(), delimiter=max(",;\t|", key=first.count))]


def columns(rows: list[list[str]]) -> tuple[int, int, int]:
    """Row of the headings, column of the village code, column of the name in the local language."""
    for n, r in enumerate(rows[:40]):
        h = [re.sub(r"[^a-z]", "", c.lower()) for c in r]
        code = next((i for i, c in enumerate(h) if c.startswith("villagecode") or c == "villagelgdcode"), None)
        name = next((i for i, c in enumerate(h) if "local" in c and ("village" in c or "name" in c) and not re.search("district|state|block", c)), None)
        if code is not None and name is not None: return n, code, name
    raise SystemExit("no headings 'Village Code' and 'Village Name (In Local language)' in the first 40 rows")


def read(f: Path) -> dict[str, str]:
    rows = table(f); n, code, name = columns(rows)
    return {f"v:{int(r[code].split('.')[0])}": r[name] for r in rows[n + 1:] if len(r) > max(code, name) and re.fullmatch(r"\d+(\.0)?", r[code]) and r[name]}


def join(found: dict[str, str], units: list[dict]) -> tuple[dict[str, str], Counter, list[tuple]]:
    new, count, other = {}, Counter(), []
    for u in units:
        raw, en, te = found.get(u["id"]), u["name"]["en"], u["name"].get("te")
        if not raw: count["not in the list, or without a Telugu name there"] += not te; continue
        label = clean(raw)
        if te:
            if label and label != te: other.append((u["id"], en, te, label))
            continue
        if not label: count["refused: not plain Telugu"] += 1
        elif sounds_like(en, label) < 0.8: count["refused: does not sound like the English name"] += 1
        elif not RULES.name_ok(en) or not RULES.name_ok(label): count["refused by the rules"] += 1
        else: new[u["id"]] = label
    return new, count, other


def main(f: Path, everything: bool) -> None:
    units = [u for p in sorted((ROOT / "out/units/villages").glob("*.json")) for u in json.loads(p.read_text(encoding="utf-8"))["units"]]
    d = json.loads(DATA.read_text(encoding="utf-8")); new, count, other = join(read(f), units)
    d["names"] |= {k: [v, "src:lgd", "code"] for k, v in new.items()}; d["drop"] = {k: v for k, v in d["drop"].items() if k not in new}
    names = d.pop("names"); lines = ",\n".join(f"{json.dumps(k)}: {json.dumps(x, ensure_ascii=False)}" for k, x in sorted(names.items()))
    DATA.write_text(json.dumps(d, ensure_ascii=False)[:-1] + ', "names": {\n' + lines + "\n}}\n", encoding="utf-8")      # the form of join.py
    print(len(new), "villages filled;", dict(count), ";", len(other), "other villages are spelled differently in the list")
    if everything: print(*("\t".join(x) for x in other), sep="\n")


if __name__ == "__main__": main(Path(sys.argv[1]), "all" in sys.argv[2:])
