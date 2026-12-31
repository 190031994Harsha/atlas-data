"""Rivers, coast, hills, capital, water, crops: seven tours. Pages read for the figures that no file holds stand behind the figure."""
from tours import ABS, CENSUS, CROP, DDP, GIS, IGC, MO, SES, WIKI, district, figure, item, percent, problem, read, step, tour

year24 = "2024-03-31"

krishna = tour("krishna", ("The Krishna: who drinks it?", "కృష్ణా నది: నీళ్లు ఎవరికి?"),
    ("Down the river to a surprising answer.", "నది వెంట వెళ్దాం; చివర ఆశ్చర్యపరిచే జవాబు ఉంది."),
    step([78.88, 16.08], 12, 45, 20, ("Into the gorge", "లోయలోకి"),
         ("Who drinks the water of the Krishna? Follow the river out of the Nallamala hills: one answer is a big city that it never touches.",
          "కృష్ణా నీళ్లు ఎవరు తాగుతారు? నల్లమల కొండల నుంచి నది వెంట రండి. జవాబుల్లో ఒకటి, ఆ నది ఎప్పుడూ తాకని ఒక పెద్ద నగరం."), [WIKI], spot="wd:Q2767976"),
    step([78.897, 16.0867], 14.3, 55, 40, ("The high wall", "ఎత్తైన గోడ"),
         ("Find the thin line across the river: that is Srisailam Dam. It is 145 m high, more than a building of 40 floors.",
          "నదికి అడ్డంగా ఉన్న సన్నని గీతను కనుక్కోండి: అదే శ్రీశైలం డ్యామ్. దాని ఎత్తు 145 మీటర్లు, అంటే 40 అంతస్తుల భవనం కంటే ఎక్కువ."), [WIKI], spot="o:w135953153"),
    step([79.29, 16.555], 11.8, 45, -10, ("Twelve years of work", "పన్నెండేళ్ల పని"),
         ("People built Nagarjuna Sagar Dam from 1955 to 1967. It stands on the line between two states, and canals leave it on both sides.",
          "నాగార్జున సాగర్ డ్యామ్‌ను 1955 నుంచి 1967 వరకు కట్టారు. అది రెండు రాష్ట్రాల సరిహద్దులో ఉంది; రెండు వైపులా కాలువలు బయలుదేరతాయి."), [WIKI], spot="o:w101362710"),
    step([80.605, 16.503], 13.7, 50, 0, ("Water, then sand", "ఇటు నీళ్లు, అటు ఇసుక"),
         ("At Vijayawada, Prakasam Barrage holds the river back: green water on one side, pale sand on the other. Look for the canals that start beside it.",
          "విజయవాడలో ప్రకాశం బ్యారేజీ నదిని ఆపుతుంది: ఒక వైపు ఆకుపచ్చని నీళ్లు, మరో వైపు లేత ఇసుక. దాని పక్కనే మొదలయ్యే కాలువలను వెతకండి."), ["src:osm", "src:sentinel-2", WIKI], spot="o:w146363785"),
    step([81.0, 16.25], 10.3, 40, -20, ("Fields that drink", "నీళ్లు తాగే పొలాలు"),
         (f"The biggest drinkers are not people but fields. In Krishna district {district('Krishna', 'irrigated_share', year24):g}% of the sown land was irrigated in 2023-24: it did not live on rain alone.",
          f"ఎక్కువ నీళ్లు తాగేది మనుషులు కాదు, పొలాలు. 2023-24లో కృష్ణా జిల్లాలో సాగు చేసిన భూమిలో {district('Krishna', 'irrigated_share', year24):g}%కు సాగునీరు అందింది: అది వానపైనే ఆధారపడలేదు."), [ABS]),
    step([79.62, 14.33], 11.3, 45, 10, ("The surprising answer", "ఆశ్చర్యపరిచే జవాబు"),
         ("The city is Chennai: from Kandaleru lake, Krishna water goes on to Tamil Nadu, where the river does not flow. Where does the water in your glass come from?",
          "ఆ నగరం చెన్నై. కృష్ణా నది తమిళనాడులో ప్రవహించదు; అయినా కండలేరు జలాశయం నుంచి కృష్ణా నీళ్లు అక్కడికి వెళ్తాయి. మీ గ్లాసులోని నీళ్లు ఎక్కడి నుంచి వస్తాయి?"), [WIKI], spot="wd:Q6361260"))

godavari = tour("godavari", ("Down the Godavari", "గోదావరి వెంట"),
    ("From the hills to the sea: where does the river end?", "కొండల నుంచి సముద్రం దాకా: నది ఎక్కడ ముగుస్తుంది?"),
    step([81.5, 17.45], 10.5, 45, 20, ("The long way round", "చుట్టూ తిరిగిన దారి"),
         ("The Godavari begins only 80 km from the Arabian Sea, yet it runs 1,465 km to the other side of India. Where does it end?",
          "గోదావరి పుట్టిన చోటు నుంచి అరేబియా సముద్రం 80 కిలోమీటర్లే, కానీ నది 1,465 కిలోమీటర్లు ప్రవహించి దేశం అవతలి వైపుకు వెళ్తుంది. అది ఎక్కడ ముగుస్తుంది?"), [WIKI], spot="o:r9282307"),
    step([81.65, 17.275], 13, 50, -10, ("A dam grows", "డ్యామ్ కడుతున్నారు"),
         (f"Polavaram dam is under construction. The central report says {percent('polavaram', '2026-11', MO)}% done in November 2026; the state's survey said 53.47% overall in December 2024: 77% for the works alone, 23% “considering Land Acquisition and Rehabilitation & Resettlement”.",
          f"పోలవరం డ్యామ్ నిర్మాణంలో ఉంది. కేంద్ర నివేదిక: 2026 నవంబర్ నాటికి {percent('polavaram', '2026-11', MO)}% పూర్తి; రాష్ట్ర సర్వే ప్రకారం 2024 డిసెంబర్‌కు మొత్తం 53.47%: పనులు మాత్రమే 77%, “భూసేకరణ, పునరావాసాన్ని లెక్కలోకి తీసుకుంటే” 23%."), [MO, SES], ["projects"], "p:polavaram"),
    step([81.635, 17.2177], 13.6, 40, 0, ("A temple midstream", "నది మధ్యలో గుడి"),
         ("Find the tiny island in the blue-green water. A temple of Veerabhadra stands on it; the place is called Pattiseema.",
          "నీలి ఆకుపచ్చ నీళ్లలో ఉన్న చిన్న దీవిని కనుక్కోండి. దానిపై వీరభద్ర స్వామి ఆలయం ఉంది; ఆ చోటి పేరు పట్టిసీమ."), [WIKI], spot="o:n4294978201"),
    step([81.755, 17.004], 14.2, 50, 10, ("Bridges side by side", "పక్కపక్కనే వంతెనలు"),
         ("Count the lines across the river at Rajamahendravaram. Havelock Bridge is the oldest railway bridge here, and no train uses it any more.",
          "రాజమహేంద్రవరంలో నదిని దాటే గీతలను లెక్కపెట్టండి. ఇక్కడి రైలు వంతెనల్లో హేవలాక్ వంతెన అన్నిటికంటే పాతది; ఇప్పుడు దానిపై రైళ్లు నడవవు."), [WIKI], spot="wd:Q15263787"),
    step([81.765, 16.93], 12.7, 45, 0, ("The river splits", "నది చీలుతుంది"),
         ("At Dowleswaram a barrage has stood since 1852, rebuilt since then; it waters the delta. See how the river splits right below it.",
          "ధవళేశ్వరంలో 1852 నుంచి ఆనకట్ట ఉంది; తర్వాత దాన్ని మళ్లీ కట్టారు. అది డెల్టాకు నీళ్లు ఇస్తుంది. దాని దిగువనే నది ఎలా చీలిందో చూడండి."), [WIKI], spot="wd:Q5302740"),
    step([82.0, 16.62], 10, 40, -15, ("Many ends", "ఎన్నో ముగింపులు"),
         ("It does not end at one point: it splits into two big branches and five smaller ones, with green Konaseema between them. Which one would you follow?",
          "నది ఒక్క చోట ముగియదు. అది రెండు పెద్ద పాయలుగా, ఐదు చిన్న పాయలుగా చీలుతుంది; వాటి మధ్య పచ్చని కోనసీమ ఉంది. మీరైతే ఏ పాయ వెంట వెళ్తారు?"), [WIKI], spot="o:r12896752"))

# Kilometres of coast from 1990 to 2021 as the Economic Survey 2024-25 gives them (read for this tour on 23 December 2026). out/problems holds the shares of the newer survey, up to 2022.
lost, gained, same, kkd, kri = 264, 551, 203, 57.4, 59.5
coast = tour("coast", ("A coast that moves", "కదిలే తీరం"), ("Where the sea takes land, and where it gives some back.", "సముద్రం ఎక్కడ నేలను తీసుకుంటుందో, ఎక్కడ కొంత తిరిగి ఇస్తుందో చూద్దాం."),
    step([81.6, 16.2], 7.1, 25, -20, ("Always the same?", "ఎప్పుడూ ఒకేలా ఉంటుందా?"),
         ("On a map the coast is a fixed line. But does it really stay where it is?",
          "మ్యాప్‌లో తీరం ఒక కదలని గీత. కానీ అది నిజంగా ఉన్న చోటే ఉంటుందా?"), [SES], ["problems"]),
    step([82.34, 16.92], 11.3, 45, 0, ("A strip of sand", "ఇసుక పట్టీ"),
         ("Find the thin strip of sand that closes in the bay of Kakinada. It is about 18 km long, and olive ridley sea turtles nest there from January to March.",
          "కాకినాడ అఖాతాన్ని మూసే సన్నని ఇసుక పట్టీని కనుక్కోండి. దాని పొడవు సుమారు 18 కిలోమీటర్లు. జనవరి నుంచి మార్చి వరకు ఆలివ్ రిడ్లీ సముద్ర తాబేళ్లు అక్కడ గూడు చేసి గుడ్లు పెడతాయి."), [WIKI], spot="o:r14697169"),
    step([82.33, 17.08], 12, 50, -30, ("Here the sea takes", "ఇక్కడ సముద్రం తీసుకుంటుంది"),
         (f"Between 1990 and 2021, {kkd:g} km of the coast of Kakinada district lost land. To walk that far takes about {round(kkd / 4)} hours without a rest.",
          f"1990 నుంచి 2021 వరకు కాకినాడ జిల్లాలో {kkd:g} కిలోమీటర్ల తీరం కోతకు గురైంది. అంత దూరం ఆగకుండా నడవడానికి సుమారు {round(kkd / 4)} గంటలు పడుతుంది."), [SES], ["problems"]),
    step([81.234, 16.242], 12.3, 50, -30, ("The longest loss", "అన్నిటికంటే పొడవైన కోత"),
         (f"In Krishna district {kri:g} km of coast lost land in those years, more than in any other district. The first lighthouse on this beach was built in 1858.",
          f"ఆ ఏళ్లలో కృష్ణా జిల్లాలో {kri:g} కిలోమీటర్ల తీరం కోతకు గురైంది; మరే జిల్లాలోనూ ఇంత తీరం కోతకు గురికాలేదు. ఈ బీచ్‌లో మొదటి దీపస్తంభం 1858లో కట్టారు."), [SES, WIKI], ["problems"], "wd:Q57516765"),
    step([80.075, 14.8076], 13, 45, -20, ("Walls for boats", "పడవల కోసం గోడలు"),
         (f"Find the straight walls at the river mouth of Juvvaladinne. The fishing harbour here was promised for March 2023; in June 2026 a press report called it {percent('juvvaladinne-fishing-harbour', '2026-06', 'src:o-etvbharat-com-0a9880')}% ready.",
          f"జువ్వలదిన్నె దగ్గర నది సముద్రంలో కలిసే చోట తిన్నని గోడలను కనుక్కోండి. ఈ ఫిషింగ్ హార్బర్‌కు చెప్పిన గడువు 2023 మార్చి; 2026 జూన్ నాటికి {percent('juvvaladinne-fishing-harbour', '2026-06', 'src:o-etvbharat-com-0a9880')}% పూర్తయిందని ఒక పత్రికా వార్త."), [SES, "src:o-etvbharat-com-0a9880"], ["projects"], "p:juvvaladinne-fishing-harbour"),
    step([81.2, 15.9], 7.3, 30, 25, ("The line moves", "గీత కదులుతుంది"),
         (f"No, it moves: from 1990 to 2021 the sea took land along {lost} km, {gained} km gained land and only {same} km stayed the same. How will this line look when you are old?",
          f"లేదు, అది కదులుతుంది. 1990 నుంచి 2021 వరకు {lost} కిలోమీటర్ల తీరం కోతకు గురైంది, {gained} కిలోమీటర్ల తీరంలో నేల పెరిగింది, {same} కిలోమీటర్లు మాత్రమే మారలేదు. మీకు వయసు మళ్లాక ఈ గీత ఎలా ఉంటుంది?"), [SES], ["problems"]))
assert item("juvvaladinne-fishing-harbour")["target"]["first_target"] == "2023-03"

rail = percent("kottavalasa-koraput-doubling", "2026-11", MO)
assert item("kottavalasa-koraput-doubling")["target"]["first_target"] == "2022-03"
wood, wood_all = district("Alluri Sitharama Raju", "forest_share", year24), figure("state/28", "forest_share", year24)
ghats = tour("ghats", ("Up into the Ghats", "తూర్పు కనుమల పైకి"), ("Caves, coffee, forest and a cold morning.", "గుహలు, కాఫీ, అడవి, ఒక చల్లని ఉదయం."),
    step([82.85, 18.05], 9, 45, 20, ("Ever cold here?", "ఇక్కడ చలి ఉంటుందా?"),
         ("Is it ever really cold in Andhra Pradesh? Climb with us from the plain into the Eastern Ghats; the pale threads you see are valleys between the hills.",
          "ఆంధ్రప్రదేశ్‌లో నిజంగా చలి వేస్తుందా? మైదానం నుంచి తూర్పు కనుమలు ఎక్కుదాం రండి; లేత దారాల్లా కనిపించేవి కొండల మధ్య లోయలు."), ["src:sentinel-2", WIKI]),
    step([83.039, 18.281], 12.6, 55, -20, ("Work of water drops", "నీటి చుక్కల పని"),
         ("Water made the Borra caves under these hills, drop by drop. Some stone icicles hang 3.5 m down, twice as long as a grown person.",
          "ఈ కొండల కింద బొర్రా గుహలను నీళ్లు చుక్క చుక్కగా చేశాయి. కొన్ని రాతి ఊడలు 3.5 మీటర్లు వేలాడుతాయి, అంటే పెద్దవారి ఎత్తుకు రెండింతలు."), [WIKI], spot="o:n11392493324"),
    step([82.95, 18.25], 11.3, 55, 30, ("Trains climb too", "రైలు కూడా ఎక్కుతుంది"),
         (f"A railway climbs these hills, and it is getting a second track, 189 km long. First promised for March 2022, it was {rail}% ready in November 2026.",
          f"ఈ కొండల మీదికి రైలు మార్గం ఉంది; దానికి 189 కిలోమీటర్ల రెండో లైన్ వేస్తున్నారు. మొదటి గడువు 2022 మార్చి; 2026 నవంబర్‌కు {rail}% పూర్తయింది."), [MO, WIKI], spot="p:kottavalasa-koraput-doubling"),
    step([82.87, 18.33], 11.7, 50, 0, ("The coffee valley", "కాఫీ లోయ"),
         ("Find the light valley floor between dark green hills: this is Araku. Coffee grows in the gardens here.",
          "ముదురు ఆకుపచ్చ కొండల మధ్య లేత రంగు లోయను కనుక్కోండి: ఇదే అరకు. ఇక్కడి తోటల్లో కాఫీ పండుతుంది."), [WIKI], spot="wd:Q3536505"),
    step([82.5, 17.95], 10.3, 50, 20, ("More forest than field", "పొలాల కంటే అడవే ఎక్కువ"),
         (f"In Alluri Sitharama Raju district forest covered {wood:g}% of the land in 2024. In the whole state it was {wood_all:g}%.",
          f"2024లో అల్లూరి సీతారామరాజు జిల్లాలో {wood:g}% నేల అడవే. మొత్తం రాష్ట్రంలో అది {wood_all:g}%."), [ABS]),
    step([82.4927, 17.8182], 12, 55, -20, ("Yes, very cold", "అవును, చాలా చలి"),
         ("Yes, it can be cold: the village of Lambasingi is known for cold winter mornings and mist. What would you pack for a January morning here?",
          "అవును, చలి ఉంటుంది: లంబసింగి గ్రామం శీతాకాలపు చల్లని ఉదయాలకు, పొగమంచుకు ప్రసిద్ధి. జనవరిలో ఒక ఉదయం ఇక్కడ గడపాలంటే మీరు ఏం తెచ్చుకుంటారు?"), [WIKI], spot="o:n3085811995"))

ps = [f["properties"] for f in read("projects/capital/theme_cities.geojson")["features"]]
jobs = sum(p["jobs"] for p in ps) / 1e5
bza = figure("town/" + next(u["id"][2:] for u in read("units/towns.json")["units"] if u["name"]["en"] == "Vijayawada"), "population_2011", "2011-03-01") / 1e5
assert jobs > bza and "152 plots on 6.77 km²" in item("amaravati-government-complex")["today"]["en"]      # 217 km²: src:apcrda-gis, read on 23 December 2026
line, core = item("amaravati-railway"), item("amaravati-government-complex")["at"]
assert line["status"] == "preparation"
amaravati = tour("amaravati", ("Amaravati, today and planned", "అమరావతి: నేడు, ప్రణాళిక"), ("What stands, what is approved, what is only a plan.", "ఏది ఉంది, ఏది ఆమోదించారు, ఏది ప్రణాళిక మాత్రమే."),
    step([80.53, 16.51], 11.2, 45, 0, ("Lines on the land", "నేల మీద గీతలు"),
         ("What does a capital look like before it is finished? It is planned on 217 km² beside the Krishna: find the grid of straight lines.",
          "పూర్తి కాకముందు రాజధాని ఎలా ఉంటుంది? దీన్ని కృష్ణా నది పక్కన 217 చదరపు కిలోమీటర్లలో కట్టాలనేది ప్రణాళిక. తిన్నని గీతల గడులను కనుక్కోండి."), [GIS, "src:sentinel-2"], spot="p:amaravati-capital-city"),
    step([80.5149, 16.5133], 15, 50, -20, ("In use today", "ఇప్పుడు వాడుతున్నవి"),
         ("The Assembly and the Secretariat already have a home here. These buildings are interim, that is, meant for the time until the final ones stand.",
          "శాసనసభ, సచివాలయం ఇప్పటికే ఇక్కడ ఉన్నాయి. ఇవి తాత్కాలిక భవనాలు, అంటే శాశ్వత భవనాలు వచ్చే వరకు వాడేవి."), [IGC]),
    step(core, 14, 58, -20, ("Glass boxes", "గాజు పెట్టెలు"),
         ("Now the plan: 152 plots on 6.77 km², room for more than 900 football fields. The glass boxes show how much the rules allow, not a design.",
          "ఇప్పుడు ప్రణాళిక చూద్దాం: 6.77 చదరపు కిలోమీటర్లలో 152 ప్లాట్లు; అందులో 900కు పైగా ఫుట్‌బాల్ మైదానాలు పడతాయి. నిబంధనల ప్రకారం ఎంత వరకు కట్టవచ్చో గాజు పెట్టెలు చూపుతాయి; అవి డిజైన్ కాదు."), [GIS], ["projects-capital"], "p:amaravati-government-complex", 2035),
    step([80.52, 16.5], 11.4, 40, 35, ("Nine planned cities", "ప్రణాళికలో తొమ్మిది నగరాలు"),
         (f"Nine theme cities are planned, with {jobs:.2f} lakh jobs. That is more than all the people Vijayawada had in 2011, but it is a plan, not a count.",
          f"తొమ్మిది థీమ్ నగరాలు, {jobs:.2f} లక్షల ఉద్యోగాలు ప్రణాళికలో ఉన్నాయి. ఇది 2011లో విజయవాడ మొత్తం జనాభా కంటే ఎక్కువ; కానీ ఇది ప్రణాళిక, లెక్కించిన సంఖ్య కాదు."), [GIS, CENSUS], ["projects-capital"], year=2035),
    step(line["at"], 10.6, 35, 0, ("Rails not laid yet", "ఇంకా వేయని పట్టాలు"),
         (f"A new railway of 57 km to Amaravati is approved. The report of November 2026 gives {percent('amaravati-railway', '2026-11', MO)}% physical progress, so do not look for the rails yet.",
          f"అమరావతికి 57 కిలోమీటర్ల కొత్త రైలు మార్గానికి ఆమోదం ఉంది. 2026 నవంబర్ నివేదికలో భౌతిక పని {percent('amaravati-railway', '2026-11', MO)}%; కాబట్టి ఇప్పుడే పట్టాల కోసం వెతకకండి."), [MO], ["projects"], "p:amaravati-railway"),
    step([80.53, 16.51], 11.6, 55, -40, ("Three different things", "మూడు వేర్వేరు విషయాలు"),
         ("So a growing capital is three things at once: some of it in use, some approved, some only planned. Which two of them are easy to mix up?",
          "అంటే, పెరుగుతున్న రాజధానిలో మూడు రకాలు ఒకేసారి ఉంటాయి: కొన్ని వాడుకలో ఉన్నవి, కొన్ని ఆమోదించినవి, కొన్ని ప్రణాళికలో మాత్రమే ఉన్నవి. వీటిలో ఏ రెండింటిని ఒకటే అనుకోవడం సులభం?"), [GIS, MO]))

dry, wet = district("Ananthapuramu", "rainfall", "2024-05-31"), district("Krishna", "rainfall", "2024-05-31")
assert 2.7 < wet / dry < 3
over = problem("x:groundwater-over-used", "mandals_over_exploited_2024")
rayalaseema = tour("rayalaseema", ("Rayalaseema: every drop counts", "రాయలసీమ: ప్రతి చుక్కా విలువైనదే"), ("Where does water come from when rain does not?", "వాన రాకపోతే నీళ్లు ఎక్కడి నుంచి వస్తాయి?"),
    step([77.6, 14.7], 9.5, 40, 0, ("When rain stays away", "వాన రానప్పుడు"),
         (f"From June 2023 to May 2024 Anantapur district got {dry:g} mm of rain, Krishna district {wet:,.0f} mm, nearly three times as much. Where does water come from when rain does not?",
          f"2023 జూన్ నుంచి 2024 మే వరకు అనంతపురం జిల్లాలో {dry:g} మిల్లీమీటర్ల వాన పడింది. కృష్ణా జిల్లాలో {wet:,.0f} మిల్లీమీటర్లు పడింది, అంటే దాదాపు మూడింతలు. వాన రాకపోతే నీళ్లు ఎక్కడి నుంచి వస్తాయి?"), [ABS]),
    step([77.8, 14.185], 12, 50, 10, ("A wall for rain", "వాన కోసం ఒక గట్టు"),
         ("Find the long wall that holds this lake back. It is a tank: people made it to catch rain and streams, so in a dry year it can stay empty.",
          "ఈ నీళ్లను ఆపే పొడవైన గట్టును కనుక్కోండి. ఇది చెరువు: వాన నీళ్లు, వాగుల నీళ్లు పట్టడానికి మనుషులు కట్టారు. అందుకే వానలు లేని ఏడాది అది ఖాళీగా ఉండవచ్చు."), [CROP, "src:sentinel-2"]),
    step([77.55, 14.6], 11, 45, -20, ("Water from below", "నేల కింది నీళ్లు"),
         (f"Many fields here drink from wells. In 2023-24, in {over} of the state's 679 mandals more water was pumped up than came back in a year.",
          f"ఇక్కడ చాలా పొలాలకు నీళ్లు బావుల నుంచి వస్తాయి. 2023-24లో రాష్ట్రంలోని 679 మండలాల్లో {over} చోట్ల, ఏడాదిలో తిరిగి చేరిన దాని కంటే ఎక్కువ నీళ్లు తోడారు."), [CROP, SES]),
    step([78.28, 14.83], 11, 45, 20, ("Two lakes, one thread", "రెండు జలాశయాలు, ఒక దారం"),
         ("Find the two lakes joined by a narrow green thread. The thread is the Penna in the gorge of Gandikota, with a dam above it and a dam below.",
          "సన్నని ఆకుపచ్చ దారం కలిపిన రెండు జలాశయాలను కనుక్కోండి. ఆ దారం గండికోట లోయలోని పెన్నా నది; దానికి ఎగువన ఒక డ్యామ్, దిగువన ఒక డ్యామ్ ఉన్నాయి."), [WIKI], spot="o:n4523313979"),
    step([78.35, 15.92], 10.5, 40, -10, ("Water from far away", "దూరం నుంచి నీళ్లు"),
         ("This is the lake of Srisailam, filled by the Krishna. The state counts 33 projects against drought in Rayalaseema, for 8.08 lakh acres of newly watered land: a goal, not yet a result.",
          "ఇది కృష్ణా నది నింపే శ్రీశైలం జలాశయం. రాయలసీమలో కరువును ఎదుర్కోవడానికి 33 ప్రాజెక్టులు ఉన్నాయని, వాటితో కొత్తగా 8.08 లక్షల ఎకరాలకు నీళ్లు అందుతాయని రాష్ట్రం లెక్క. ఇది లక్ష్యం, ఇంకా ఫలితం కాదు."), [SES, WIKI]),
    step([78.1, 14.8], 8.3, 30, 0, ("Four answers", "నాలుగు జవాబులు"),
         ("So the answer is: from tanks, from wells, from dams, and from a river far away. All four need rain somewhere; how do you save water at home?",
          "కాబట్టి జవాబు: చెరువులు, బావులు, డ్యామ్‌లు, దూరంగా ఉన్న ఒక నది. ఈ నాలుగింటికీ ఎక్కడో ఒక చోట వాన కావాలి; మీ ఇంట్లో నీళ్లు ఎలా ఆదా చేస్తారు?"), [CROP, SES]))

# Season and Crop Report 2024-25: 5.1.1 paddy, 5.16.1 chillies, 5.18(a) groundnut. Survey 2024-25: 5.6 shrimp, chapter 5 coconuts, chapter on tribal welfare (coffee).
nuts = 1709e6 / figure("state/28", "population", "2025-10-01")
assert 31.5 < nuts < 32.5
crops = tour("crops", ("What Andhra grows", "ఆంధ్రాలో ఏం పండుతుంది?"), ("From ponds to hills: guess the biggest crop.", "చెరువుల నుంచి కొండల దాకా: అన్నిటికంటే పెద్ద పంట ఏదో ఊహించండి."),
    step([80.6, 16.1], 7, 25, 0, ("Make a guess", "ఊహించండి"),
         ("Which crop takes the most land in Andhra Pradesh: chillies, groundnut or paddy? Guess now; the last stop tells you.",
          "ఆంధ్రప్రదేశ్‌లో అన్నిటికంటే ఎక్కువ నేలలో పండే పంట ఏది: మిర్చి, వేరుశనగ, వరి? ఇప్పుడే ఊహించండి; జవాబు చివరి చోట వస్తుంది."), [CROP]),
    step([81.35, 16.6], 12.2, 45, 10, ("Farms made of water", "నీళ్లతో చేసిన పొలాలు"),
         ("Look for dark squares packed side by side: many of them are ponds. Of all the shrimp India sells abroad, 31% comes from Andhra Pradesh, says the survey of 2024-25.",
          "పక్కపక్కనే ఉన్న ముదురు రంగు గడులను వెతకండి: వాటిలో చాలా గడులు చెరువులు. దేశం విదేశాలకు అమ్మే రొయ్యల్లో 31% ఆంధ్రప్రదేశ్‌వే అని 2024-25 సర్వే చెబుతోంది."), [SES]),
    step([82.0, 16.6], 11, 45, -20, ("Coconuts for everyone", "అందరికీ కొబ్బరికాయలు"),
         ("Konaseema is green with coconut groves. The state grows 1,709 million nuts a year, says the survey of 2024-25: about 32 for each person who lives here.",
          "కోనసీమ కొబ్బరి తోటలతో పచ్చగా ఉంటుంది. రాష్ట్రంలో ఏడాదికి 170.9 కోట్ల కొబ్బరికాయలు పండుతాయని 2024-25 సర్వే చెబుతోంది. అంటే రాష్ట్రంలో ఉండే ఒక్కొక్కరికీ సుమారు 32 కాయలు."), [SES, DDP, WIKI], spot="o:r12896752"),
    step([82.87, 18.33], 11.7, 50, 20, ("Coffee in the hills", "కొండల్లో కాఫీ"),
         ("High up at Araku it is coffee. In 2024-25 the tribal cooperative GCC wanted to collect 2,000 tonnes of raw beans from the growers.",
          "ఎత్తైన అరకులో కాఫీ పండుతుంది. 2024-25లో గిరిజన సహకార సంస్థ జీసీసీ రైతుల నుంచి 2,000 టన్నుల పచ్చి కాఫీ గింజలు సేకరించాలనుకుంది."), [SES, WIKI], spot="wd:Q3536505"),
    step([77.95, 15.7], 10.5, 45, 0, ("Not where you think", "మీరు అనుకున్న చోట కాదు"),
         ("Guntur is famous for chillies. But in 2024-25 Kurnool district had the most land under them, 23.66% of the state's chilli fields.",
          "మిర్చి అంటే గుంటూరు గుర్తొస్తుంది. కానీ 2024-25లో మిర్చి అన్నిటికంటే ఎక్కువ నేలలో వేసింది కర్నూలు జిల్లాలో: రాష్ట్రంలోని మిర్చి పొలాల్లో 23.66% అక్కడే ఉన్నాయి."), [CROP, WIKI]),
    step([77.45, 14.6], 10.6, 45, -20, ("Groundnut in red soil", "ఎర్ర నేలలో వేరుశనగ"),
         ("Red-brown land with green dots: this is Anantapur. Five districts, this one among them, held 87.5% of the state's groundnut land in 2024-25.",
          "ఎర్ర గోధుమ రంగు నేల, మధ్యలో ఆకుపచ్చ చుక్కలు: ఇది అనంతపురం. 2024-25లో రాష్ట్రంలోని వేరుశనగ సాగులో 87.5% ఐదు జిల్లాల్లోనే ఉంది; వాటిలో ఇది ఒకటి."), [CROP]),
    step([81.55, 16.6], 11, 45, 10, ("The winner is paddy", "గెలిచింది వరి"),
         ("Paddy wins: in 2024-25 it took 30.89% of all cropped land, nearly one field in three, and West Godavari grew more than any other district. What on your plate came from these stops?",
          "గెలిచింది వరి. 2024-25లో మొత్తం సాగు భూమిలో 30.89% వరి పొలాలే, అంటే దాదాపు మూడు పొలాల్లో ఒకటి. అన్నిటికంటే ఎక్కువ వరి పండించిన జిల్లా పశ్చిమ గోదావరి. మీ కంచంలో ఉన్నవాటిలో ఏవి ఈ చోట్ల నుంచి వచ్చాయి?"), [CROP]))

LAND = (krishna, godavari, coast, ghats, amaravati, rayalaseema, crops)
