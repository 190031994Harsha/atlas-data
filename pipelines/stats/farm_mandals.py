"""Crop area by mandal 2023-24 from the District Handbooks 2024, with the reader and the sum check of handbook.py.

python farm_mandals.py PARTS_FOLDER OUT.json      PARTS_FOLDER comes from farm_tables.py. OUT.json stays on the building machine.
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
