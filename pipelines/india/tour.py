"""The tour "India in three minutes": out/tours/india.json. Every fact stands in data/states/known.json with its source. python -m pipelines.india.tour
The list out/tours/index.json is written by pipelines/play/tours.py; this program only adds or renews its own line there."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; OUT = ROOT / "out/tours"
K = "src:in-known-"


def step(title, text, at, zoom, pitch=35, bearing=0, sources=(), spot=None, projects=False, hour=11):
    return {"title": {"en": title[0], "te": title[1]}, "text": {"en": text[0], "te": text[1]}, "view": {"at": at, "zoom": zoom, "pitch": pitch, "bearing": bearing}, "year": "now", "hour": hour,
            "layers": {"india-landmarks": True, "india-names": True, "india-projects": projects, "projects": False, "problems": False, "numbers-colours": False}, **({"spot": spot} if spot else {}), "sources": list(sources)}


STEPS = [
    step(("One country, 36 parts", "ఒక దేశం, 36 భాగాలు"), ("28 states and 8 union territories. On each stands one landmark. How many do you know before you touch them?", "28 రాష్ట్రాలు, 8 కేంద్రపాలిత ప్రాంతాలు. ఒక్కోదానిపై ఒక ప్రసిద్ధ స్థలం ఉంది. ముట్టుకోకుండానే ఎన్నిటిని గుర్తుపడతారు?"), [81.5, 20.5], 3.7, 30, 0, ["src:wikipedia-units"]),
    step(("Ladakh: ice for the spring", "లడఖ్: వసంతం కోసం మంచు"), ("A high, cold desert. In winter, villagers freeze water into tall cones, called ice stupas, to water their fields in spring.", "ఎత్తైన చల్లని ఎడారి. చలికాలంలో గ్రామస్థులు నీటిని ఎత్తైన శంకువుల్లా గడ్డకట్టిస్తారు; వాటిని ‘ఐస్ స్తూపాలు’ అంటారు. వసంతంలో ఆ నీళ్లు పొలాలకు వెళ్తాయి."), [77.4, 33.8], 6.2, 45, 15, [K + "ladakh", K + "ice-stupa"]),
    step(("The plain of the Ganga", "గంగా మైదానం"), ("The white marble Taj Mahal stands at Agra. In Kannauj, perfumers put even soil into a scent for the monsoon.", "ఆగ్రాలో తెల్ల పాలరాతి తాజ్ మహల్. కన్నౌజ్‌లో వానాకాలం కోసం చేసే అత్తరులో మట్టిని కూడా వాడతారు."), [79.6, 26.9], 6.3, 40, 10, [K + "taj-mahal", K + "kannauj"]),
    step(("The west: lions and salt", "పడమర: సింహాలు, ఉప్పు నేలలు"), ("Wild Asiatic lions live only in Gujarat today. A survey in May 2025 counted 891.", "అడవిలో ఆసియా సింహాలు ఇప్పుడు గుజరాత్‌లోనే ఉన్నాయి. 2025 మే సర్వేలో 891 సింహాలను లెక్కించారు."), [71.9, 22.3], 6.1, 40, -15, [K + "asiatic-lion", K + "rann"]),
    step(("Assam: a silk that grows brighter", "అస్సాం: మెరుపు పెరిగే పట్టు"), ("Rhinos graze beside the Brahmaputra. The golden muga silk of Assam shines more with every wash.", "బ్రహ్మపుత్ర పక్కన ఖడ్గమృగాలు మేస్తాయి. అస్సాం బంగారు రంగు ముగా పట్టు ఉతికిన ప్రతిసారీ మరింత మెరుస్తుంది."), [92.6, 26.3], 6.2, 40, 10, [K + "kaziranga", K + "muga"]),
    step(("Meghalaya: bridges that grow", "మేఘాలయ: పెరిగే వంతెనలు"), ("Mawsynram gets the highest rainfall in India. Over the streams, villagers grow bridges from the living roots of rubber fig trees.", "దేశంలో అత్యధిక వర్షం మాసిన్‌రామ్‌లో కురుస్తుంది. ఇక్కడి వాగుల మీద రబ్బరు మర్రి చెట్ల సజీవ వేర్లతో గ్రామస్థులు వంతెనలు పెంచుతారు."), [91.6, 25.7], 7.2, 45, 0, [K + "mawsynram", K + "root-bridge"]),
    step(("Odisha: a lake that breathes", "ఒడిశా: పెరిగి తగ్గే సరస్సు"), ("Chilika covers 900 to 1,165 square kilometres, depending on the season. Irrawaddy dolphins live in it.", "చిలికా సరస్సు కాలాన్ని బట్టి 900 నుంచి 1,165 చదరపు కిలోమీటర్లు ఉంటుంది. ఇందులో ఇరావడి డాల్ఫిన్లు ఉన్నాయి."), [85.5, 19.9], 7.3, 45, -10, [K + "chilika"]),
    step(("Next door", "మన పొరుగున"), ("The Ramappa Temple in Telangana has a tower of light, spongy bricks and stands on a bed of sand. Shaded hill estates in Karnataka grow about 71 percent of India's coffee.", "తెలంగాణలోని రామప్ప గుడి గోపురాన్ని స్పాంజిలా తేలికైన ఇటుకలతో కట్టారు; పునాది కింద ఇసుక ఉంది. దేశపు కాఫీలో దాదాపు 71 శాతం కర్ణాటక కొండల్లో, చెట్ల నీడలో పండుతుంది."), [78.0, 15.6], 6.0, 40, 0, [K + "ramappa", K + "coffee"]),
    step(("Kerala and Tamil Nadu", "కేరళ, తమిళనాడు"), ("Over 900 kilometres of backwaters on one side. On the other, a train that has climbed into the Nilgiri hills since 1908, on a toothed rail.", "ఒక వైపు 900 కిలోమీటర్లకు పైగా బ్యాక్‌వాటర్స్. మరో వైపు 1908 నుంచి పళ్ల పట్టా సాయంతో నీలగిరి కొండలెక్కే రైలు."), [77.6, 10.6], 6.7, 45, 0, [K + "backwaters", K + "nilgiri-rail"]),
    step(("Far out in the sea", "దూరంగా సముద్రంలో"), ("836 islands and islets, 31 of them with people. More than 13 in 100 islanders speak Telugu.", "836 దీవులు; వాటిలో 31 దీవుల్లోనే మనుషులు ఉంటారు. అండమాన్ నికోబార్‌లో నూటికి 13 మందికి పైగా తెలుగు మాట్లాడతారు."), [92.9, 11.2], 6.0, 35, 0, [K + "andaman"]),
    step(("What is being built", "ఏం కడుతున్నారు?"), ("Railways, roads, ports, dams: touch a sign and see the stage, the money and the promised date, each with its source.", "రైలు మార్గాలు, రోడ్లు, ఓడరేవులు, డ్యామ్‌లు: ఒక గుర్తును ముట్టుకోండి. పని ఏ దశలో ఉందో, ఎంత ఖర్చో, గడువు ఎప్పుడో మూలంతో సహా కనిపిస్తాయి."), [80.5, 20.5], 3.8, 30, 0, ["src:mospi-2026-10"], projects=True),
    step(("And home", "ఇక మన ఊరికి"), ("Andhra Pradesh is one of the 36, and the one this atlas knows best. Go closer: every district, mandal and village has its page.", "36లో ఆంధ్రప్రదేశ్ ఒకటి; ఈ అట్లాస్‌కు బాగా తెలిసినది ఇదే. దగ్గరకు రండి: ప్రతి జిల్లాకు, మండలానికి, ఊరికి ఒక పేజీ ఉంది."), [80.7, 15.9], 6.4, 40, 0, ["src:wikipedia-units"]),
]
TOUR = {"id": "india", "title": {"en": "India in three minutes", "te": "మూడు నిమిషాల్లో భారత్"}, "text": {"en": "From ice towers in Ladakh to islands where Telugu is spoken.", "te": "లడఖ్ మంచు స్తూపాల నుంచి తెలుగు వినిపించే దీవుల దాకా."}, "steps": STEPS}
dump = lambda p, x: p.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")), "utf-8")
dump(OUT / "india.json", TOUR)
index = json.loads((OUT / "index.json").read_text("utf-8")); line = {"id": "india", "title": TOUR["title"], "text": TOUR["text"], "steps": len(STEPS), "minutes": 3}
dump(OUT / "index.json", [x for x in index if x["id"] != "india"] + [line])
print(len(STEPS), "steps")
