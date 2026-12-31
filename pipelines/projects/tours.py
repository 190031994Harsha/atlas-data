"""Two tours and the catalogue entries.   python pipelines/projects/tours.py     Figures come from the built files, so they never differ from the cards."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "out"
item = lambda s: json.loads((ROOT / f"projects/item/{s}.json").read_text("utf-8"))  # noqa: E731
GIS, SES, MO = "src:apcrda-gis", "src:ap-ses-2024-25", "src:mospi-2026-10"


def step(at, zoom, pitch, bearing, en_t, te_t, en, te, year="now", layers=(), select=None, sources=()):
    return {"view": {"at": at, "zoom": zoom, "pitch": pitch, "bearing": bearing}, "title": {"en": en_t, "te": te_t}, "text": {"en": en, "te": te}, "year": year, "layers": {x: x in layers for x in ("projects", "projects-capital", "problems")}, **({"spot": select} if select else {}), "sources": list(sources)}


def pct(slug):
    p = item(slug)["progress"][-1]
    return p["percent"]


city = item("amaravati-government-complex")["at"]
rail = item("amaravati-railway")
ps = {f["properties"]["id"]: f["properties"] for f in json.loads((ROOT / "projects/capital/theme_cities.geojson").read_text("utf-8"))["features"]}
jobs = sum(p["jobs"] for p in ps.values())
amaravati = {"id": "amaravati", "title": {"en": "Amaravati: today and plan", "te": "అమరావతి: నేడు, ప్రణాళిక"}, "text": {"en": "Today and in the plan of the capital authority.", "te": "ఈ రోజు ఎలా ఉంది, రాజధాని సంస్థ ప్రణాళికలో ఏముంది."}, "steps": [
    step([80.53, 16.51], 11.2, 45, 0, "The capital by the river", "నది ఒడ్డున రాజధాని", "The capital area covers 217 km² on the south bank of the Krishna.", "రాజధాని ప్రాంతం కృష్ణా నది దక్షిణ తీరంలో 217 చదరపు కిలోమీటర్లలో ఉంది.", layers=["projects-capital"], sources=[GIS]),
    step(city, 13.4, 55, -20, "The government complex today", "ప్రభుత్వ సముదాయం, నేడు", "6.77 km² for assembly, courts and offices, cut into 152 plots.", "శాసనసభ, న్యాయస్థానాలు, కార్యాలయాల కోసం 6.77 చదరపు కిలోమీటర్లు. దీన్ని 152 ప్లాట్లుగా విభజించారు.", layers=["projects-capital"], select="p:amaravati-government-complex", sources=[GIS]),
    step(city, 14, 62, -20, "What the rules allow", "నిబంధనలు అనుమతించేది", "Glass blocks show the possible volume by the rules, not a design. A floor-space index of 15 allows the tallest.", "నిబంధనల ప్రకారం ఎంత వరకు కట్టవచ్చో గాజు ఆకారాలు చూపుతాయి; అవి డిజైన్ కాదు. ఎఫ్‌ఎస్‌ఐ (FSI) 15 ఉన్న చోట అన్నిటికంటే ఎత్తుగా కట్టవచ్చు.", 2035, ["projects-capital"], None, [GIS]),
    step([80.52, 16.5], 11.4, 35, 0, "Nine theme cities", "తొమ్మిది థీమ్ నగరాలు", f"The plan speaks of {jobs / 1e5:.2f} lakh jobs, most of them in the finance city ({ps['finance']['jobs'] / 1e5:.2f} lakh). These are planned numbers.", f"ప్రణాళికలో {jobs / 1e5:.2f} లక్షల ఉద్యోగాలు ఉన్నాయి; వాటిలో ఎక్కువ భాగం ఆర్థిక నగరంలో ({ps['finance']['jobs'] / 1e5:.2f} లక్షలు). ఇవి ప్రణాళికలోని సంఖ్యలు.", 2035, ["projects-capital"], "p:amaravati-capital-city", [GIS]),
    step(rail["at"], 10.6, 30, 0, "A railway on paper", "కాగితంపై రైలు మార్గం", f"57 km of new line are approved. The report of October 2026 gives {rail['progress'][-1]['percent']:g}% physical progress.", f"57 కిలోమీటర్ల కొత్త మార్గాన్ని ఆమోదించారు. 2026 అక్టోబర్ నివేదిక ప్రకారం భౌతిక పని {rail['progress'][-1]['percent']:g}%.", layers=["projects-capital"], select="p:amaravati-railway", sources=[MO]),
]}
M, K, R, J = (item(s) for s in ("machilipatnam-port", "krishnapatnam-port-phase-2", "ramayapatnam-port", "juvvaladinne-fishing-harbour"))
coast = {"id": "coast", "title": {"en": "The coast: ports, harbours, erosion", "te": "తీరం: పోర్టులు, హార్బర్లు, కోత"}, "text": {"en": "What is being built, and where the sea takes land.", "te": "ఏం కడుతున్నారు, సముద్రం ఎక్కడ నేలను తీసుకుంటోంది."}, "steps": [
    step([81.6, 16.2], 7.1, 20, -20, "A coast that moves", "మారుతున్న తీరం", "Between 1990 and 2021 the sea took land along 264 km of the coast, while 551 km gained land.", "1990 నుంచి 2021 వరకు 264 కిలోమీటర్ల తీరం కోతకు గురైంది; 551 కిలోమీటర్ల తీరంలో నేల పెరిగింది.", layers=["problems"], sources=[SES]),
    step([82.35, 17.0], 10.2, 40, -30, "Kakinada", "కాకినాడ", "57.4 km of this district's coast lost land. North of the city a new port is being built.", "ఈ జిల్లాలో 57.4 కిలోమీటర్ల తీరం కోతకు గురైంది. నగరానికి ఉత్తరాన కొత్త పోర్టు నిర్మాణంలో ఉంది.", layers=["problems", "projects"], select="x:coast-erosion-kakinada", sources=[SES]),
    step(M["at"], 12.2, 50, -30, "Machilipatnam port", "మచిలీపట్నం పోర్టు", f"Four berths under construction, {M['progress'][-1]['percent']}% in November 2024.", f"నాలుగు బెర్తులు నిర్మాణంలో ఉన్నాయి; 2024 నవంబర్ నాటికి {M['progress'][-1]['percent']}% పూర్తయింది.", layers=["projects"], select=M["id"], sources=[SES]),
    step(R["at"], 11.5, 45, -20, "Ramayapatnam port", "రామాయపట్నం పోర్టు", f"{R['progress'][-1]['percent']}% in November 2024 by the state's survey; the first phase is planned for 34 million tonnes a year.", f"రాష్ట్ర సర్వే ప్రకారం 2024 నవంబర్ నాటికి {R['progress'][-1]['percent']}% పూర్తయింది. మొదటి దశను ఏడాదికి 3.4 కోట్ల టన్నుల సరుకు కోసం ప్లాన్ చేశారు.", layers=["projects"], select=R["id"], sources=[SES]),
    step(J["at"], 12, 45, 0, "Fishing harbours", "ఫిషింగ్ హార్బర్లు", f"Juvvaladinne stood at {J['progress'][-1]['percent']}% in November 2024. The contract of March 2021 had promised 24 months.", f"జువ్వలదిన్నె హార్బర్ 2024 నవంబర్ నాటికి {J['progress'][-1]['percent']}% పూర్తయింది. 2021 మార్చి ఒప్పందంలో చెప్పిన గడువు 24 నెలలు.", layers=["projects"], select=J["id"], sources=[SES]),
    step(K["at"], 12, 50, 20, "Krishnapatnam port", "కృష్ణపట్నం పోర్టు", "11 berths at work; 37.8 million tonnes from April to November 2024.", "11 బెర్తులు పనిచేస్తున్నాయి; 2024 ఏప్రిల్ నుంచి నవంబర్ వరకు 3.78 కోట్ల టన్నుల సరుకు.", layers=["projects"], select=K["id"], sources=[SES]),
]}
(ROOT / "tours").mkdir(exist_ok=True)
dump = lambda p, x: p.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")), "utf-8")  # noqa: E731
for t in (amaravati, coast):
    dump(ROOT / "tours" / f"{t['id']}.json", t)
dump(ROOT / "tours/index.json", [{"id": t["id"], "title": t["title"], **({"text": t["text"]} if "text" in t else {})} for t in (amaravati, coast)])

ST, NH = "src:ap-projects-2026-11", "src:nhai-2026-12"
C = "Government of Andhra Pradesh; MoSPI; NHAI; positions: OpenStreetMap contributors"
files = [("projects", "json", "projects/index.json", C, [ST, MO, NH, SES, "src:osm"]), ("projects-india", "json", "projects/india.json", "MoSPI", [MO]),
         ("problems", "json", "problems/index.json", "Government of Andhra Pradesh; NHAI", [SES, NH, "src:des-abstract-2024"]), ("clearances", "json", "problems/clearances.json", "PARIVESH, ODbL mirror by publicmap", ["src:parivesh"]),
         ("tours", "json", "tours/index.json", "Bharat Atlas", [SES, GIS, MO])]
files += [(f"capital-{n}", "geojson", f"projects/capital/{n}.geojson", "Capital Region Development Authority (APCRDA)", [GIS]) for n in ("areas", "roads", "theme_cities", "plots", "allotments", "lines", "water")]
dump(ROOT / "catalog.d/projects.json", [{"id": i, "type": t, "path": f"data/{p}", "bytes": (ROOT / p).stat().st_size, "attribution": a, "sources": s, "built_at": "2026-12-23T16:00:00Z"} for i, t, p, a, s in files])
print(jobs, "jobs;", len(files), "catalogue entries")
