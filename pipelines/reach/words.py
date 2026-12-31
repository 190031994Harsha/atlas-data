"""Texts and lists of the minutes, English and Telugu."""
KINDS = {      # order = order in the files and in the card
    "care": {"en": "Government hospital or community health centre", "te": "ప్రభుత్వ ఆసుపత్రి లేదా సామాజిక ఆరోగ్య కేంద్రం"},
    "hospital": {"en": "Any hospital", "te": "ఏదైనా ఆసుపత్రి"},
    "health_centre": {"en": "Health centre", "te": "ఆరోగ్య కేంద్రం"},
    "college_degree": {"en": "Degree college", "te": "డిగ్రీ కళాశాల"},
    "school_high": {"en": "High school", "te": "ఉన్నత పాఠశాల"},
    "station": {"en": "Railway station", "te": "రైల్వే స్టేషన్"},
    "bus_station": {"en": "Bus station or stand", "te": "బస్ స్టేషన్ లేదా బస్టాండ్"},
    "town": {"en": "Town", "te": "పట్టణం"},
    "seat": {"en": "Own mandal seat", "te": "సొంత మండల కేంద్రం"},
    "highway": {"en": "National highway", "te": "జాతీయ రహదారి"},
    "bank": {"en": "Bank or cash machine", "te": "బ్యాంకు లేదా ఏటీఎం"},
    "police": {"en": "Police station", "te": "పోలీస్ స్టేషన్"},
    "fuel": {"en": "Fuel", "te": "పెట్రోల్ బంకు"},
}
METHOD = {
    "en": "We looked for the quickest way by car over all roads in our map, village lanes included, from the middle of the village to the nearest place of each kind. Speeds are average ones for each kind of road (lane 14 to 25 km/h, main road 40 to 60 km/h), slower in built-up places and on hills. Dry road, no traffic jam, no waiting. Check: for 40 villages drawn by chance the length of the way differs from a public route planner by 1.6 % in the middle; the times lie between those of two public planners, and on five long routes they equal the quickest bus.",
    "te": "గ్రామం మధ్య నుంచి ఒక్కో రకం చోటులో అన్నిటికంటే దగ్గరిదానికి కారులో త్వరగా చేరే దారిని, మా మ్యాప్‌లోని అన్ని రోడ్ల మీద (గ్రామాల చిన్న దారులతో సహా) వెతికాం. ఒక్కో రకం రోడ్డుకు సగటు వేగం తీసుకున్నాం (చిన్న దారి గంటకు 14 నుంచి 25 కి.మీ., ప్రధాన రోడ్డు 40 నుంచి 60 కి.మీ.); ఊళ్లలో, కొండల మీద వేగం ఇంకా తక్కువ. రోడ్డు పొడిగా ఉందని, ట్రాఫిక్ జామ్ లేదని, ఎక్కడా ఆగి వేచి ఉండాల్సిన పని లేదని అనుకున్నాం. సరిచూసినది: చీటీ తీసినట్లు ఎంచుకున్న 40 గ్రామాల్లో, మా దారి పొడవుకు, అందరూ వాడగల మరో దారి చూపే సర్వీసు ఇచ్చిన పొడవుకు మధ్యస్థ తేడా 1.6%. మా సమయాలు అలాంటి రెండు సర్వీసులు చూపే సమయాల మధ్య ఉన్నాయి; ఐదు దూర ప్రయాణాల్లో అన్నిటికంటే త్వరగా వెళ్లే బస్సు సమయంతో సమానంగా ఉన్నాయి."}
SMALL = {"en": "By car, one way, dry road, to the nearest one known to our map. In an emergency call 108 or 112.",
         "te": "కారులో, ఒక వైపు, పొడి రోడ్డు మీద, మా మ్యాప్‌కు తెలిసిన వాటిలో అన్నిటికంటే దగ్గరి చోటికి. అత్యవసరమైతే 108కి లేదా 112కి ఫోన్ చేయండి."}


MIDDLE = {"en": "Middle village: half of the villages are nearer, half farther. Towns are not counted.",
          "te": "మధ్య గ్రామం: సగం గ్రామాలు ఇంతకంటే దగ్గర, సగం దూరం. పట్టణాలను లెక్కించలేదు."}
FOR_ALL = {"en": " Hospitals for one kind of patient only, such as maternity or fever hospitals, are not counted here.", "te": " ప్రసూతి, జ్వరాల ఆసుపత్రుల వంటి ఒకే రకం రోగుల ఆసుపత్రులను ఇక్కడ లెక్కించలేదు."}
DRIVE = {"en": "By car, one way, dry road, to the nearest one known to our map.", "te": "కారులో, వెళ్లే ప్రయాణం మాత్రమే, పొడి రోడ్డు మీద, మా మ్యాప్‌కు తెలిసిన వాటిలో అన్నిటికంటే దగ్గరి చోటికి."}


def small(m):
    """The note of a figure: minutes of a district or mandal are those of its middle village; the emergency numbers only where care is meant."""
    base = SMALL if m["of"] in ("care", "hospital", "health_centre", "phc") or "health" in m["key"] or "care" in m["key"] else DRIVE
    return {k: (MIDDLE[k] + " " if m["what"] == "median" else "") + base[k] + (FOR_ALL[k] if m["of"] == "care" else "") for k in ("en", "te")}


def _m(key, of, what, en, te, group): return {"key": key, "of": of, "what": what, "label": {"en": en, "te": te}, "group": group}
METRICS = [
    _m("reach_care", "care", "median", "Minutes to a government community health centre or larger hospital", "సామాజిక ఆరోగ్య కేంద్రానికి లేదా పెద్ద ప్రభుత్వ ఆసుపత్రికి పట్టే నిమిషాలు", "health"),
    _m("reach_care_over30", "care", 30, "Village people over 30 minutes from a government community health centre or larger hospital", "సామాజిక ఆరోగ్య కేంద్రానికి లేదా పెద్ద ప్రభుత్వ ఆసుపత్రికి 30 నిమిషాలకు పైగా పట్టే గ్రామాల ప్రజలు", "health"),
    _m("reach_care_over60", "care", 60, "Village people over 60 minutes from a government community health centre or larger hospital", "సామాజిక ఆరోగ్య కేంద్రానికి లేదా పెద్ద ప్రభుత్వ ఆసుపత్రికి 60 నిమిషాలకు పైగా పట్టే గ్రామాల ప్రజలు", "health"),
    _m("reach_health_centre", "health_centre", "median", "Minutes to a health centre", "ఆరోగ్య కేంద్రానికి పట్టే నిమిషాలు", "health"),
    _m("reach_college", "college_degree", "median", "Minutes to a degree college", "డిగ్రీ కళాశాలకు పట్టే నిమిషాలు", "learning"),
    _m("reach_school_high", "school_high", "median", "Minutes to a high school", "ఉన్నత పాఠశాలకు పట్టే నిమిషాలు", "learning"),
    _m("reach_station", "station", "median", "Minutes to a railway station", "రైల్వే స్టేషన్‌కు పట్టే నిమిషాలు", "services"),
    _m("reach_town", "town", "median", "Minutes to a town", "పట్టణానికి పట్టే నిమిషాలు", "services"),
    _m("reach_seat", "seat", "median", "Minutes to the own mandal seat", "సొంత మండల కేంద్రానికి పట్టే నిమిషాలు", "services"),
    _m("reach_highway", "highway", "median", "Minutes to a national highway", "జాతీయ రహదారికి పట్టే నిమిషాలు", "services"),
    _m("reach_bank", "bank", "median", "Minutes to a bank or cash machine", "బ్యాంకు లేదా ఏటీఎంకు పట్టే నిమిషాలు", "money"),
    _m("reach_police", "police", "median", "Minutes to a police station", "పోలీస్ స్టేషన్‌కు పట్టే నిమిషాలు", "safety"),
]


def finding(name, n, i, top, mandals):
    """One plain sentence for a district. "By the roads in our map" stays in: a missing road is no missing care."""
    en = f"By the roads in our map, half of the {n:,} villages of {name['en']} reach a government hospital (community health centre or larger) by car within {i['median']} minutes"
    te = f"మా మ్యాప్‌లోని రోడ్ల ప్రకారం, {name.get('te') or name['en']} జిల్లాలోని {n:,} గ్రామాల్లో సగం గ్రామాల నుంచి ప్రభుత్వ ఆసుపత్రికి (సామాజిక ఆరోగ్య కేంద్రం లేదా అంతకంటే పెద్దది) కారులో {i['median']} నిమిషాల్లోపు చేరుకోవచ్చు"
    n30, n60 = i["over30"], i["over60"]
    many = lambda n: "ఒక గ్రామం నుంచి" if n == 1 else f"{n:,} గ్రామాల నుంచి"
    if n30: en += f"; from {n30:,} it takes more than 30 minutes" + (f", from {n60:,} of them more than an hour" if n60 else ", from none more than an hour"); te += f"; {many(n30)} 30 నిమిషాలకు పైగా పడుతుంది, " + (f"వాటిలో {many(n60)} గంటకు పైగా పడుతుంది" if n60 else "గంటకు మించి పట్టే గ్రామం లేదు")
    else: en += "; from none it takes more than 30 minutes"; te += "; 30 నిమిషాలకు మించి పట్టే గ్రామం లేదు"
    if i["no_position"] > 1: en += f". Not counted: {i['no_position']:,} villages whose position our map does not know"; te += f". మా మ్యాప్‌కు స్థానం తెలియని {i['no_position']:,} గ్రామాలను ఇందులో లెక్కించలేదు"
    return {"en": en + ".", "te": te + "."}
