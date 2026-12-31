"""All metrics: key -> group, labels, unit, date, source, which direction is better, number format, period text, note.

period = what a legend shows next to the colour bar, because "2026-03-31" does not say "advance estimate for the year 2025-26".
"""
from dataclasses import dataclass, field

DDP, CEN, HB, ABS, JJM = "src:des-ddp-2025", "src:census-2011", "src:des-handbooks-2024", "src:des-abstract-2024", "src:jjm"
NFHS, PROJ, RBI, WP, GHS = "src:nfhs-6", "src:projection-2036", "src:rbi-economy-2026", "src:worldpop-r2025a", "src:ghsl-pop"
OSM = "src:osm"


@dataclass
class M:
    key: str
    group: str
    en: str
    te: str
    unit: str
    as_of: str
    source: str
    better: str = "none"
    format: str = "0"
    kind: str = "official"
    period: tuple = ("", "")
    note: tuple = ("", "")
    method: str | None = None
    levels: list = field(default_factory=list)
    unit_label: tuple = ()      # for a rate whose unit the app does not know


FAE = ("2025-26, first advance estimate, current prices, base year 2011-12", "2025-26, మొదటి ముందస్తు అంచనా, ప్రస్తుత ధరలు, ఆధార సంవత్సరం 2011-12")
C11 = ("Census 2011, today's borders", "జనాభా లెక్కలు 2011, నేటి సరిహద్దులు")
Y24 = ("2023-24", "2023-24")
OWN = "Share worked out from the counts of the same source."
G = "Sum of the village figures of Census 2011, grouped by today's borders."

METRICS = [
    M("population", "people", "Population (state projection)", "జనాభా (రాష్ట్ర ప్రభుత్వ అంచనా)", "people", "2025-10-01", DDP, format="0",
      period=("1 October 2025, state projection", "1 అక్టోబర్ 2025 కోసం రాష్ట్ర ప్రభుత్వం వేసిన అంచనా")),
    M("population_estimate", "people", "Population (our estimate)", "జనాభా (మా సొంత అంచనా)", "people", "2025-10-01", WP, kind="estimated",
      period=("2026 raster, scaled to 1 October 2025", "2026 నాటి జనాభా గళ్ల మ్యాప్, 1 అక్టోబర్ 2025కు సరిచేసినది"),
      method="WorldPop 2026 cells of 100 m, scaled so that each district equals the projection of the state, summed over the mandal outline."),
    M("density", "people", "People per square kilometre", "చదరపు కి.మీ.కు జనాభా", "people/km2", "2025-10-01", DDP, format="0",
      period=("Projection of 1 October 2025", "1 అక్టోబర్ 2025 కోసం వేసిన అంచనా"), method="Projected population divided by the area: for a district the area inside the outline of our map, for the state that of the land-use table 2023-24."),
    M("income_per_person", "money", "Income per person and year", "తలసరి వార్షిక ఆదాయం", "INR", "2026-03-31", DDP, "high", "inr", period=FAE,
      note=("Printed in annexure 4 of the state's income report (page 106), not worked out by us: net district product for each person of the projected population. The base year 2011-12 is being replaced; new figures will differ.", "")),
    M("gddp", "money", "Value of all goods and services (GDDP)", "మొత్తం వస్తువులు, సేవల విలువ (GDDP)", "crore INR", "2026-03-31", DDP, "none", "0", period=FAE),
    M("gva_agriculture", "money", "Output of farming, livestock, forest, fish", "వ్యవసాయ, పశు, అటవీ, మత్స్య ఉత్పత్తి", "crore INR", "2026-03-31", DDP, "none", "0", period=FAE),
    M("gva_industry", "money", "Output of industry, mining, building", "పరిశ్రమలు, గనులు, నిర్మాణ ఉత్పత్తి", "crore INR", "2026-03-31", DDP, "none", "0", period=FAE),
    M("gva_services", "money", "Output of services", "సేవల రంగ ఉత్పత్తి", "crore INR", "2026-03-31", DDP, "none", "0", period=FAE),
    M("share_agriculture", "money", "Farm share of output", "ఉత్పత్తిలో వ్యవసాయ వాటా", "%", "2026-03-31", DDP, "none", "0.0", period=FAE, method=OWN),
    M("share_industry", "money", "Industry share of output", "ఉత్పత్తిలో పరిశ్రమల వాటా", "%", "2026-03-31", DDP, "none", "0.0", period=FAE, method=OWN),
    M("share_services", "money", "Services share of output", "ఉత్పత్తిలో సేవల వాటా", "%", "2026-03-31", DDP, "none", "0.0", period=FAE, method=OWN),
    M("gddp_growth", "money", "Growth in one year, without price rises", "ఏడాదిలో వృద్ధి (ధరల పెరుగుదల లేకుండా)", "%", "2026-03-31", DDP, "high", "0.0",
      period=("2024-25 to 2025-26, constant prices of 2011-12, advance estimate", "2024-25 నుంచి 2025-26 వరకు, 2011-12 స్థిర ధరలు, ముందస్తు అంచనా"),
      method="Change of the GDDP at constant prices of 2011-12 between the two years of the report."),
    M("bank_deposits", "money", "Bank deposits", "బ్యాంకు డిపాజిట్లు", "crore INR", "2024-03-31", ABS, "none", "0", period=("31 March 2024", "31 మార్చి 2024")),
    M("bank_branches", "money", "Bank branches", "బ్యాంకు శాఖలు", "branches", "2024-03-31", ABS, "none", "0", period=("31 March 2024", "31 మార్చి 2024")),
    M("population_2011", "people", "Population 2011", "జనాభా 2011", "people", "2011-03-01", CEN, period=C11, method=G),
    M("households_2011", "people", "Households 2011", "కుటుంబాలు 2011", "households", "2011-03-01", CEN, period=C11, method=G),
    M("urban_2011", "people", "People in towns", "పట్టణ జనాభా వాటా", "%", "2011-03-01", CEN, format="0.0", period=C11, method=OWN),
    M("sex_ratio_2011", "people", "Women per 1,000 men", "ప్రతి 1,000 మంది పురుషులకు స్త్రీలు", "women", "2011-03-01", CEN, format="0", period=C11, method=OWN),
    M("child_sex_ratio_2011", "people", "Girls per 1,000 boys, age 0 to 6", "ప్రతి 1,000 మంది బాలురకు బాలికలు (0-6 ఏళ్లు)", "girls", "2011-03-01", CEN, "none", "0", period=C11, method=OWN),
    M("sc_2011", "people", "Scheduled Castes", "షెడ్యూల్డ్ కులాలు", "%", "2011-03-01", CEN, format="0.0", period=C11, method=OWN),
    M("st_2011", "people", "Scheduled Tribes", "షెడ్యూల్డ్ తెగలు", "%", "2011-03-01", CEN, format="0.0", period=C11, method=OWN),
    M("literacy_2011", "learning", "People who can read and write", "అక్షరాస్యత", "%", "2011-03-01", CEN, "high", "0.0", period=C11,
      note=("Of all people aged 7 and older", "7 ఏళ్లు, అంతకంటే ఎక్కువ వయసున్న వారిలో"), method=OWN),
    M("literacy_women_2011", "learning", "Women who can read and write", "స్త్రీల అక్షరాస్యత", "%", "2011-03-01", CEN, "high", "0.0", period=C11,
      note=("Of all women aged 7 and older", "7 ఏళ్లు, అంతకంటే ఎక్కువ వయసున్న స్త్రీలలో"), method=OWN),
    M("workers_2011", "work", "People who work", "పని చేసేవారు", "%", "2011-03-01", CEN, "none", "0.0", period=C11, method=OWN),
    M("farm_workers_2011", "work", "Workers in farming", "వ్యవసాయంలో పని చేసేవారు", "%", "2011-03-01", CEN, "none", "0.0", period=C11,
      note=("Farmers and farm labourers as a share of all workers", "మొత్తం పనివారిలో రైతుల, వ్యవసాయ కూలీల వాటా"), method=OWN),
    M("tap_water", "services", "Village homes with a tap", "కుళాయి ఉన్న గ్రామీణ ఇళ్లు", "%", "2026-12-22", JJM, "high", "0.0",
      period=("Reported until 22 December 2026, villages only", "22 డిసెంబర్ 2026 వరకు తెలిపినవి, గ్రామాలు మాత్రమే"),
      note=("Homes with a connection, as reported by the state to the mission, not measured. Four districts report 100 % almost everywhere. It does not say how often water comes.", "కనెక్షన్ ఉన్న ఇళ్లు: రాష్ట్రం మిషన్‌కు తెలిపిన లెక్క, కొలిచినది కాదు. నాలుగు జిల్లాలు దాదాపు అన్ని చోట్లా 100% అని తెలిపాయి. నీరు ఎంత తరచుగా వస్తుందో ఇది చెప్పదు."), method=OWN),
    M("power_per_person", "services", "Electricity used per person", "తలసరి విద్యుత్ వినియోగం", "kWh", "2024-03-31", ABS, "none", "0", period=Y24,
      note=("All uses together: homes, farms, industry", "అన్ని రకాల వాడకం కలిపి: ఇళ్లు, వ్యవసాయం, పరిశ్రమలు")),
    M("road_density", "services", "Road length per 100 square kilometres", "100 చ.కి.మీ.కు రోడ్ల పొడవు", "km/100 km2", "2024-03-31", ABS, "high", "0", period=("31 March 2024", "31 మార్చి 2024"),
      method="Length of national, state and Panchayat Raj roads divided by the geographical area.", note=("National, state and village roads together", "జాతీయ, రాష్ట్ర, పంచాయతీ రోడ్లు కలిపి")),
    M("vehicles", "services", "Registered vehicles", "నమోదైన వాహనాలు", "vehicles", "2024-03-31", ABS, "none", "0", period=("31 March 2024", "31 మార్చి 2024")),
    M("ration_cards", "services", "Ration cards", "రేషన్ కార్డులు", "cards", "2024-03-31", ABS, "none", "0", period=Y24),
    M("pensions", "services", "People with a state pension", "ప్రభుత్వ పింఛను పొందేవారు", "people", "2024-03-31", ABS, "none", "0", period=("31 March 2024", "31 మార్చి 2024")),
    M("schools", "learning", "Schools", "పాఠశాలలు", "schools", "2024-03-31", ABS, "none", "0", period=Y24, note=("Government and private", "ప్రభుత్వ, ప్రైవేటు")),
    M("schools_high", "learning", "High schools", "ఉన్నత పాఠశాలలు", "schools", "2024-03-31", HB, "none", "0", period=Y24),
    M("colleges_junior", "learning", "Junior colleges", "జూనియర్ కళాశాలలు", "colleges", "2024-03-31", ABS, "none", "0", period=Y24),
    M("anganwadis", "learning", "Anganwadi centres", "అంగన్‌వాడీ కేంద్రాలు", "centres", "2024-03-31", ABS, "none", "0", period=Y24),
    M("hospitals", "health", "Government hospitals", "ప్రభుత్వ ఆసుపత్రులు", "hospitals", "2024-03-31", ABS, "none", "0", period=Y24),
    M("health_centres", "health", "Primary health centres", "ప్రాథమిక ఆరోగ్య కేంద్రాలు", "centres", "2024-03-31", ABS, "none", "0", period=Y24),
    M("hospital_beds", "health", "Beds in government hospitals", "ప్రభుత్వ ఆసుపత్రి పడకలు", "beds", "2024-03-31", ABS, "none", "0", period=Y24),
    M("police_stations", "safety", "Police stations", "పోలీస్ స్టేషన్లు", "stations", "2024-03-31", HB, "none", "0", period=Y24),
    M("rainfall", "land", "Rain in the year", "వార్షిక వర్షపాతం", "mm", "2024-05-31", ABS, "none", "0", period=("June 2023 to May 2024", "జూన్ 2023 నుంచి మే 2024 వరకు")),
    M("rainfall_change", "land", "Rain above (+) or below (−) normal", "సాధారణం కంటే వర్షం ఎక్కువ (+), తక్కువ (−)", "%", "2024-05-31", ABS, "none", "0", period=("June 2023 to May 2024", "జూన్ 2023 నుంచి మే 2024 వరకు"),
      method="Actual rain of the year divided by the normal rain printed beside it, minus 100 per cent."),
    M("groundwater_depth", "land", "Depth of ground water", "భూగర్భ జలాల లోతు", "m", "2023-11-30", HB, "low", "0.0", period=("November 2023", "నవంబర్ 2023"), note=("Metres below the ground, average of the wells", "నేల నుంచి ఎన్ని మీటర్ల లోతులో నీరు ఉందో చెప్పే లెక్క; బావుల సగటు")),
    M("forest_share", "land", "Forest", "అటవీ విస్తీర్ణం", "%", "2024-03-31", ABS, "none", "0.0", period=Y24, method="Forest area divided by the geographical area, both from the land-use table."),
    M("sown_share", "land", "Land sown", "సాగు భూమి", "%", "2024-03-31", ABS, "none", "0.0", period=Y24, method="Net area sown divided by the geographical area, both from the land-use table."),
    M("irrigated_share", "land", "Sown land with irrigation", "సాగునీరు ఉన్న సాగు భూమి", "%", "2024-03-31", ABS, "high", "0.0", period=Y24,
      method="Net irrigated area divided by the net area sown, from two tables of the same book."),
    M("paddy_area", "land", "Paddy area", "వరి విస్తీర్ణం", "ha", "2024-03-31", HB, "none", "0", period=("2023-24, all seasons", "2023-24, అన్ని సీజన్లు")),
    M("km_station", "services", "To the nearest railway station", "దగ్గరి రైల్వే స్టేషన్‌కు దూరం", "km", "2026-12-23", OSM, "low", "0.0", kind="estimated", period=("Straight line, OpenStreetMap", "నేరుగా కొలిచిన దూరం, OpenStreetMap"),
      method="Straight line from the middle of the village to the nearest railway station or halt in OpenStreetMap. The way by road is longer."),
    M("km_highway", "services", "To the nearest national highway", "దగ్గరి జాతీయ రహదారికి దూరం", "km", "2026-12-23", OSM, "low", "0.0", kind="estimated", period=("Straight line, OpenStreetMap", "నేరుగా కొలిచిన దూరం, OpenStreetMap"),
      method="Straight line from the middle of the village to the nearest road with a national highway number in OpenStreetMap."),
]
SAME_EN = "The state's population projection assumes nearly the same growth in every district since 2011 (about 8.2 %)."
SAME_TE = "రాష్ట్ర ప్రభుత్వ జనాభా అంచనా, 2011 నుంచి అన్ని జిల్లాల్లో జనాభా దాదాపు ఒకేలా (సుమారు 8.2%) పెరిగిందని అనుకుని వేసినది."
for _m in METRICS:
    if _m.key in ("population", "density", "income_per_person", "population_estimate"):
        _m.note = ((_m.note[0] + " " + SAME_EN).strip(), (_m.note[1] + " " + SAME_TE).strip())
# counts that say something only beside the number of people: key -> English name, Telugu name
PER_10000 = {"schools": ("Schools", "పాఠశాలలు"), "schools_high": ("High schools", "ఉన్నత పాఠశాలలు"), "anganwadis": ("Anganwadi centres", "అంగన్‌వాడీ కేంద్రాలు"),
             "bank_branches": ("Bank branches", "బ్యాంకు శాఖలు"), "health_centres": ("Primary health centres", "ప్రాథమిక ఆరోగ్య కేంద్రాలు"), "police_stations": ("Police stations", "పోలీస్ స్టేషన్లు"),
             "pensions": ("State pensions", "ప్రభుత్వ పింఛన్లు"), "ration_cards": ("Ration cards", "రేషన్ కార్డులు"), "vehicles": ("Registered vehicles", "నమోదైన వాహనాలు")}
_by = {m.key: m for m in METRICS}
for _k, (_en, _te) in PER_10000.items():
    _m = _by[_k]
    METRICS.insert(METRICS.index(_m) + 1, M(_k + "_rate", _m.group, f"{_en} per 10,000 people of 2011", f"ప్రతి 10,000 మందికి {_te} (2011 జనాభా ప్రకారం)", "per 10,000", _m.as_of, _m.source,
        "high" if _k in ("schools", "schools_high", "anganwadis", "bank_branches", "health_centres") else "none", "0" if _k in ("pensions", "ration_cards", "vehicles") else "0.0", "estimated",
        (_m.period[0] + ", people of 2011", _m.period[1] + ", 2011 జనాభా"), method=f"Count of {_m.period[0]} divided by the population of Census 2011 in today's borders, times 10,000. There is no newer count of people for every mandal."))
for _m in METRICS:  # the contract: everything we work out ourselves is `estimated` and says how
    if _m.method:
        _m.kind = "estimated"
# state level (all of India); same keys where the meaning is the same
STATE = [
    M("s_population", "people", "Population (official projection)", "జనాభా (అధికారిక అంచనా)", "people", "2026-07-01", PROJ, period=("1 July 2026, official projection of 2019", "1 జూలై 2026 కోసం 2019లో వేసిన అధికారిక అంచనా")),
    M("s_population_change", "people", "Expected change 2026 to 2036", "2026 నుంచి 2036 వరకు జనాభాలో మార్పు (అంచనా)", "%", "2036-07-01", PROJ, format="0.0", period=("Official projection of 2019", "2019లో వేసిన అధికారిక అంచనా"),
      method="Projected population of 1 July 2036 divided by that of 1 July 2026, minus 100 per cent."),
    M("s_income_per_person", "money", "Income per person and year", "తలసరి వార్షిక ఆదాయం", "INR", "2025-03-31", RBI, "high", "inr",
      period=("2024-25, current prices, base year 2011-12", "2024-25, ప్రస్తుత ధరలు, ఆధార సంవత్సరం 2011-12"), note=("Net state domestic product per person, as published on 31 July 2026", "రాష్ట్ర తలసరి నికర ఉత్పత్తి, 31 జూలై 2026న ప్రచురించినది")),
    M("s_population_2011", "people", "Population 2011", "జనాభా 2011", "people", "2011-03-01", ABS, period=("Census 2011", "జనాభా లెక్కలు 2011")),
    M("s_density_2011", "people", "People per square kilometre", "చదరపు కి.మీ.కు జనాభా", "people/km2", "2011-03-01", ABS, format="0", period=("Census 2011", "జనాభా లెక్కలు 2011"), method="Population divided by the area printed in the same table."),
    M("s_urban_2011", "people", "People in towns", "పట్టణ జనాభా వాటా", "%", "2011-03-01", ABS, format="0.0", period=("Census 2011", "జనాభా లెక్కలు 2011"), method=OWN),
    M("s_sex_ratio_2011", "people", "Women per 1,000 men", "ప్రతి 1,000 మంది పురుషులకు స్త్రీలు", "women", "2011-03-01", ABS, period=("Census 2011", "జనాభా లెక్కలు 2011")),
    M("s_literacy_2011", "learning", "People who can read and write", "అక్షరాస్యత", "%", "2011-03-01", ABS, "high", "0.0", period=("Census 2011", "జనాభా లెక్కలు 2011"), note=("Of all people aged 7 and older", "7 ఏళ్లు, అంతకంటే ఎక్కువ వయసున్న వారిలో")),
    M("s_literacy_women_2011", "learning", "Women who can read and write", "స్త్రీల అక్షరాస్యత", "%", "2011-03-01", ABS, "high", "0.0", period=("Census 2011", "జనాభా లెక్కలు 2011"), note=("Of all women aged 7 and older", "7 ఏళ్లు, అంతకంటే ఎక్కువ వయసున్న స్త్రీలలో")),
    M("s_infant_deaths", "health", "Babies who die before their first birthday, per 1,000", "మొదటి పుట్టినరోజుకు ముందే చనిపోయే శిశువులు, ప్రతి 1,000 మందికి", "per 1,000 live births", "2020", ABS, "low", "0", period=("2020, sample registration", "2020, నమూనా నమోదు"), unit_label=("per 1,000 live births", "సజీవంగా పుట్టిన 1,000 మందికి")),
]
for _m in STATE:
    if _m.method:
        _m.kind = "estimated"
# health survey: 13 old districts only
HEALTH = {  # indicator number -> key, en, te, better
    "35": ("nfhs_births_hospital", "Births in a hospital or clinic", "ఆసుపత్రిలో లేదా క్లినిక్‌లో ప్రసవాలు", "high"),
    "38": ("nfhs_births_caesarean", "Births by caesarean section", "సిజేరియన్ ప్రసవాలు", "none"),
    "68": ("nfhs_stunted", "Children under 5 too short for their age", "వయసుకు తగ్గ ఎత్తు లేని పిల్లలు (5 ఏళ్లలోపు)", "low"),
    "71": ("nfhs_underweight", "Children under 5 with too little weight", "తక్కువ బరువున్న పిల్లలు (5 ఏళ్లలోపు)", "low"),
    "16": ("nfhs_child_marriage", "Women 20 to 24 who married before 18", "18 ఏళ్లలోపు వివాహమైన స్త్రీలు (20-24 ఏళ్లు)", "low"),
    "7": ("nfhs_insured", "Homes with health insurance", "ఆరోగ్య బీమా ఉన్న కుటుంబాలు", "high"),
    "14": ("nfhs_women_internet", "Women who have used the internet", "ఇంటర్నెట్ వాడిన స్త్రీలు", "high"),
}
