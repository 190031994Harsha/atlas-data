"""Read annexures 2, 3, 4 and 6 of the district income report (28 districts) and check every sum.

python income.py REPORT.txt OUT.json      REPORT.txt = `pdftotext -layout` of the report
Every table is a list of 28 numbered rows with 8 (or 4) figures plus the state row. The state row must equal the sum of the
districts (rounding: at most 1 per row, 14 in all); a table that fails is not written.
"""
import json, re, sys

DISTRICTS = ["Srikakulam", "Vizianagaram", "Parvathipuram Manyam", "Alluri Sitharama Raju", "Polavaram", "Visakhapatnam",
             "Anakapalli", "Kakinada", "Dr. B.R. Ambedkar Konaseema", "East Godavari", "West Godavari", "Eluru", "Krishna", "NTR",
             "Guntur", "Bapatla", "Palnadu", "Markapuram", "Prakasam", "Sri Potti Sriramulu Nellore", "Kurnool", "Nandyal",
             "Ananthapuramu", "Sri Sathya Sai", "YSR Kadapa", "Annamayya", "Chittoor", "Tirupati"]
YEARS = ["2022-23", "2023-24", "2024-25", "2025-26"]
TABLES = {  # title in the report -> key
    "agriculture": "gva_crops_field", "horticulture": "gva_horticulture", "live stock": "gva_livestock",
    "forestry & logging": "gva_forestry", "fishing &": "gva_fishing", "agriculture & allied": "gva_agriculture",
    "mining & quarrying": "gva_mining", "manufacturing": "gva_manufacturing", "electricity , gas, water supply": "gva_utilities",
    "construction": "gva_construction", "industry": "gva_industry", "trade, hotels & restaurants": "gva_trade",
    "communications": "gva_communications", "banking & insurance": "gva_banking", "public administration": "gva_public_admin",
    "other services": "gva_other_services", "services": "gva_services", "gva": "gva_total", "gddp": "gddp",
    "per capita income on nddp": "income_per_person"}


def main(src, out):
    lines = open(src, encoding="utf-8").read().splitlines()
    starts = [(i, m.group(1).strip().lower()) for i, l in enumerate(lines[3700:], 3700)
              if (m := re.match(r"\s*Sector ?: ?(.*?)(?:\s{3,}|\s*\(|$)", l))]
    pop = next(i for i, l in enumerate(lines[4900:], 4900) if "Projected Population" in l)
    starts.append((pop, "population"))
    result, report = {}, []
    for n, (i, title) in enumerate(starts):
        key = "population_projected" if title == "population" else TABLES.get(title)
        if not key:
            report.append(f"skip  {title}")
            continue
        end = starts[n + 1][0] if n + 1 < len(starts) else len(lines)
        rows, state, width = [], None, 4 if title == "population" else 8
        for l in lines[i + 1:end]:
            tail = re.search(r"((?:\s+-?\d[\d,]*(?:\.\d+)?){%d})\s*$" % width, l)
            if not tail:
                continue
            nums = [float(x.replace(",", "")) for x in tail.group(1).split()]
            if re.search(r"andhra pradesh", l, re.I):
                state = nums
                break
            rows.append(nums)
        ok = len(rows) == 28 and state is not None
        diff = [round(sum(r[c] for r in rows) - state[c], 1) for c in range(width)] if ok else None
        if ok and key != "income_per_person":
            ok = max(map(abs, diff)) <= 14
        report.append(f"{'ok   ' if ok else 'FAIL '} {key}: {len(rows)} rows, sum minus state {diff if key != 'income_per_person' else 'n/a'}")
        if ok:
            result[key] = {"districts": {d: r for d, r in zip(DISTRICTS, rows)}, "state": state, "sum_minus_state": diff}
    # second check: income per person times population = net product, must stay near the gross product
    p, y, g = result["population_projected"], result["income_per_person"], result["gddp"]
    for d in DISTRICTS:
        for c in range(4):
            ratio = y["districts"][d][c] * p["districts"][d][c] / 1e4 / g["districts"][d][c]
            assert 0.8 < ratio < 1.0, (d, c, ratio)
    json.dump({"years": YEARS, "tables": result}, open(out, "w"), indent=0)
    print("\n".join(report))


main(*sys.argv[1:3])
