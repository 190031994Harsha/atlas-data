"""Names of rivers, ranges, coasts, seas, lakes, landscapes and islands of India for zoom 3.5 to 8.

    pip install shapely pyshp pmtiles mapbox-vector-tile
    python -m pipelines.india.names NATURAL_EARTH_FOLDER INDIA_PMTILES     writes out/india/names.geojson

NATURAL_EARTH_FOLDER holds the unpacked 1:10m archives `10m_rivers_lake_centerlines`, `10m_lakes` and
`10m_geography_regions_elevation_points` (public domain, https://naturalearth.s3.amazonaws.com/10m_physical/ne_<name>.zip).
Never a border or country file from there: the only border is the Survey of India outline, out/units/india.geojson.
INDIA_PMTILES is the asset india.pmtiles of the release `tiles` (three rivers that Natural Earth does not have).
Ranges, coasts, seas, landscapes and islands: gentle lines drawn by hand along the axis, for placing the text only.
Names: the table NAMES, each with the page that was read. Every line runs from west to east.
"""
from __future__ import annotations
import gzip, json, math, sys
from pathlib import Path
from shapely.geometry import LineString, Point, box, shape
from shapely.ops import linemerge, substring, unary_union
from pipelines.common.no_label import NoLabel

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "out" / "india" / "names.geojson"
FROM = {1: 3.5, 2: 4.5, 3: 5.5, 4: 6.5}
# river id: (name in Natural Earth or in the tiles, length of the pieces in km)
RIVERS = {
    "ganga": (["Ganges"], [380, 300]), "yamuna": (["Yamuna"], [300, 200]), "brahmaputra": (["Brahmaputra"], [330]),
    "godavari": (["Godävari"], [330, 250]), "krishna": (["Krishna"], [260, 240]), "kaveri": (["Cauvery"], [200, 140]),
    "narmada": (["Narmada"], [330, 260]), "tapi": (["Tapi"], [260, 170]), "mahanadi": (["Mahäna Nadï"], [230, 190]),
    "penna": (["Penner"], [220, 130]), "tungabhadra": (["Tungabhadra"], [170]), "bhima": (["Bhima"], [230]),
    "chambal": (["Chambal"], [250, 180]), "betwa": (["Betwa"], [220]), "son": (["Son"], [280]), "ghaghara": (["Ghäghara"], [220]),
    "gandak": (["Gandak"], [160]), "kosi": (["Sapt"], [110]), "sutlej": (["Sutlej"], [180, 160]), "beas": (["Beas"], [130]),
    "chenab": (["Chenab"], [170]), "jhelum": (["Jhelum"], [110]), "indus": (["Indus"], [260, 230]), "wainganga": (["Wainganga"], [180]),
    "indravati": (["Indravati"], [220]), "mahi": (["Mahi"], [160]), "brahmani": (["Brahmani"], [160]), "teesta": (["Tista"], [100]),
    "luni": (["osm:Luni"], [230]), "sabarmati": (["osm:Sabarmati"], [180]), "damodar": (["osm:Damodar"], [220])}
# only the part of a course within this box (west, south, east, north): the named river itself, no headstream and no arm of a delta
ONLY = {"kaveri": (76, 10.7, 78.9, 13), "kosi": (86, 25.6, 88, 27), "tungabhadra": (76, 15.2, 79, 17)}
LINES = {
    "himalaya": [[[76.9, 32.75], [77.9, 32.0], [78.85, 31.2], [80.0, 30.55]], [[92.3, 27.65], [93.3, 28.05], [94.4, 28.45], [95.6, 28.85]]],
    "karakoram": [[[74.6, 36.35], [75.6, 36.05], [76.6, 35.7], [77.6, 35.2]]], "ladakh-range": [[[76.3, 34.75], [77.2, 34.4], [78.1, 33.85], [78.8, 33.25]]],
    "zanskar-range": [[[75.9, 34.15], [76.7, 33.75], [77.5, 33.2], [78.2, 32.7]]], "pir-panjal": [[[74.1, 33.85], [74.9, 33.45], [75.7, 33.0], [76.6, 32.55]]],
    "shivalik": [[[75.8, 32.2], [76.5, 31.4], [77.2, 30.7], [78.1, 30.05]], [[78.1, 30.05], [78.9, 29.55], [79.8, 29.2]]],
    "aravalli": [[[73.1, 24.4], [73.9, 25.3], [74.8, 26.4], [75.9, 27.6]]], "vindhya": [[[75.2, 22.6], [76.8, 22.9], [78.4, 23.45], [80.0, 24.25]]],
    "satpura": [[[74.4, 21.65], [75.9, 21.7], [77.4, 22.1], [78.9, 22.4], [80.4, 22.45]]],
    "western-ghats": [[[73.55, 20.0], [73.65, 18.6], [73.95, 17.0], [74.35, 15.6], [74.9, 14.2]], [[75.45, 12.75], [75.95, 11.9], [76.35, 11.3]], [[76.95, 10.0], [77.15, 9.4], [77.3, 8.7]]],
    "eastern-ghats": [[[81.3, 17.5], [82.3, 18.1], [83.3, 18.95], [84.3, 19.85]], [[78.2, 11.7], [78.7, 12.6], [79.0, 13.6]]],
    "nallamala": [[[78.65, 15.1], [78.8, 15.75], [79.05, 16.35]]], "nilgiri": [[[76.4, 11.42], [76.7, 11.48], [77.0, 11.42]]], "anaimalai": [[[76.75, 10.4], [77.05, 10.33], [77.4, 10.35]]],
    "khasi-hills": [[[90.95, 25.5], [91.5, 25.58], [92.1, 25.5]]], "garo-hills": [[[89.95, 25.55], [90.4, 25.58], [90.85, 25.5]]],
    "naga-hills": [[[93.8, 25.55], [94.3, 25.95], [94.75, 26.5]]], "patkai": [[[95.1, 26.85], [95.6, 27.08], [96.1, 27.25]]], "mizo-hills": [[[92.65, 24.1], [92.75, 23.4], [92.85, 22.6]]],
    "bay-of-bengal": [[[84.0, 14.3], [85.6, 14.9], [87.2, 15.9], [88.6, 17.2]]], "arabian-sea": [[[67.0, 17.0], [68.4, 16.6], [69.8, 15.8], [71.0, 14.7]]],
    "andaman-sea": [[[93.8, 9.6], [94.3, 10.7], [94.5, 11.8], [94.6, 12.9]]], "indian-ocean": [[[75.5, 5.6], [78.0, 5.2], [80.5, 4.9], [83.0, 4.9]]],
    "lakshadweep-sea": [[[74.3, 9.6], [75.1, 8.9], [75.9, 8.0]]], "gulf-of-mannar": [[[78.3, 8.35], [78.65, 8.65], [79.05, 8.95]]],
    "palk-strait": [[[79.35, 9.9], [79.7, 10.0], [80.05, 10.15]]], "gulf-of-kutch": [[[69.0, 22.55], [69.55, 22.68], [70.15, 22.8]]],
    "gulf-of-khambhat": [[[72.25, 20.95], [72.4, 21.45], [72.5, 21.95]]],
    "konkan": [[[72.55, 18.9], [72.75, 17.8], [73.1, 16.6], [73.55, 15.4]]], "malabar": [[[74.55, 12.6], [75.1, 11.6], [75.7, 10.6], [76.05, 9.5]]],
    "coromandel": [[[80.1, 11.0], [80.1, 11.8], [80.4, 12.7], [80.55, 13.6]]], "coastal-andhra": [[[80.7, 15.35], [81.7, 15.75], [82.7, 16.55], [83.8, 17.7]]],
    "deccan": [[[75.4, 18.75], [76.6, 18.45], [77.8, 18.3], [79.0, 18.3]]], "thar": [[[70.8, 26.3], [71.5, 26.9], [72.3, 27.5], [73.1, 28.0]]],
    "gangetic-plain": [[[80.1, 27.8], [81.0, 27.1], [81.9, 26.45], [83.1, 26.0]]], "chota-nagpur": [[[83.7, 23.1], [84.6, 23.35], [85.5, 23.4], [86.3, 23.25]]],
    "malwa": [[[74.9, 23.6], [75.8, 23.85], [76.7, 24.05], [77.5, 24.35]]], "rann-of-kutch": [[[69.0, 23.95], [69.9, 24.0], [70.9, 23.95]]],
    "sundarbans": [[[88.4, 22.12], [88.65, 22.14], [88.93, 22.12]]], "kathiawar": [[[70.1, 21.85], [70.8, 22.0], [71.5, 21.95]]], "kashmir-valley": [[[74.35, 34.4], [74.75, 34.1], [75.2, 33.7]]],
    "andaman-islands": [[[92.3, 11.0], [92.35, 12.2], [92.55, 13.4]]], "nicobar-islands": [[[92.5, 9.0], [92.9, 8.1], [93.4, 7.2]]], "lakshadweep": [[[71.8, 11.7], [72.3, 10.9], [73.1, 10.2]]]}
# id, kind, rank, English, Hindi, Telugu, page read on 2026-12-31 (Q... = Wikidata item, te:... = article of the Telugu Wikipedia; Hindi there, in
# Natural Earth or in the Hindi Wikipedia; "" = at least one of the names was found on no page: "checked": false), further values.
# Heights: Wikipedia articles of the peaks, equal to Wikidata or Natural Earth.
NAMES = [
    ("ganga", "river", 1, "Ganga", "गंगा", "గంగా నది", "Q5089", {}),
    ("yamuna", "river", 2, "Yamuna", "यमुना", "యమునా నది", "Q132726", {}),
    ("brahmaputra", "river", 1, "Brahmaputra", "ब्रह्मपुत्र", "బ్రహ్మపుత్రా నది", "Q45403", {}),
    ("godavari", "river", 1, "Godavari", "गोदावरी", "గోదావరి నది", "Q191314", {}),
    ("krishna", "river", 1, "Krishna", "कृष्णा", "కృష్ణా నది", "Q193499", {}),
    ("kaveri", "river", 2, "Kaveri", "कावेरी", "కావేరి నది", "Q216239", {}),
    ("narmada", "river", 1, "Narmada", "नर्मदा", "నర్మదా నది", "Q234004", {}),
    ("tapi", "river", 2, "Tapi", "ताप्ती", "తపతీ నది", "Q707056", {}),
    ("mahanadi", "river", 2, "Mahanadi", "महानदी", "మహానది", "Q271044", {}),
    ("penna", "river", 2, "Penna", "पेन्ना", "పెన్నా నది", "Q1877489", {}),
    ("tungabhadra", "river", 3, "Tungabhadra", "तुंगभद्रा", "తుంగభద్ర", "Q949183", {}),
    ("bhima", "river", 3, "Bhima", "भीमा", "భీమా నది", "Q854999", {}),
    ("chambal", "river", 2, "Chambal", "चम्बल", "చంబల్ నది", "Q1060631", {}),
    ("betwa", "river", 3, "Betwa", "बेतवा", "బేత్వా నది", "Q1334522", {}),
    ("son", "river", 3, "Son", "सोन", "సోన్ నది", "Q1418174", {}),
    ("ghaghara", "river", 3, "Ghaghara", "घाघरा", "ఘాఘ్రా నది", "", {}),
    ("gandak", "river", 3, "Gandak", "गंडक", "గండకీ నది", "Q849494", {}),
    ("kosi", "river", 3, "Kosi", "कोसी", "కోసీ నది", "te:కోసీ నది", {}),
    ("sutlej", "river", 2, "Sutlej", "सतलुज", "సట్లెజ్ నది", "Q171675", {}),
    ("beas", "river", 4, "Beas", "ब्यास", "బియాస్ నది", "Q319590", {}),
    ("chenab", "river", 3, "Chenab", "चनाब", "చీనాబ్ నది", "Q216875", {}),
    ("jhelum", "river", 4, "Jhelum", "झेलम", "జీలం నది", "Q214874", {}),
    ("indus", "river", 2, "Indus", "सिन्धु", "సింధూ నది", "Q7348", {}),
    ("wainganga", "river", 4, "Wainganga", "वैनगंगा", "వైన్‌గంగా నది", "Q3132789", {}),
    ("indravati", "river", 3, "Indravati", "इंद्रावती", "ఇంద్రావతి నది", "Q1661830", {}),
    ("mahi", "river", 4, "Mahi", "मही", "మహీ నది", "Q542539", {}),
    ("brahmani", "river", 4, "Brahmani", "ब्राह्मणी", "బ్రాహ్మణి నది", "Q2639171", {}),
    ("teesta", "river", 4, "Teesta", "तीस्ता", "తీస్తా నది", "Q907883", {}),
    ("luni", "river", 3, "Luni", "लूणी", "లూనీ నది", "te:లూనీ నది", {}),
    ("sabarmati", "river", 3, "Sabarmati", "साबरमती", "సబర్మతి నది", "te:సబర్మతి నది", {}),
    ("damodar", "river", 3, "Damodar", "दामोदर", "దామోదర్ నది", "te:దామోదర్ నది", {}),
    ("himalaya", "range", 1, "Himalaya", "हिमालय", "హిమాలయాలు", "Q5451", {}),
    ("karakoram", "range", 2, "Karakoram", "काराकोरम", "కారకోరం", "Q5469", {}),
    ("ladakh-range", "range", 4, "Ladakh Range", "लद्दाख़ पर्वतमाला", "లడఖ్ పర్వత శ్రేణి", "te:లడఖ్ పర్వత శ్రేణి", {}),
    ("zanskar-range", "range", 3, "Zanskar Range", "ज़ांस्कर पर्वतमाला", "జన్స్కార్ శ్రేణి", "", {}),
    ("pir-panjal", "range", 3, "Pir Panjal Range", "पीर पंजाल", "పీర్ పంజాల్ శ్రేణి", "te:పీర్ పంజాల్ శ్రేణి", {}),
    ("shivalik", "range", 3, "Shivalik Hills", "शिवालिक", "శివాలిక్ కొండలు", "te:శివాలిక్ కొండలు", {}),
    ("aravalli", "range", 1, "Aravalli Range", "अरावली", "అరావళి పర్వతాలు", "te:అరావళి పర్వత శ్రేణులు", {}),
    ("vindhya", "range", 1, "Vindhya Range", "विन्ध्याचल", "వింధ్య పర్వతాలు", "Q271435", {}),
    ("satpura", "range", 2, "Satpura Range", "सतपुड़ा", "సాత్పురా పర్వతాలు", "Q1145416", {}),
    ("western-ghats", "range", 1, "Western Ghats", "पश्चिमी घाट", "పడమటి కనుమలు", "Q4527", {}),
    ("eastern-ghats", "range", 1, "Eastern Ghats", "पूर्वी घाट", "తూర్పు కనుమలు", "Q465055", {}),
    ("nallamala", "range", 3, "Nallamala Hills", "नल्लमाला पहाड़ियाँ", "నల్లమల కొండలు", "", {}),
    ("nilgiri", "range", 3, "Nilgiri Hills", "नीलगिरि", "నీలగిరి పర్వతాలు", "te:నీలగిరి పర్వతాలు", {}),
    ("anaimalai", "range", 4, "Anaimalai Hills", "अनाईमलाई पहाड़ियाँ", "అనైమలై కొండలు", "", {}),
    ("khasi-hills", "range", 3, "Khasi Hills", "खासी पहाड़ियाँ", "ఖాసీ కొండలు", "Q3182012", {}),
    ("garo-hills", "range", 4, "Garo Hills", "गारो पहाड़ियाँ", "గారో కొండలు", "", {}),
    ("naga-hills", "range", 3, "Naga Hills", "नागा पर्वत", "నాగా కొండలు", "", {}),
    ("patkai", "range", 4, "Patkai", "पाटकाई", "పట్కాయ్", "", {}),
    ("mizo-hills", "range", 4, "Mizo Hills", "मिज़ो पहाड़ियाँ", "మిజో కొండలు", "", {}),
    ("k2", "peak", 3, "K2", "के२", "కే2", "Q43512", {"ne": "K2", "h": 8611}),
    ("kangchenjunga", "peak", 2, "Kangchenjunga", "कंचनजंघा", "కాంచెన్‌జంగా", "Q82019", {"ne": "Kanchenjunga", "h": 8586}),
    ("nanda-devi", "peak", 3, "Nanda Devi", "नन्दा देवी", "నందా దేవి", "", {"at": [79.971, 30.376], "h": 7817}),
    ("anamudi", "peak", 3, "Anamudi", "अनाइमुडी", "అనముడి", "Q485550", {"ne": "Anai Mudi", "h": 2695}),
    ("guru-shikhar", "peak", 3, "Guru Shikhar", "गुरु शिखर", "గురు శిఖర్", "", {"ne": "Guru Sikhar", "h": 1722}),
    ("doddabetta", "peak", 4, "Doddabetta", "दोड्डबेट्ट", "దొడ్డబెట్ట", "Q336749", {"ne": "Doda Betta", "h": 2637}),
    ("bay-of-bengal", "sea", 1, "Bay of Bengal", "बंगाल की खाड़ी", "బంగాళాఖాతం", "Q38684", {}),
    ("arabian-sea", "sea", 1, "Arabian Sea", "अरब सागर", "అరేబియా సముద్రం", "Q58705", {}),
    ("andaman-sea", "sea", 2, "Andaman Sea", "अंडमान सागर", "అండమాన్ సముద్రం", "Q47632", {}),
    ("indian-ocean", "sea", 1, "Indian Ocean", "हिन्द महासागर", "హిందూ మహాసముద్రం", "Q1239", {}),
    ("lakshadweep-sea", "sea", 3, "Lakshadweep Sea", "लक्षद्वीप सागर", "లక్షద్వీప సముద్రం", "Q544914", {}),
    ("gulf-of-mannar", "sea", 3, "Gulf of Mannar", "मन्नार की खाड़ी", "మన్నార్ గల్ఫ్", "Q622811", {}),
    ("palk-strait", "sea", 4, "Palk Strait", "पाक जलसंधि", "పాక్ జలసంధి", "Q186299", {}),
    ("gulf-of-kutch", "sea", 3, "Gulf of Kutch", "कच्छ की खाड़ी", "కచ్ గల్ఫ్", "Q844917", {}),
    ("gulf-of-khambhat", "sea", 3, "Gulf of Khambhat", "खंभात की खाड़ी", "ఖంభాత్ గల్ఫ్", "Q654010", {}),
    ("konkan", "coast", 2, "Konkan Coast", "कोंकण तट", "కొంకణ్ తీరం", "te:కొంకణ్", {}),
    ("malabar", "coast", 2, "Malabar Coast", "मालाबार तट", "మలబార్ తీరం", "Q473181", {}),
    ("coromandel", "coast", 2, "Coromandel Coast", "कोरोमंडल तट", "కోరమాండల్ తీరం", "Q182561", {}),
    ("coastal-andhra", "coast", 2, "Coastal Andhra", "तटीय आन्ध्र", "కోస్తా ఆంధ్ర", "", {}),
    ("chilika", "lake", 2, "Chilika Lake", "चिलिका झील", "చిలికా సరస్సు", "te:చిలికా సరస్సు", {"at": [85.25, 19.686]}),
    ("pulicat", "lake", 3, "Pulicat Lake", "पुलिकट झील", "పులికాట్ సరస్సు", "te:పులికాట్ సరస్సు", {"at": [80.092, 13.643]}),
    ("kolleru", "lake", 3, "Kolleru Lake", "कोल्लेरू झील", "కొల్లేరు సరస్సు", "te:కొల్లేరు సరస్సు", {"at": [81.2, 16.65]}),
    ("vembanad", "lake", 4, "Vembanad Lake", "वेम्बनाड झील", "వెంబనాడ్ సరస్సు", "te:వెంబనాడ్", {"at": [76.394, 9.597]}),
    ("wular", "lake", 4, "Wular Lake", "वुलर झील", "వులార్ సరస్సు", "te:వులార్ సరస్సు", {"at": [74.542, 34.351]}),
    ("loktak", "lake", 4, "Loktak Lake", "लोकताक झील", "లోక్‌తక్ సరస్సు", "te:లోక్‌తక్ సరస్సు", {"at": [93.813, 24.559]}),
    ("sambhar", "lake", 4, "Sambhar Lake", "साम्भर झील", "సాంభర్ సరస్సు", "", {"at": [75.077, 26.95]}),
    ("pangong", "lake", 3, "Pangong Tso", "पैंगोंग झील", "పాంగోంగ్ సరస్సు", "Q1032254", {"ne": "Banggong Co"}),
    ("tso-moriri", "lake", 4, "Tso Moriri", "सो मोरिरी", "త్సో మోరిరి", "", {"at": [78.321, 32.886]}),
    ("hirakud", "lake", 3, "Hirakud Reservoir", "हीराकुद जलाशय", "హీరాకుడ్ జలాశయం", "te:హీరాకుడ్ ఆనకట్ట", {"ne": "Hinakud Dam"}),
    ("nagarjuna-sagar", "lake", 3, "Nagarjuna Sagar", "नागार्जुन सागर", "నాగార్జునసాగర్", "te:నాగార్జునసాగర్", {"ne": "Nagarjuna Sagar Dam"}),
    ("deccan", "land", 1, "Deccan Plateau", "दक्कन का पठार", "దక్కన్ పీఠభూమి", "Q169966", {}),
    ("thar", "land", 1, "Thar Desert", "थार मरुस्थल", "థార్ ఎడారి", "Q172691", {}),
    ("gangetic-plain", "land", 2, "Indo-Gangetic Plain", "सिन्धु-गंगा का मैदान", "ఇండో-గంగా మైదానం", "Q192305", {}),
    ("chota-nagpur", "land", 2, "Chota Nagpur Plateau", "छोटा नागपुर पठार", "ఛోటా నాగపూర్ పీఠభూమి", "", {}),
    ("malwa", "land", 3, "Malwa Plateau", "मालवा का पठार", "మాళ్వా పీఠభూమి", "", {}),
    ("rann-of-kutch", "land", 3, "Rann of Kutch", "कच्छ का रण", "రాన్ ఆఫ్ కచ్", "te:రాన్ ఆఫ్ కచ్", {}),
    ("sundarbans", "land", 3, "Sundarbans", "सुन्दरवन", "సుందరవనాలు", "te:సుందరవనాలు", {}),
    ("kathiawar", "land", 3, "Kathiawar", "काठियावाड़", "కాఠియావాడ్", "", {}),
    ("kashmir-valley", "land", 3, "Kashmir Valley", "कश्मीर घाटी", "కాశ్మీర్ లోయ", "", {}),
    ("andaman-islands", "islands", 1, "Andaman Islands", "अंडमान द्वीपसमूह", "అండమాన్ దీవులు", "Q186233", {}),
    ("nicobar-islands", "islands", 1, "Nicobar Islands", "निकोबार द्वीपसमूह", "నికోబార్ దీవులు", "Q157286", {}),
    ("lakshadweep", "islands", 1, "Lakshadweep", "लक्षद्वीप", "లక్షద్వీప్", "Q26927", {}),
]
KEYS = ("id", "k", "r", "en", "hi", "te", "page")
SEA = {"sea", "coast", "islands"}


def km(line: LineString) -> float:
    c = list(line.coords)
    return sum(math.hypot((b[0] - a[0]) * 111.32 * math.cos(math.radians((a[1] + b[1]) / 2)), (b[1] - a[1]) * 110.6) for a, b in zip(c, c[1:]))


def eastward(line: LineString) -> LineString:
    c = list(line.coords)
    return LineString(c[::-1] if c[0][0] > c[-1][0] else c)


def calm(line: LineString, width: float) -> LineString:
    """Mean over a window of `width` degrees along the course (seven points), then simplified to at most 28 points."""
    n = max(12, int(line.length / width * 4))
    p = [line.interpolate(i / n, normalized=True).coords[0] for i in range(n + 1)]
    q = []
    for i in range(len(p)):
        w = min(3, i, len(p) - 1 - i)
        q.append(tuple(sum(a[k] for a in p[i - w:i + w + 1]) / (2 * w + 1) for k in (0, 1)))
    s = LineString(q); tol = 0.004
    while len(s.coords) > 28: tol *= 1.4; s = LineString(q).simplify(tol)
    return s.simplify(tol)


def rounded(line: LineString) -> LineString:
    """Corners of a drawn line cut twice (Chaikin), so that the letters do not stand on a kink."""
    c = list(line.coords)
    for _ in range(2):
        c = [c[0]] + [tuple(a[k] * (1 - t) + b[k] * t for k in (0, 1)) for a, b in zip(c, c[1:]) for t in (0.25, 0.75)] + [c[-1]]
    return LineString(c).simplify(0.004)


def turning(line: LineString) -> float:
    """How restless a piece is: its detour, and its largest deviation from the straight way (0 = straight)."""
    c = line.coords; chord = LineString([c[0], c[-1]])
    return line.length / max(chord.length, 1e-6) - 1 + 0.6 * line.hausdorff_distance(chord) / max(chord.length, 1e-6)


def pieces(course: list[LineString], lengths: list[int], inside) -> list[LineString]:
    """The calmest pieces of a course, none over another, all inside the outline."""
    parts = sorted((p for g in course for p in getattr(g.intersection(inside), "geoms", [g.intersection(inside)]) if p.geom_type == "LineString"), key=lambda g: -g.length)
    taken: list[LineString] = []
    for want in lengths:
        best = None
        for g in parts:
            long = km(g)
            if long < 0.6 * min(want, 100) or (long < want * 0.8 and g is not parts[0]): continue
            size = min(want, long) / long
            for i in range(41):
                a = i / 40 * (1 - size)
                s = calm(substring(g, a, a + size, normalized=True), 0.2)
                if not inside.contains(s) or any(s.distance(t) < 0.9 for t in taken): continue
                if best is None or turning(s) < best[0]: best = (turning(s), s)
        if best: taken.append(best[1])
    return [eastward(t) for t in taken]


def natural_earth(folder: Path, name: str):
    import shapefile
    for rec in shapefile.Reader(str(next((folder / name).glob("*.shp"))), encoding="utf-8").iterShapeRecords():
        if rec.shape.points: yield {k.lower(): v for k, v in rec.record.as_dict().items()}, shape(rec.shape.__geo_interface__)


def from_tiles(path: Path, names: set[str], z: int = 7) -> dict[str, list]:
    import mapbox_vector_tile
    from pmtiles.reader import MmapSource, Reader
    found: dict[str, list] = {}; n = 2 ** z
    with open(path, "rb") as f:
        reader = Reader(MmapSource(f))
        for tx in range(87, 97):
            for ty in range(52, 60):
                raw = reader.get(z, tx, ty)
                if not raw: continue
                layer = mapbox_vector_tile.decode(gzip.decompress(raw)).get("water", {"features": []})
                e = layer.get("extent", 4096)
                at = lambda p: ((tx + p[0] / e) / n * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (ty + 1 - p[1] / e) / n)))))
                for ft in layer["features"]:
                    name = ft["properties"].get("en", "").removesuffix(" River")
                    if ft["properties"].get("k") == "river" and name in names:
                        g = ft["geometry"]
                        for c in [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]: found.setdefault(name, []).append(LineString([at(p) for p in c]))
    return found


def join(lines: list, gap: float) -> list[LineString]:
    """Merges the parts of a course; ends closer than `gap` degrees are tied together, the longest first."""
    u = unary_union(lines); m = linemerge(u) if u.geom_type != "LineString" else u
    rest = sorted(getattr(m, "geoms", [m]), key=lambda g: -g.length); done = []
    while rest:
        cur = list(rest.pop(0).coords); again = True
        while again:
            again = False
            for g in rest:
                c = list(g.coords)
                ways = [(math.dist(cur[-1], c[0]), cur + c), (math.dist(cur[-1], c[-1]), cur + c[::-1]), (math.dist(cur[0], c[-1]), c + cur), (math.dist(cur[0], c[0]), c[::-1] + cur)]
                d, way = min(ways, key=lambda w: w[0])
                if d < gap: cur = way; rest.remove(g); again = True; break
        done.append(LineString(cur))
    return done


def first_zoom(rank: int, line, name: dict) -> float:
    """Not before the text fits: 12 pixel letters, 512 pixel tiles, the longest of the three scripts."""
    base = FROM[rank]
    if line.geom_type == "Point": return base
    need = max(len(name["en"]) * 6.6, len(name["te"]) * 6.6, len(name["hi"]) * 6) + 6
    mid = math.cos(math.radians(line.centroid.y))
    px = sum(math.hypot(b[0] - a[0], (b[1] - a[1]) / mid) for a, b in zip(line.coords, list(line.coords)[1:])) * 512 / 360
    return min(8.0, max(base, math.ceil(math.log2(need / px) * 2) / 2))


def main(ne: Path, tiles: Path) -> None:
    names = [dict(zip(KEYS, row)) | row[7] for row in NAMES]
    land = unary_union([shape(f["geometry"]).buffer(0) for f in json.loads((ROOT / "out/units/india.geojson").read_text("utf-8"))["features"]])
    inside = land.buffer(-0.02)
    courses: dict[str, list] = {}
    for rec, g in natural_earth(ne, "10m_rivers_lake_centerlines"): courses.setdefault(rec["name"], []).append(g)
    osm = from_tiles(tiles, {"Luni", "Sabarmati", "Damodar"})
    lake_shapes = {r["name"]: g for r, g in natural_earth(ne, "10m_lakes")}
    peaks = {r["name"]: g for r, g in natural_earth(ne, "10m_geography_regions_elevation_points")}
    rules, feats, seen = NoLabel(), [], set()
    for n in names:
        i, k = n["id"], n["k"]
        assert i not in seen and n["en"] not in seen, f"twice: {i}"
        seen |= {i, n["en"]}
        assert all(n.get(x) and rules.name_ok(n[x]) for x in ("en", "hi", "te")), f"name: {i}"
        if k == "river":
            keys, lengths = RIVERS[i]
            course = [g for key in keys for g in (osm[key[4:]] if key.startswith("osm:") else courses[key])]
            shapes = pieces(join(course, 0.12), lengths, inside & box(*ONLY[i]) if i in ONLY else inside)
        elif k == "peak": shapes = [Point(n["at"]) if "at" in n else peaks[n["ne"]]]
        elif k == "lake": shapes = [lake_shapes[n["ne"]].intersection(land).representative_point() if "ne" in n else Point(n["at"])]
        else: shapes = [rounded(eastward(LineString(c))) for c in LINES[i]]
        assert shapes, f"no piece: {i}"
        for num, s in enumerate(shapes, 1):
            if k in SEA:
                assert land.distance(s) < 9, f"far from India: {i}"
                if k == "sea": assert not land.intersects(s), f"sea on land: {i}"
            else: assert land.buffer(0.03 if k == "peak" else 0).contains(s), f"outside: {i} {num}"
            assert s.geom_type == "Point" or (s.coords[0][0] < s.coords[-1][0] and len(s.coords) < 30), f"direction: {i}"
            r = min(4, n["r"] + (num > 1))
            p = {"id": i if num == 1 else f"{i}-{num}", "k": k, "en": n["en"], "hi": n["hi"], "te": n["te"], "r": r, "from": first_zoom(r, s, n)}
            if "h" in n: p["h"] = n["h"]
            if not n["page"]: p["checked"] = False
            pts = [[round(x, 3), round(y, 3)] for x, y in s.coords]
            feats.append({"type": "Feature", "properties": p, "geometry": {"type": s.geom_type, "coordinates": pts[0] if s.geom_type == "Point" else pts}})
    feats.sort(key=lambda f: (f["properties"]["r"], f["properties"]["from"], f["properties"]["id"]))
    sources = ["src:in-natural-earth", "src:wikidata", "src:in-wikipedia-names", "src:osm", "src:soi-outline"]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"type": "FeatureCollection", "sources": sources, "features": feats}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(len(names), "names,", len(feats), "labels,", OUT.stat().st_size, "bytes")


if __name__ == "__main__": main(Path(sys.argv[1]), Path(sys.argv[2]))
