"""Telugu of the method texts of out/stats: {English: Telugu}, written to out/stats/methods.json.

    python -m pipelines.stats.methods            writes the file; a method of out/stats without Telugu is named and ends with an error

`method` stays one English sentence in every figure (CONTRACT.md); an app that shows Telugu looks the sentence up here and shows nothing if it is missing.
Run it after a new method text; the English must be letter for letter the same.
"""
import json, sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "out/stats"
MID = "మండలానికి దానిలోని గ్రామాల విలువల్లో మధ్య విలువ, పట్టణానికి దాని మధ్య ఉన్న చోటు."
LONGER = "రోడ్డు మీద దూరం ఇంకా ఎక్కువ ఉంటుంది."
CENSUS = "ఈ లెక్కను నేటి సరిహద్దుల్లోని 2011 జనాభాతో భాగించి 10,000తో గుణించాం. అన్ని మండలాలకూ ఇంతకంటే కొత్త జనాభా లెక్క లేదు."
SEASON, BOOKS = "రెండూ సీజన్ అండ్ క్రాప్ రిపోర్ట్ 2024-25 నుంచి.", "రెండూ జిల్లా హ్యాండ్‌బుక్‌లు 2024 నుంచి. జిల్లా విలువ దాని మండలాల మొత్తం."
CARS = "OpenStreetMap రోడ్ల మీద, ట్రాఫిక్ జామ్‌లు లేకుండా, మామూలు వేగంతో కారులో పట్టే సమయం (సందుల్లో గంటకు 16 కి.మీ., ప్రధాన రోడ్లపై 40, జాతీయ రహదారులపై 56)."

TE = {
    "Share worked out from the counts of the same source.": "ఒకే ఆధారంలోని లెక్కల నుంచి మేము లెక్కించిన వాటా.",
    "Count of 2023-24 divided by the population of Census 2011 in today's borders, times 10,000. There is no newer count of people for every mandal.": "2023-24 లెక్క. " + CENSUS,
    "Count of 31 March 2024 divided by the population of Census 2011 in today's borders, times 10,000. There is no newer count of people for every mandal.": "31 మార్చి 2024 నాటి లెక్క. " + CENSUS,
    "Sum of the village figures of Census 2011, grouped by today's borders.": "2011 జనాభా లెక్కల్లోని గ్రామాల సంఖ్యలను నేటి సరిహద్దుల ప్రకారం కూడాం.",
    "Forest area divided by the geographical area, both from the land-use table.": "అటవీ విస్తీర్ణాన్ని మొత్తం భౌగోళిక విస్తీర్ణంతో భాగించాం; రెండూ భూ వినియోగ పట్టిక నుంచి.",
    "Net area sown divided by the geographical area, both from the land-use table.": "నికర సాగు విస్తీర్ణాన్ని మొత్తం భౌగోళిక విస్తీర్ణంతో భాగించాం; రెండూ భూ వినియోగ పట్టిక నుంచి.",
    "Net irrigated area divided by the net area sown, from two tables of the same book.": "సాగునీరు ఉన్న నికర విస్తీర్ణాన్ని నికర సాగు విస్తీర్ణంతో భాగించాం; ఇవి ఒకే పుస్తకంలోని రెండు పట్టికల నుంచి.",
    "WorldPop 2026 cells of 100 m, scaled so that each district equals the projection of the state, summed over the mandal outline.": "WorldPop 2026 మ్యాప్‌లోని 100 మీ. గళ్ల జనాభాను, ప్రతి జిల్లా మొత్తం రాష్ట్ర ప్రభుత్వ అంచనాతో సరిపోయేలా సవరించి, మండల సరిహద్దు లోపల కూడాం.",
    "Actual rain of the year divided by the normal rain printed beside it, minus 100 per cent.": "ఏడాదిలో కురిసిన వర్షాన్ని, పక్కనే ముద్రించిన సాధారణ వర్షంతో భాగించి, 100 శాతం తీసివేశాం.",
    "Primary, upper primary and high schools, printed in three tables of the District Handbook 2024, added together.": "జిల్లా హ్యాండ్‌బుక్ 2024లోని మూడు పట్టికల్లో ఉన్న ప్రాథమిక, ప్రాథమికోన్నత, ఉన్నత పాఠశాలలను కలిపి కూడాం.",
    "The figures of all mandals of today's district, printed in the District Handbooks 2024, added together.": "జిల్లా హ్యాండ్‌బుక్‌లు 2024లో ఉన్న, నేటి జిల్లాలోని అన్ని మండలాల సంఖ్యలను కూడాం.",
    "Projected population of 1 July 2036 divided by that of 1 July 2026, minus 100 per cent.": "1 జూలై 2036 కోసం వేసిన జనాభా అంచనాను 1 జూలై 2026 అంచనాతో భాగించి, 100 శాతం తీసివేశాం.",
    "Population divided by the area printed in the same table.": "జనాభాను అదే పట్టికలోని విస్తీర్ణంతో భాగించాం.",
    "Projected population divided by the geographical area of the land-use table 2023-24.": "జనాభా అంచనాను 2023-24 భూ వినియోగ పట్టికలోని భౌగోళిక విస్తీర్ణంతో భాగించాం.",
    "Change of the GDDP at constant prices of 2011-12 between the two years of the report.": "నివేదికలోని రెండు సంవత్సరాల మధ్య, 2011-12 స్థిర ధరల్లో GDDP మార్పు.",
    "Projected population divided by the area: for a district the area inside the outline of our map, for the state that of the land-use table 2023-24.": "జనాభా అంచనాను విస్తీర్ణంతో భాగించాం: జిల్లాకు మా మ్యాప్‌లోని సరిహద్దు లోపలి విస్తీర్ణం, రాష్ట్రానికి 2023-24 భూ వినియోగ పట్టికలోని విస్తీర్ణం.",
    "Projected population divided by the area inside the outline of our map.": "జనాభా అంచనాను మా మ్యాప్‌లోని సరిహద్దు లోపలి విస్తీర్ణంతో భాగించాం.",
    "Length of national, state and Panchayat Raj roads divided by the area inside the outline of our map.": "జాతీయ, రాష్ట్ర, పంచాయతీరాజ్ రోడ్ల పొడవును మా మ్యాప్‌లోని సరిహద్దు లోపలి విస్తీర్ణంతో భాగించాం.",
    "Length of national, state and Panchayat Raj roads divided by the geographical area.": "జాతీయ, రాష్ట్ర, పంచాయతీరాజ్ రోడ్ల పొడవును భౌగోళిక విస్తీర్ణంతో భాగించాం.",
    "GHS-POP R2023A cells of 100 m, summed over today's borders; every fifth year. A model: it can differ from the census.": "GHS-POP R2023A మ్యాప్‌లోని 100 మీ. గళ్లను నేటి సరిహద్దుల లోపల కూడాం; ప్రతి ఐదో సంవత్సరానికి. ఇది కంప్యూటర్ మోడల్ అంచనా; జనాభా లెక్కలతో తేడా ఉండవచ్చు.",
    "Straight line from the middle of the village to the nearest railway station or halt in OpenStreetMap. The way by road is longer.": "గ్రామం మధ్య నుంచి OpenStreetMapలోని దగ్గరి రైల్వే స్టేషన్ లేదా హాల్ట్‌కు నేరుగా కొలిచిన దూరం. " + LONGER,
    "Straight line from the middle of the village to the nearest road with a national highway number in OpenStreetMap.": "గ్రామం మధ్య నుంచి, OpenStreetMapలో జాతీయ రహదారి నంబర్ ఉన్న దగ్గరి రోడ్డుకు నేరుగా కొలిచిన దూరం.",
    "Mandals: as printed in the District Handbooks 2024; districts: our sum of the mandals.": "మండలాలు: జిల్లా హ్యాండ్‌బుక్‌లు 2024లో ఉన్నట్లే; జిల్లాలు: మండలాల సంఖ్యలను మేము కూడిన మొత్తం.",
    "Time by car on the roads of OpenStreetMap at usual speeds (16 km/h in lanes, 40 on main roads, 56 on highways), without traffic jams. For a mandal the middle value of its villages, for a town its centre.": CARS + " " + MID,
    "Time by car on the roads of OpenStreetMap at usual speeds (16 km/h in lanes, 40 on main roads, 56 on highways), without traffic jams. For a mandal the middle value of its villages.": CARS + " మండలానికి దానిలోని గ్రామాల విలువల్లో మధ్య విలువ.",
    "A satellite measures on clear, moonless nights how bright the ground is; we take the middle value of four dry-season months, take off the faint glow of the sky, and average over the whole area. One instrument for all years: VIIRS on Suomi NPP.": "మబ్బులు, వెన్నెల లేని రాత్రుల్లో నేల ఎంత వెలుతురుగా ఉందో ఉపగ్రహం కొలుస్తుంది. వానలు లేని నాలుగు నెలల మధ్య విలువ తీసుకుని, ఆకాశపు మసక వెలుతురును తీసివేసి, మొత్తం ప్రాంతానికి సగటు కట్టాం. అన్ని సంవత్సరాలకూ ఒకే పరికరం: Suomi NPP ఉపగ్రహంలోని VIIRS.",
    "Height of the ground (with houses and trees) from satellite radar. For a mandal the middle value of its villages, for a town its centre.": "ఉపగ్రహ రాడార్ కొలిచిన నేల ఎత్తు (ఇళ్లు, చెట్లతో కలిపి). " + MID,
    "Out of 100 villages of the mandal, how many lie higher than 600 metres above the sea.": "మండలంలోని ప్రతి 100 గ్రామాల్లో ఎన్ని సముద్ర మట్టం నుంచి 600 మీటర్ల కంటే ఎత్తులో ఉన్నాయి.",
    "Straight line to the nearest point of the sea coast. For a mandal the middle value of its villages, for a town its centre. The way by road is longer.": "సముద్ర తీరంలో అన్నిటికంటే దగ్గరి చోటికి నేరుగా కొలిచిన దూరం. " + MID + " " + LONGER,
    "Straight line to the nearest airport with regular passenger flights. For a mandal the middle value of its villages, for a town its centre. The way by road is longer.": "క్రమం తప్పకుండా ప్రయాణికుల విమానాలు నడిచే దగ్గరి విమానాశ్రయానికి నేరుగా కొలిచిన దూరం. " + MID + " " + LONGER,
    "Straight line to the nearest road with a national highway number. For a mandal the middle value of its villages, for a town its centre.": "జాతీయ రహదారి నంబర్ ఉన్న దగ్గరి రోడ్డుకు నేరుగా కొలిచిన దూరం. " + MID,
    "Straight line to the nearest railway station or halt. For a mandal the middle value of its villages, for a town its centre. The way by road is longer.": "దగ్గరి రైల్వే స్టేషన్ లేదా హాల్ట్‌కు నేరుగా కొలిచిన దూరం. " + MID + " " + LONGER,
    "Average of the highest temperature of each day in the hottest month, 1981 to 2010, from a climate map with cells of 1 km. For a mandal the middle value of its villages, for a town its centre. Single days are hotter.": "1981 నుంచి 2010 వరకు, అత్యంత వేడి నెలలో ప్రతి రోజు గరిష్ఠ ఉష్ణోగ్రతల సగటు; 1 కి.మీ. గళ్ల వాతావరణ మ్యాప్ నుంచి. " + MID + " కొన్ని రోజులు ఇంకా వేడిగా ఉంటాయి.",
    "Average rain of a year, 1981 to 2010, from a climate map with cells of 1 km, rounded to 10 mm. For a mandal the middle value of its villages, for a town its centre.": "1981 నుంచి 2010 వరకు, ఏడాది వర్షపాతం సగటు; 1 కి.మీ. గళ్ల వాతావరణ మ్యాప్ నుంచి, దగ్గరి 10 మి.మీ.కు సవరించినది. " + MID,
    "Out of 100 people counted in 2011, how many were 0 to 6 years old. They are about 15 to 22 years old at the end of 2026; people who moved since then are not counted.": "2011లో లెక్కించిన ప్రతి 100 మందిలో 0 నుంచి 6 ఏళ్ల వయసువారు ఎంత మంది. 2026 చివరికి వారికి సుమారు 15 నుంచి 22 ఏళ్లు ఉంటాయి; ఆ తర్వాత వచ్చినవారు, వెళ్లినవారు ఈ లెక్కలో లేరు.",
    "Amounts of the entries shown here from the state's list in the district added up.": "రాష్ట్ర ప్రభుత్వ జాబితా నుంచి ఇక్కడ చూపిన, ఈ జిల్లాలోని ప్రాజెక్టుల మొత్తాలను కూడాం.",
    "Promised jobs of the entries shown here from the state's list in the district added up.": "రాష్ట్ర ప్రభుత్వ జాబితా నుంచి ఇక్కడ చూపిన, ఈ జిల్లాలోని ప్రాజెక్టులు ఇస్తామన్న ఉద్యోగాలను కూడాం.",
    "Announced amounts of the state's list in the district divided by the state's population projection of 1 October 2025.": "జిల్లాలో రాష్ట్ర ప్రభుత్వ జాబితా ప్రకటించిన మొత్తాలను, 1 అక్టోబర్ 2025 కోసం రాష్ట్ర ప్రభుత్వం వేసిన జనాభా అంచనాతో భాగించాం.",
    "Present cost of the ongoing projects of the central report in the district added up.": "కేంద్ర నివేదికలో ఉన్న, ఈ జిల్లాలో కొనసాగుతున్న ప్రాజెక్టుల ప్రస్తుత అంచనా వ్యయాన్ని కూడాం.",
    "Money spent on the ongoing projects of the central report in the district added up.": "కేంద్ర నివేదికలో ఉన్న, ఈ జిల్లాలో కొనసాగుతున్న ప్రాజెక్టులకు ఖర్చు చేసిన డబ్బును కూడాం.",
    "Kharif and rabi area of the Season and Crop Report 2024-25 added together, because the printed total of the districts is a misprint.": "సీజన్ అండ్ క్రాప్ రిపోర్ట్ 2024-25లోని ఖరీఫ్, రబీ విస్తీర్ణాలను మేము కూడాం; ఎందుకంటే అందులో ముద్రించిన జిల్లాల మొత్తం అచ్చు తప్పు.",
    "Area under fish and prawn culture divided by the geographical area, both from the land-use table of the Season and Crop Report 2024-25.": "చేపలు, రొయ్యల సాగు విస్తీర్ణాన్ని భౌగోళిక విస్తీర్ణంతో భాగించాం; రెండూ సీజన్ అండ్ క్రాప్ రిపోర్ట్ 2024-25లోని భూ వినియోగ పట్టిక నుంచి.",
    "We added up the ground area of all buildings that a computer found in satellite pictures of 2023.": "2023 ఉపగ్రహ చిత్రాల్లో కంప్యూటర్ గుర్తించిన భవనాలన్నీ నేలపై ఆక్రమించిన విస్తీర్ణాన్ని కూడాం.",
    "We took half of the area of all roofs (our assumption) and counted 12 square metres for each kilowatt.": "పైకప్పులన్నిటి విస్తీర్ణంలో సగం తీసుకుని (ఇది మేము అనుకున్నది), ఒక్కో కిలోవాట్‌కు 12 చదరపు మీటర్లు లెక్కించాం.",
    "The kilowatts of all roofs (half of the roof area, 12 square metres each) times the units that 1 kW gives there in an average year.": "పైకప్పులన్నిటి కిలోవాట్లను (పైకప్పు విస్తీర్ణంలో సగం, ఒక్కోదానికి 12 చదరపు మీటర్లు), అక్కడ సగటు ఏడాదిలో 1 kW ఇచ్చే యూనిట్లతో గుణించాం.",
    "All roofs found in satellite pictures of 2023 were counted, sheds and shops too.": "2023 ఉపగ్రహ చిత్రాల్లో కనిపించిన పైకప్పులన్నీ లెక్కించాం; షెడ్లు, షాపులు కూడా ఇందులో ఉన్నాయి.",
    "Buildings first seen in pictures after 2016, for every 100 buildings already seen in 2016. Buildings without a clear year are counted as old, so the true growth may be a little larger. Demolished buildings are missing.": "2016లో అప్పటికే కనిపించిన ప్రతి 100 భవనాలకు, 2016 తర్వాతి చిత్రాల్లో మొదటిసారి కనిపించిన భవనాలు ఎన్ని. ఏ సంవత్సరానివో స్పష్టంగా తెలియని భవనాలను పాతవిగా లెక్కించాం; కాబట్టి అసలు పెరుగుదల కొంచెం ఎక్కువ ఉండవచ్చు. కూల్చిన భవనాలు ఇందులో లేవు.",
}
for en, te in (("Paddy", "వరి"), ("Groundnut", "వేరుశనగ"), ("Cotton", "పత్తి"), ("Chilli", "మిర్చి"), ("Maize", "మొక్కజొన్న"), ("Mango", "మామిడి")):
    share = f"{te} విస్తీర్ణాన్ని మొత్తం పంటల విస్తీర్ణంతో భాగించాం; "
    TE[f"{en} area divided by the total cropped area, both from the Season and Crop Report 2024-25."] = share + SEASON
    TE[f"{en} area divided by the total cropped area, both from the District Handbooks 2024. A district is the sum of its mandals."] = share + BOOKS


def methods(x, found):
    if isinstance(x, dict):
        for k, v in x.items():
            if k == "method" and isinstance(v, str) and v: found.add(v)
            else: methods(v, found)
    elif isinstance(x, list):
        for v in x: methods(v, found)
    return found


if __name__ == "__main__":
    found = set()
    way = json.loads((OUT.parent / "reach/index.json").read_text("utf-8"))["method"]        # has both languages in its own file
    TE[way["en"]] = way["te"]
    for p in OUT.rglob("*.json"):
        if p.name != "methods.json": methods(json.loads(p.read_text("utf-8")), found)
    (OUT / "methods.json").write_text(json.dumps({k: v for k, v in TE.items() if k in found}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    missing = sorted(found - set(TE))
    print(len(found), "methods,", len(missing), "without Telugu"); print("\n".join(missing))
    sys.exit(bool(missing))
