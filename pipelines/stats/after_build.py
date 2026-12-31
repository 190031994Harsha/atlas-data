"""Small corrections of out/stats/unit after build.py. Run it after every build; a second run changes nothing.

python pipelines/stats/after_build.py          needs only the published files
1. A district figure that is our own sum of the mandals (source: handbooks) is `estimated` with a method, not `official`. The same for the schools of a mandal
   (three tables added together).
2. Where all mandals of a district have a figure and their sum differs by more than 2 per cent from the figure of the district (Statistical Abstract), the
   district fact says so. Both sides were read again in the books on 23 December 2026: neither was read wrongly, the two books of the same office differ.
   Example: Ananthapuramu, primary health centres: 45 in the abstract and in table 2.1 of the handbook, 54 in table 2.3 of the same handbook.
3. The mandals in WRONG_SCHOOLS lose their school figures, in the unit file and in the matrix. The district keeps its figure.
4. The mandals in WRONG_LAND lose the shares of sown and irrigated land.
"""
import json, re
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "out"
UNIT = OUT / "stats/unit"
HB = "src:des-handbooks-2024"
# Guntur volume: page 274 prints 68 high schools for Medikonduru and 90 for Phirangipuram, page 275 only 167 and 108 teachers in them. So the source looks wrong there.
WRONG_SCHOOLS = {"Medikonduru", "Phirangipuram"}
SCHOOL_KEYS = {"schools", "schools_high", "schools_rate", "schools_high_rate"}
# Parvathipuram Manyam volume: tables 5.2 and 5.4 swap the land of these two mandals, and the book does not say which is right.
WRONG_LAND = {"Kurupam", "Palakonda"}
LAND_KEYS = {"sown_share", "irrigated_share"}
COUNTS = ["bank_branches", "pensions", "schools", "colleges_junior", "health_centres", "ration_cards", "anganwadis"]
SUM = "The figures of all mandals of today's district, printed in the District Handbooks 2024, added together."
SCHOOLS = "Primary, upper primary and high schools, printed in three tables of the District Handbook 2024, added together."
EN = "Two tables of the state differ: the mandals in the District Handbook add up to {}."
TE = "రెండు ప్రభుత్వ పట్టికల్లో తేడా ఉంది: జిల్లా హ్యాండ్‌బుక్‌లోని మండలాలన్నీ కూడితే {}."


def indian(n):
    s = str(int(n)); h, t = s[:-3], s[-3:]
    return (re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", h) + "," + t) if h else t


def with_note(fact, extra):
    note = dict(fact.get("note") or {})
    for lang, form, x in (("en", EN, extra), ("te", TE, extra)):
        old = re.sub(r"\s*" + re.escape(form).replace(r"\{\}", r"[\d,]+"), "", note.get(lang, "")).strip()
        end = "" if not old or old[-1] in ".!?" else "."
        note[lang] = (old + end + " " if x and old else old) + (form.format(indian(x)) if x else "")
    note = {k: v for k, v in note.items() if v}
    fact.pop("note", None)
    if note:
        fact["note"] = note


def main():
    read = lambda lev, c: json.loads((UNIT / lev / f"{c}.json").read_text("utf-8"))  # noqa: E731
    def write(lev, c, d):
        p = UNIT / lev / f"{c}.json"; s = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
        if p.read_text("utf-8") != s:
            p.write_text(s, "utf-8"); return 1
        return 0
    changed, kids, noted, out, land = 0, {}, [], [], []
    for u in json.loads((OUT / "units/mandals.json").read_text("utf-8"))["units"]:
        c = u["id"][2:]; d = read("mandal", c)
        if u["name"]["en"] in WRONG_SCHOOLS and u["parent"] == "d:506":
            d["facts"] = [f for f in d["facts"] if f["key"] not in SCHOOL_KEYS]; out.append(u["id"])
        if u["name"]["en"] in WRONG_LAND and u["parent"] == "d:743":
            d["facts"] = [f for f in d["facts"] if f["key"] not in LAND_KEYS]; land.append(u["id"])
        for f in d["facts"]:
            if f["key"] == "schools" and f["source"] == HB:
                f["kind"], f["method"] = "estimated", SCHOOLS
        changed += write("mandal", c, d); kids.setdefault(u["parent"][2:], []).append({f["key"]: f["value"] for f in d["facts"]})
    for c, ms in kids.items():
        d = read("district", c)
        for f in d["facts"]:
            k = f["key"]
            if f["source"] == HB and (f["kind"] == "official" or f.get("method") == SUM):
                f["kind"], f["method"] = "estimated", SUM
            elif k in COUNTS:  # mandals without a figure can only make the sum too small, so a larger sum is told in any case
                s = sum(m.get(k, 0) for m in ms); far = s > f["value"] * 1.02 or all(k in m for m in ms) and s < f["value"] * .98
                if far or "Two tables of the state" in (f.get("note") or {}).get("en", ""):
                    with_note(f, s if far else None)
                if far:
                    noted.append(f"{d['name']['en']} {k} {f['value']:g} / mandals {s:g}")
        changed += write("district", c, d)
    assert len(out) == len(WRONG_SCHOOLS) and len(land) == len(WRONG_LAND), (out, land)
    p = OUT / "stats/matrix/mandal.json"; old = p.read_text("utf-8"); t = json.loads(old)
    for i, k in enumerate(t["metrics"]):
        if k in SCHOOL_KEYS or k in LAND_KEYS:
            for c in out if k in SCHOOL_KEYS else land:
                t["values"][t["units"].index(c)][i] = None
    new = json.dumps(t, ensure_ascii=False, separators=(",", ":"))
    if new != old:
        p.write_text(new, "utf-8"); changed += 1
    print(changed, "files changed;", len(noted), "notes:", "; ".join(noted))


if __name__ == "__main__":
    main()
