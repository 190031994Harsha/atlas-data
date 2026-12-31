"""Telugu names for projects that have none.   build.py calls apply(items) before writing; python pipelines/projects/telugu.py [seed] shows a sample.

1. data/telugu_names.tsv (id, te, en): central, state and road entries, written one by one. If the English title has changed since, the Telugu one is not used.
2. data/telugu_list.tsv (en, te): titles of the state's list that describe the thing itself.
3. All others of the state's list: the company name stays in Latin letters, and the department of the state that lists it gives the field of business.
   Nothing is concluded from the name of a company.
"""
import json, random, re, sys
from collections import Counter
from pathlib import Path

from derive import EN, grouped, said

HERE = Path(__file__).resolve().parent
FIELD = {"Industries": "పరిశ్రమల రంగం", "NREDCAP": "పునరుత్పాదక ఇంధన రంగం", "Tourism": "పర్యాటక రంగం", "IT & Electronics": "ఐటీ, ఎలక్ట్రానిక్స్ రంగం", "Food Processing": "ఫుడ్ ప్రాసెసింగ్ రంగం",
         "APCRDA": "అమరావతి రాజధాని ప్రాంతం", "MAUD": "పట్టణాభివృద్ధి రంగం", "Health, Medical & Family Welfare": "ఆరోగ్య రంగం", "Handlooms And Textiles": "చేనేత, వస్త్ర రంగం",
         "Higher Education": "ఉన్నత విద్యా రంగం", "Mines And Geology": "గనుల రంగం", "I&I - APMB": "పోర్టుల రంగం", "I&I - APADCL": "విమానాశ్రయాల రంగం"}  # EDB (investment promotion) names no field: left out
NUMBER = {"I": 1, "II": 2, "III": 3, "IV": 4}
WORDS = [(r"\s*-\s*Expansion \(Phase IV\)", " (విస్తరణ, 4వ దశ)"), (r"\(Expansion-(\d)\)", r"(విస్తరణ-\1)"), (r"\(Expansion\)|\s-\s?Expansion\b|\bExpansion$", "(విస్తరణ)"), (r"\(Phase-II and Phase-III\)", "(2, 3 దశలు)"),
         (r"\bUnit-(\w+)", lambda m: f"యూనిట్-{NUMBER.get(m[1], m[1])}")]


def table(name):
    return [ln.split("\t") for ln in (HERE / "data" / name).read_text("utf-8").splitlines() if ln.strip()]


def company(en):
    for pattern, te in WORDS:
        en = re.sub(pattern, te, en)
    return re.sub(r"(?<=\S)\(విస్తరణ", " (విస్తరణ", en)


def apply(items):
    """Adds name.te where it is missing; returns the items that stay without."""
    single, titles, left = {r[0]: r[1:] for r in table("telugu_names.tsv")}, dict(table("telugu_list.tsv")), []
    for e in items:
        n = e["name"]
        if n.get("te"):
            continue
        te, en = single.get(e["id"], (None, None))
        if en == n["en"]:
            n["te"] = te
        elif e.get("sec") == "list":
            field = FIELD.get(next((f["value"] for f in e.get("facts") or [] if f["key"] == "department"), None))
            if n["en"] in titles:
                n["te"] = titles[n["en"]]
            elif field:
                n["te"] = f"{company(n['en'])}: {field}"
        if not n.get("te"):
            left.append(e)
    return left


# --- texts ------------------------------------------------------------------------------------------------------------------------
# data/texts_te.tsv (English, Telugu; sorted): the words of the entries, written one by one. RULES: sentences of one form. Compared with Indian grouping of the figures, so that 100,000 and 1,00,000 are one text.
WIKI = (re.compile(r"\s*\(from Wikipedia, its own source not opened\)\.?$"), " (వికీపీడియా నుంచి; దాని మూల పత్రాన్ని చూడలేదు).")
MONTH = {m: said(f"2000-{i + 1:02d}")[1].split()[1] for i, m in enumerate(EN)}
NAMED = "(" + "|".join(EN) + r") (20\d\d)"
RULES = [(re.compile(p + r"\.?"), te) for p, te in (  # one sentence form each, with figures, dates and names taken over as they are
    (r"Contract awarded to (.+?)", lambda m: f"{m[1]} సంస్థకు కాంట్రాక్టు ఇచ్చారు"),
    (r"Cost in the railway ministry's answer in the Lok Sabha of 30 December 2026, for ([\d,]+) km", lambda m: f"2026 డిసెంబర్ 30న లోక్‌సభలో రైల్వే శాఖ సమాధానంలోని వ్యయం, {m[1]} కిలోమీటర్లకు."),
    (r"([\d.]+) percent", lambda m: f"{m[1]} శాతం."),
    (r"About ([\d.]+) percent", lambda m: f"సుమారు {m[1]} శాతం."),
    (r"([\d,.]+) acres", lambda m: f"{m[1]} ఎకరాలు."),
    (r"([\d,.]+) metres", lambda m: f"{m[1]} మీటర్లు."),
    (r"(?:₹|Rs )?([\d,.]+) crore(?: rupees)?", lambda m: f"₹{m[1]} కోట్లు."),
    (rf"(?:₹|Rs )?([\d,.]+) crore(?: rupees)? \({NAMED}\)", lambda m: f"₹{m[1]} కోట్లు ({m[3]} {MONTH[m[2]]})."),
    (r"A state review gives ([\d.]+) percent", lambda m: f"రాష్ట్ర సమీక్ష ప్రకారం {m[1]} శాతం."),
    (r"Progress is reported as ([\d.]+) percent", lambda m: f"నివేదిక ప్రకారం పురోగతి {m[1]} శాతం."),
    (rf"The Chief Minister names {NAMED} as the target", lambda m: f"లక్ష్యం {m[2]} {MONTH[m[1]]} అని ముఖ్యమంత్రి చెప్పారు."),
    (rf"The deadline is reported as extended to {NAMED}", lambda m: f"గడువును {m[2]} {MONTH[m[1]]} వరకు పొడిగించినట్లు నివేదిక."))]


def indian(text):
    """150,000 -> 1,50,000"""
    return re.sub(r"(?<![\d,.])\d{1,3}(?:,\d{3})+(?![\d,]*\d)", lambda m: grouped(int(m[0].replace(",", ""))), text)


def texts(e, path=""):
    """(path, {en, te?}) of every text of an entry."""
    if isinstance(e, dict):
        if isinstance(e.get("en"), str):
            yield path, e
        for k, v in e.items():
            yield from texts(v, f"{path}.{k}" if path else k)
    elif isinstance(e, list):
        for v in e:
            yield from texts(v, path)


def telugu(en, known):
    en = indian(en)
    if en in known:
        return known[en]
    if WIKI[0].search(en):
        head = WIKI[0].sub("", en)
        te = telugu(head, known) or telugu(head + ".", known)
        return te and te.rstrip(" .") + WIKI[1]
    head = re.match(r"([\d,.]+): (?=\D)", en)
    if head:  # a figure of the entry in front of its own note
        te = telugu(en[head.end():], known)
        return te and head[0] + te
    for pattern, te in RULES:
        m = pattern.fullmatch(en)
        if m:
            return te(m)
    return None


def words(items):
    """Gives every text its Telugu where the table or a rule has it. Called before the entries are compared (a topic and a view may become one line of the history) and again at the end."""
    known = {indian(en): te for en, te in table("texts_te.tsv")}
    for e in items:
        for _, t in texts(e):
            if not t.get("te"):
                te = telugu(t["en"], known)
                if te:
                    t["te"] = te


def finish(items):
    """The last step before writing."""
    words(items)
    for e in items:
        for _, t in texts(e):
            for k in ("en", "te"):
                if t.get(k):
                    t[k] = indian(t[k])
        for f in e.get("facts") or []:
            if f.get("method"):
                f["method"] = indian(f["method"])
    left = Counter(p for e in items for p, t in texts(e) if not t.get("te"))
    print("texts without Telugu:", sum(left.values()), dict(left), "| in important projects:", sum(not t.get("te") for e in items if e.get("flag") for p, t in texts(e) if p != "pin"))


if __name__ == "__main__":
    import rules
    out = HERE.parents[1] / "out/projects"
    items = [json.loads((out / "item" / (r["id"][2:] + ".json")).read_text("utf-8")) for r in json.loads((out / "index.json").read_text("utf-8"))]
    fresh = [e for e in items if not e["name"].get("te")]
    left = apply(items)
    assert all(rules.ok(e["name"].get("te", "")) for e in items) and not any("  " in e["name"].get("te", "") for e in items)
    print(len(items), "projects,", len(fresh), "had no Telugu name,", len(left), "stay without:")
    for e in left:
        print("  ", e["id"], "|", e["name"]["en"])
    done = [e for e in fresh if e["name"].get("te")]
    for e in random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 1).sample(done, min(40, len(done))):
        print(e["name"]["en"], "|", e["name"]["te"])
