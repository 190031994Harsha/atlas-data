# ask: small files for "ask the atlas"
`near.py` writes `out/ask/near/<what>.json` for beach, temple, airport, port, school, college, bank, post, hotel, market, shop, park, museum, and `out/ask/near/index.json`.
A kind over 250 KB is cut into one-degree cells `near/<what>/<floor lon>_<floor lat>.json`; look into the 3 x 3 cells around the visitor, but only at those the index lists.
Row: `[lon, lat, en, te, id]`. `alias.py` writes `out/ask/alias.json` (`[other name, id]`) from the hand-made list `aliases.psv`; every id is checked.

    pip install pmtiles mapbox-vector-tile osmium pyyaml
    python tools/release.py get OWNER/REPO tiles places.pmtiles work && python tools/release.py get OWNER/REPO tiles ap.osm.pbf work
    python -m pipelines.ask.near work/places.pmtiles work/ap.osm.pbf      # 10 seconds
    python -m pipelines.ask.alias                                         # only the names
    python -m pipelines.ask.more                                          # after a change in out/cities, out/india, out/projects/capital
    python -m unittest pipelines.ask.test_near

Rules: a place needs a word in its name (or a tag of OpenStreetMap) that fits its kind; the lists stand at the top of `near.py`. Temples: tagged Hindu, or a safe word and no
word of another religion. Airports and ports are lists of ids, chosen one by one. Cash machines, driving schools, hostels, gold loans and bare names of persons are left out.
Everything runs through the no-label filter again. Kinds that travel already has (hospital, fuel, charger, police, station, bus, food, rest, toll) are in `out/travel/along/`.

`more.py` writes `out/ask/more.json`: names the search files do not hold (sights and big projects of India, land given to institutions and the theme cities in the capital, quarters of the towns `qu:<town>-<number>`, main stations and bus stands). Other names in common use stand in `more.psv`.
