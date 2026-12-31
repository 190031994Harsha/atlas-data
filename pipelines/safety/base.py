"""Emergency numbers and advice. Every number and every line was read on an opened official page; the sentences are in advice_proof.json.

    PYTHONPATH=. python pipelines/safety/base.py        writes out/safety/base.json and pipelines/safety/advice_proof.json
"""
import json
from pipelines.safety.common import ROOT

DAY = "2026-12-23"          # the day on which the pages were opened
SRI = ("src:imd-dos-hazards", "https://mausam.imd.gov.in/srinagar/img/dos_donts.pdf")
CHE = ("src:imd-dos-cyclone", "https://mausam.imd.gov.in/chennai/mcdata/dos&donts.pdf")
NIDM = ("src:nidm-dos", "https://www.nidm.mha.gov.in/PDF/IEC/Dosnewnidm.pdf")
PIB_W = ("src:pib-helplines-2026", "https://www.pib.gov.in/PressReleasePage.aspx?PRID=2296048")
PIB_H = ("src:pib-nhai-1033", "https://www.pib.gov.in/PressReleasePage.aspx?PRID=2310140")
TIR = ("src:tirupati-helpline", "https://tirupati.ap.gov.in/helpline/")
PRA = "https://prakasam.ap.gov.in/helpline/"      # opened 2026-12-23: "Crime Against Women and Children : 1091 / 112"; the Tirupati page: "Women Helpline / 1091"
APS = ("src:apsdma-gis", "https://apsdmagis.ap.gov.in/weather-watch/portal-home.html")

NUMBERS = [
    ("112", "Emergency, all India", "అత్యవసర సహాయం, దేశమంతా", "The single emergency number", "అత్యవసరాలకు ఒకే నంబర్", "first", PIB_W),
    ("108", "Ambulance", "అంబులెన్స్", "Medical help", "వైద్య సహాయం", "first", TIR),
    ("1033", "National highway helpline", "జాతీయ రహదారి హెల్ప్‌లైన్", "Day and night, on national highways", "పగలూ రాత్రీ, జాతీయ రహదారులపై", "first", PIB_H),
    ("101", "Fire service", "అగ్నిమాపక సేవ", "", "", "more", TIR),
    ("181", "Women's helpline", "మహిళల హెల్ప్‌లైన్", "Free, 24 hours", "ఉచితం, 24 గంటలూ", "more", PIB_W),
    ("1098", "Child helpline", "పిల్లల హెల్ప్‌లైన్", "", "", "more", TIR),
    ("1070", "State disaster helpline", "రాష్ట్ర విపత్తుల హెల్ప్‌లైన్", "State Disaster Management Authority, 24 hours", "రాష్ట్ర విపత్తుల నిర్వహణ సంస్థ, 24 గంటలూ", "more", APS),
    ("18004250101", "State disaster helpline, toll-free", "రాష్ట్ర విపత్తుల హెల్ప్‌లైన్, టోల్ ఫ్రీ", "State Disaster Management Authority, 24 hours", "రాష్ట్ర విపత్తుల నిర్వహణ సంస్థ, 24 గంటలూ", "more", APS),
]
S, C, N = SRI, CHE, NIDM
# Where official pages disagree, both stand on the screen. Number: note in both languages, further pages.
OTHER_NUMBER = {"181": ("The pages of Tirupati and Prakasam districts name 1091.", "తిరుపతి, ప్రకాశం జిల్లాల పేజీల్లో 1091 అని ఉంది.", [TIR, (None, PRA)])}
# (topic, line): what the other page says in our words, its sentence (the last word is cut off in the text of the PDF), page.
OTHER_LINE = {("lightning", 6): (
    "Do not touch the person if they are very wet or lie in water: a current could reach you. The same page also says that a person who was struck carries no electricity.",
    "ఆ వ్యక్తి బాగా తడిసి ఉంటే లేదా నీటిలో ఉంటే తాకకండి; మీకు కరెంటు తగలవచ్చు. పిడుగు తగిలిన వ్యక్తి శరీరంలో కరెంటు ఉండదని కూడా అదే పేజీ చెబుతోంది.",
    "Do not touch someone who has been struck by lightning if he or she is very wet or in water: you could be electrocuted because the electrical discharge is still within his or her [...] / Remember, person struck with lightning carry NO electrical [...]", NIDM)}
# id, title en, te, main page, lines: (en, te, sentences of the page, page)
ADVICE = [
 ("cyclone", "Cyclone", "తుఫాను", C, [
  ("Listen to the official weather warnings on the radio. Do not believe rumours.", "రేడియోలో అధికారిక వాతావరణ హెచ్చరికలు వినండి. పుకార్లు నమ్మకండి.",
   "Keep your radio on and listen to latest weather warnings and advisories from the nearest AIR station. / Avoid being misled by rumours.", C),
  ("Leave low beaches and other places that high tides or storm waves can reach. Go early, before the way to high ground is flooded.", "పల్లపు బీచ్‌ల నుంచి, సముద్రం బాగా పోటెత్తినప్పుడు నీరు లేదా తుఫాను అలలు చేరగల ఇతర చోట్ల నుంచి వెళ్లిపోండి. ఎత్తైన చోటికి వెళ్లే దారి మునిగిపోకముందే, తొందరగా బయలుదేరండి.",
   "Get away from low lying beaches or other locations which may be swept by high tides or storm waves. Leave sufficiently early before your way to high ground gets flooded.", C),
  ("If you are asked to evacuate, go at once. Stay in the shelter until those in charge say that you may return home.", "ఖాళీ చేయమని చెబితే వెంటనే వెళ్లండి. ఇంటికి తిరిగి వెళ్లవచ్చని అక్కడి బాధ్యులు చెప్పే వరకు పునరావాస కేంద్రంలోనే ఉండండి.",
   "However, please act promptly if asked to evacuate. / You should remain in shelters until informed by those in charge that you may return home.", C),
  ("Keep extra food that needs no cooking. Store extra drinking water in covered vessels.", "వండకుండా తినగల ఆహారం అదనంగా ఉంచుకోండి. మూత ఉన్న పాత్రల్లో అదనంగా తాగునీరు నిల్వ చేయండి.",
   "Get extra food, especially things which can be eaten without cooking or with very little preparation. Store extra drinking water in suitably covered vessel.", C),
  ("Even if wind and rain stop for half an hour or more, stay in a safe place. The eye of the storm may be passing; strong wind can come back from the opposite direction.", "గాలి, వాన అరగంట లేదా అంతకంటే ఎక్కువ సేపు ఆగినా సురక్షితమైన చోటే ఉండండి. తుఫాను కన్ను మీ మీదుగా వెళ్తూ ఉండవచ్చు; ఎదురు దిశ నుంచి బలమైన గాలి మళ్లీ రావచ్చు.",
   "If the centre of the 'eye' of the storm passes directly over your place, there will be a lull in the wind and rain, lasting for half an hour or more. During this period stay in safe place. ... opposite direction, frequently with even greater violence.", C),
  ("Do not touch loose or hanging wires; they may carry current. Fishermen: do not go out to sea.", "వదులుగా ఉన్న లేదా వేలాడుతున్న తీగలను తాకకండి; వాటిలో కరెంటు ఉండవచ్చు. మత్స్యకారులు సముద్రంలోకి వెళ్లవద్దు.",
   "Don't touch the loose and dangling wire from lamp post, it may have electric current. / Don't venture in the sea because of cyclonic storm and tidal waves (for fishermen).", C)]),
 ("flood", "Flood", "వరద", S, [
  ("If a sudden flood is possible, move to higher ground at once. Do not wait for instructions.", "హఠాత్తుగా వరద వచ్చే అవకాశం ఉంటే వెంటనే ఎత్తైన చోటికి వెళ్లండి. ఎవరైనా చెప్పే వరకు ఆగకండి.",
   "If there is any possibility of a flash flood, move immediately to higher ground. Do not wait for instructions to move.", S),
  ("Do not walk through moving water: even 15 cm can make you fall. Do not swim through fast-flowing water.", "పారుతున్న నీటిలో నడవకండి: 15 సెం.మీ. లోతు నీరు కూడా మిమ్మల్ని పడేయగలదు. వేగంగా పారే నీటిలో ఈదకండి.",
   "Do not walk through moving water. Six inches of moving water can make you fall. / Don't swim through fast flowing water - you may get swept away or struck by an object in the water.", S),
  ("If you have to walk in water, walk where it is not moving. Test the ground in front of you with a stick.", "నీటిలో నడవక తప్పకపోతే, నీరు పారని చోట నడవండి. ముందున్న నేల గట్టిగా ఉందో లేదో కర్రతో చూసుకోండి.",
   "If you have to walk in water, walk where the water is not moving. Use a stick to check the firmness of the ground in front of you.", S),
  ("Do not drive into flooded areas. If water rises around your car, leave it and move to higher ground, if you can do so safely.", "వరద నీరు ఉన్న చోటికి వాహనం తీసుకెళ్లకండి. మీ కారు చుట్టూ నీరు పెరుగుతుంటే, కారు వదిలి ఎత్తైన చోటికి వెళ్లండి. క్షేమంగా వెళ్లగలిగితేనే అలా చేయండి.",
   "Do not drive into flooded areas. If floodwaters rise around your car, abandon the car and move to higher ground if you can do so safely.", S),
  ("Unplug electrical appliances. Do not touch them when you are wet or standing in water.", "కరెంటు పరికరాల ప్లగ్‌లు తీసేయండి. మీరు తడిసి ఉన్నప్పుడు లేదా నీటిలో నిలబడి ఉన్నప్పుడు వాటిని తాకకండి.",
   "Disconnect electrical appliances. Do not touch electrical equipment if you are wet or standing in water.", S),
  ("Drink boiled or chlorinated water. Do not eat food that flood water has touched.", "కాచిన లేదా క్లోరిన్ కలిపిన నీరు తాగండి. వరద నీరు తగిలిన ఆహారం తినకండి.",
   "Drink chlorinated or boiled water. / Don't eat any food that has come into contact with flood water.", S)]),
 ("heat", "Heat", "ఎండ తీవ్రత", S, [
  ("Avoid going out in the sun, above all between 12 noon and 3 p.m.", "ఎండలోకి వెళ్లకుండా చూసుకోండి, ముఖ్యంగా మధ్యాహ్నం 12 నుంచి 3 గంటల మధ్య.", "Avoid going out in the sun, especially between 12.00 noon and 3.00 p.m.", S),
  ("Drink enough water, as often as possible, even if you are not thirsty.", "దాహం వేయకపోయినా వీలైనన్ని సార్లు సరిపడా నీరు తాగండి.", "Drink sufficient water and as often as possible, even if not thirsty", S),
  ("ORS, lassi, rice water, lemon water and buttermilk also help the body to regain water.", "ఓఆర్‌ఎస్, లస్సీ, గంజి, నిమ్మకాయ నీళ్లు, మజ్జిగ కూడా ఒంట్లో తగ్గిన నీటిని తిరిగి నింపడానికి సాయపడతాయి.",
   "Use ORS, homemade drinks like lassi, torani (rice water), lemon water, buttermilk, etc. which helps to re-hydrate the body.", S),
  ("Wear thin, light-coloured, loose cotton clothes. In the sun use an umbrella or a hat, and shoes or chappals.", "పల్చటి, లేత రంగు, వదులైన కాటన్ బట్టలు వేసుకోండి. ఎండలో గొడుగు లేదా టోపీ వాడండి, బూట్లు లేదా చెప్పులు వేసుకోండి.",
   "Wear lightweight, light-coloured, loose, and porous cotton clothes. Use protective goggles, umbrella/hat, shoes or chappals while going out in sun.", S),
  ("Do not leave children or pets in parked vehicles.", "ఆపి ఉంచిన వాహనాల్లో పిల్లలను గానీ పెంపుడు జంతువులను గానీ వదిలి వెళ్లకండి.", "Do not leave children or pets in parked vehicles", S),
  ("Sunstroke can be fatal. Lay the person in a cool, shady place, wipe them with a wet cloth, and take them to the nearest health centre at once.", "వడదెబ్బతో ప్రాణం పోవచ్చు. వడదెబ్బ తగిలిన వారిని చల్లని నీడలో పడుకోబెట్టండి, తడి గుడ్డతో తుడవండి, వెంటనే అన్నిటికంటే దగ్గరి ఆరోగ్య కేంద్రానికి తీసుకెళ్లండి.",
   "Lay the person in a cool place, under a shade. Wipe her/him with a wet cloth/wash the body frequently. / Take the person immediately to the nearest health centre. The patient needs immediate hospitalisation, as heat strokes could be fatal.", S)]),
 ("lightning", "Lightning", "పిడుగులు", C, [
  ("If thunder follows lightning before you have counted to 30, go indoors. Stay indoors for 30 minutes after the last thunder.", "మెరుపు కనిపించాక మీరు 30 వరకు లెక్కపెట్టేలోపే ఉరుము వినిపిస్తే భవనం లోపలికి వెళ్లండి. చివరి ఉరుము తర్వాత 30 నిమిషాలు లోపలే ఉండండి.",
   "Go indoors if, after seeing lightning, you cannot count to 30 before hearing thunder. Stay indoors for 30 minutes after hearing the last clap of thunder.", C),
  ("Do not take shelter under trees, above all not under a tree that stands alone.", "చెట్ల కింద తలదాచుకోకండి, ముఖ్యంగా ఒంటరిగా ఉన్న చెట్టు కింద.", "DO NOT take shelter under trees and particularly under isolated tree, as these conduct electricity.", C),
  ("If you are swimming or in a boat, get out of the water as quickly as possible and take shelter.", "ఈత కొడుతున్నా, పడవలో ఉన్నా వీలైనంత త్వరగా నీటి నుంచి బయటికి వచ్చి, సురక్షితమైన చోట తలదాచుకోండి.", "If boating or swimming, get out of the water as quickly as possible and take shelter.", C),
  ("If there is no shelter, squat down with your feet together, head lowered and ears covered. Do not lie flat on the ground.", "తలదాచుకునే చోటు లేకపోతే పాదాలు దగ్గరగా పెట్టి, తల వంచి, చెవులు మూసుకుని గొంతుక్కూర్చోండి. నేల మీద పడుకోకండి.",
   "If no shelter is available, immediately get into the lightning crouch: (Squat or sit in a tight ball, arms wrapped around your legs. Keep your feet together (touching), head lowered, ears covered, and eyes closed. / Do not lie flat on the ground, as this will make a bigger target.", C),
  ("At home: unplug electrical appliances well before the storm arrives. During the storm do not use them, keep away from doors and windows, do not bathe and keep away from running water.", "ఇంట్లో ఉంటే: ఉరుముల వాన వచ్చే చాలా ముందే కరెంటు పరికరాల ప్లగ్‌లు తీసేయండి. ఉరుములు, మెరుపులు ఉన్నంత సేపు వాటిని వాడకండి, తలుపులు, కిటికీలకు దూరంగా ఉండండి, స్నానం చేయకండి, పారే నీటికి దూరంగా ఉండండి.",
   "Unplug electrical/ electronic appliances / Keep away from doors, windows, porches, and concrete floors / Avoid taking a bath or a shower, wash dishes, or have any other contact with water and stay away from running water.", C),
  ("A person struck by lightning carries no electrical charge and can be touched safely. Take them to a hospital.", "పిడుగు తగిలిన వ్యక్తి ఒంట్లో కరెంటు ఉండదు; వారిని తాకినా ప్రమాదం లేదు. వారిని ఆసుపత్రికి తీసుకెళ్లండి.",
   "People struck by lightning carry no electrical charge and can be handled safely. / Take the person who is struck by lightning to a hospital.", C)]),
 ("earthquake", "Earthquake", "భూకంపం", S, [
  ("Indoors: drop to the ground, take cover under a sturdy table and hold on until the shaking stops.", "భవనం లోపల ఉంటే: వెంటనే నేల మీదికి వంగండి, గట్టి బల్ల కిందికి వెళ్లండి, కుదుపు ఆగే వరకు దాన్ని పట్టుకుని ఉండండి.",
   "DROP to the ground; take COVER by getting under a sturdy table or other piece of furniture; and HOLD ON until the shaking stops.", S),
  ("If there is no table near you, cover your face and head with your arms and crouch in an inside corner of the building.", "దగ్గరలో బల్ల లేకపోతే చేతులతో ముఖం, తల కప్పుకుని భవనం లోపలి మూలలో ముడుచుకుని కూర్చోండి.",
   "If there is no a table or desk near you, cover your face and head with your arms and crouch in an inside corner of the building.", S),
  ("Keep away from glass, windows, outside doors and walls, and anything that could fall.", "గాజు, కిటికీలు, బయటి తలుపులు, బయటి గోడలు, పడిపోయే అవకాశం ఉన్న ఏ వస్తువుకైనా దూరంగా ఉండండి.",
   "Stay away from glass, windows, outside doors and walls, and anything that could fall, (such as lighting fixtures", S),
  ("Stay inside until the shaking stops and it is safe to go out. Do not use the lift.", "కుదుపు ఆగి, బయటికి వెళ్లినా ప్రమాదం లేదనుకునే వరకు లోపలే ఉండండి. లిఫ్ట్ వాడకండి.",
   "Stay inside until the shaking stops and it is safe to go outside. / (second page) Do not exit the building during the shaking. Do not use lift.", (S, N)),
  ("Outdoors: move away from buildings, trees, street lights and utility wires. In open space, stay there until the shaking stops.", "బయట ఉంటే: భవనాలు, చెట్లు, వీధి దీపాలు, కరెంటు, టెలిఫోన్ తీగలకు దూరంగా వెళ్లండి. ఖాళీ స్థలంలో ఉంటే కుదుపు ఆగే వరకు అక్కడే ఉండండి.",
   "However, move away from buildings, trees, streetlights, and utility wires. If you are in open space, stay there until the shaking stops.", S),
  ("In a moving vehicle: stop as soon as it is safe and stay inside. Do not stop near or under buildings, trees, flyovers or utility wires.", "వాహనంలో వెళ్తుంటే: ప్రమాదం లేకుండా ఆపగలిగిన వెంటనే ఆపి, లోపలే ఉండండి. భవనాలు, చెట్లు, ఫ్లైఓవర్లు, కరెంటు, టెలిఫోన్ తీగల దగ్గర గానీ, వాటి కింద గానీ ఆపకండి.",
   "Stop as quickly as safety permits and stay in the vehicle. Avoid stopping near or under buildings, trees, overpasses, and utility wires.", S)]),
]


def main() -> None:
    numbers = []
    for tel, en, te, note, note_te, group, (src, url) in NUMBERS:
        n = {"tel": tel, "name": {"en": en, "te": te}, "group": group, "as_of": DAY, "source": src, "url": url}
        if note: n["note"] = {"en": note, "te": note_te}
        if tel in OTHER_NUMBER:
            more, more_te, pages = OTHER_NUMBER[tel]
            n["note"] = {"en": f"{note}. {more}", "te": f"{note_te}. {more_te}"}; n["also"] = [{**({"source": s} if s else {}), "url": u} for s, u in pages]
        numbers.append(n)
    advice, proof = [], []
    for i, en, te, (src, url), lines in ADVICE:
        assert len(lines) <= 6
        item = {"id": i, "title": {"en": en, "te": te}, "lines": [{"en": a, "te": b} for a, b, _, _ in lines], "source": src, "url": url, "as_of": DAY}
        for n, (a, b, sentence, page) in enumerate(lines, 1):
            pages = [page] if isinstance(page[0], str) else list(page)
            also = [{"source": p[0], "url": p[1]} for p in pages if p[1] != url]
            if also: item["also"] = also
            proof.append({"id": i, "line": n, "en": a, "te": b, "page_sentence": sentence, "url": " ".join(p[1] for p in pages)})
            if (i, n) in OTHER_LINE:
                oa, ob, o_sentence, o_page = OTHER_LINE[i, n]
                item["lines"][n - 1]["other"] = {"text": {"en": oa, "te": ob}, "source": o_page[0], "url": o_page[1]}
                proof.append({"id": i, "line": n, "other": True, "en": oa, "te": ob, "page_sentence": o_sentence, "url": o_page[1]})
        advice.append(item)
    out = ROOT / "out/safety/base.json"; out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"as_of": DAY, "numbers": numbers, "advice": advice}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    (ROOT / "pipelines/safety/advice_proof.json").write_text(json.dumps(proof, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(len(numbers), "numbers,", len(advice), "topics,", len(proof), "lines,", out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
