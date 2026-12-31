"""Crop area by mandal 2023-24 from the District Handbooks 2024, with the reader and the sum check of handbook.py.

python farm_mandals.py PARTS_FOLDER OUT.json [FOLDER_WITH_PDFS]      PARTS_FOLDER comes from farm_tables.py. OUT.json stays on the building machine.
"""
import json, sys
from pathlib import Path
import handbook

T = r"principalcrop|principlecrop"
# Kakinada prints the word "paddy" as "p" plus a picture; farm.py compares every sum with the abstract, so a wrong guess would be seen
CROPS = {"paddy": r"^(paddy|rice).*total$|^ptotal$", "maize": r"^maize.*total$", "groundnut": r"^groundnut.*total$", "cotton": r"^(total)?cotton.*total$", "chilli": r"^chill.*total$"}
handbook.SPECS = [s for s in handbook.SPECS if s[0] == "hb_pop2011"] + [("land_cropped", "5.2", r"landutili", r"totalcropped|grossareasown", r"%|percent", "sum"),
    ("land_net", "5.2", r"landutili", r"^netareasown|^netsown", r"%|percent", "sum"),
    ("gross_54", "5.4", T, r"grossareasown.*total$", r"net", "sum"), ("net_54", "5.4", T, r"^netarea.*total$", r"gross", "sum")] + [(k, "5.4", T, h, r"irrigated", "sum") for k, h in CROPS.items()]

# the volume of Srikakulam has its titles as pictures: page -> title, read in the list of contents
TITLES = {"Srikakulam": {48: "Rural and urban population", 92: "Land utilisation", 94: "Principal crops", 95: "Principal crops", 100: "Principal crops", 103: "Principal crops", 109: "Principal crops"}}
plain = handbook.load


def load(src):
    vols = plain(src)
    for vol, pages in TITLES.items():
        for r in vols[vol]:
            if r["page"] in pages:
                r["heads"] = [(0, "", pages[r["page"]])]
    return vols


handbook.load = load

if __name__ == "__main__":
    parts, out = map(Path, sys.argv[1:3])
    units = json.loads((Path(__file__).resolve().parents[2] / "out/units/mandals.json").read_text("utf-8"))["units"]
    names = out.with_name("subs.json")
    names.write_text(json.dumps({"subs": {u["id"][2:]: {"name": u["name"]["en"], "d": u["parent"][2:]} for u in units}}))
    handbook.main(parts, names, out)
    if len(sys.argv) > 3:  # tables the ruled-table reader cannot name, and the scanned volume of Prakasam
        import farm_lines, scan_grid
        subs = json.loads(names.read_text())["subs"]; result = json.loads(out.read_text())
        for vol, got in farm_lines.fixed(sys.argv[3], subs).items():
            result.setdefault(vol, {}).update(got)
        who = farm_lines.names("Prakasam", subs); own = {"Ongoie": "Ongole"}; got = {}
        cell = lambda c: who(own.get(c, c))  # noqa: E731
        for key, (page, j) in {"paddy": (94, 2), "maize": (94, 11), "chilli": (97, 5), "cotton": (98, 8), "groundnut": (98, 11), "food": (98, 5), "other": (101, 2), "gross_54": (101, 5), "net_54": (101, 8)}.items():
            _, vals, total, bad = scan_grid.column(sys.argv[3], out.parent, page, j, cell)
            ok = not bad and total is not None and abs(sum(vals.values()) - total) <= 1
            print(f"scan Prakasam {key}: page {page}, {len(vals)} mandals, sum {sum(vals.values()):.0f}, printed {total}: {'ok' if ok else f'NOT USED {bad}'}")
            if ok:
                got[key] = {"pages": [page], "total": total, "mandals": {m: v for m, v in vals.items() if m[:5] != "city:"}, "city": {f"{m}|{m[5:]}": v for m, v in vals.items() if m[:5] == "city:"}, "whole": True}
        f, o, g = ({**got[k]["mandals"], **got[k]["city"]} for k in ("food", "other", "gross_54"))
        off = [m for m in g if abs(f[m] + o[m] - g[m]) > 1]; print(f"scan Prakasam: food + other crops = gross area in {len(g) - len(off)} of {len(g)} mandals", off)
        got["hb_pop2011"] = {"mandals": dict.fromkeys(got["gross_54"]["mandals"], 0)}  # only the list of mandals of the book
        result["Prakasam"] = {k: v for k, v in got.items() if k not in ("food", "other")}
        out.write_text(json.dumps(result))
