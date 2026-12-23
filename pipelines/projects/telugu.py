"""Telugu names for projects that have none.   build.py calls apply(items) before writing; python pipelines/projects/telugu.py [seed] shows a sample.

1. data/telugu_names.tsv (id, te, en): central, state and road entries, written one by one. If the English title has changed since, the Telugu one is not used.
2. data/telugu_list.tsv (en, te): titles of the state's list that describe the thing itself.
3. All others of the state's list: the company name stays in Latin letters, and the department of the state that lists it gives the field of business.
   Nothing is concluded from the name of a company.
"""
import json, random, re, sys
from pathlib import Path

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
