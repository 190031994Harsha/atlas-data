# 27 towns: one file each, `<slug>.json`

`python pipelines/towns/cities/dossier.py TILES OUT` lists what the open map knows of each town. A person (or helper) chooses and writes `<slug>.json`.
`python pipelines/towns/cities/build.py [--roads FOLDER] [slug ...]` checks it and writes `out/cities/<code>.json`, `out/tours/city-<slug>.json`, `out/cities/index.json`; with `--join` also
published heights in `out/towns/fixes.json` (ids `c-...`), the places in `out/search/`, and the sources of the tours in `sources.csv` (ids `src:city-...`). Run it again after every build of `out/search`.

```json
{"places": [{"id": "o:w123", "en": "Head Post Office", "te": "...", "k": "office", "at": [78.0, 15.0], "about": {"en": "", "te": ""}, "page": 0}],
 "quarters": [{"en": "", "te": "", "at": [78.0, 15.0]}],
 "tall": [{"en": "", "at": [[78.0, 15.0]], "floors": 7, "as_of": "2026", "page": 0}],
 "facts": [{"en": "", "te": "", "as_of": "2011", "kind": "official", "page": 0}],
 "projects": ["p:..."],
 "tour": [{"title": {"en": "", "te": ""}, "text": {"en": "", "te": ""}, "at": [78.0, 15.0], "zoom": 15.6, "pitch": 58, "bearing": 0, "hour": 12, "spot": "o:w123", "pages": [0]}],
 "ride": {"via": [[78.0, 15.0], [78.01, 15.0]], "say": [{"at": [78.0, 15.0], "en": "", "te": ""}]},
 "pages": [{"title": "", "publisher": "", "url": "https://...", "opened": "2026-12-31"}],
 "mistakes": [{"for": "near", "at": [78.0, 15.0], "what": ""}]}
```
- `id`: of the open map (`o:n`, `o:w`, `o:r`, `ov:`), of a sight (`wd:Q1`), of a model (`l:name`) or, only if the map does not know the place but an opened page or the picture proves it, `c:<slug>-<name>`.
- `k`: `rail, bus, road, circle, worship, sight, water, park, stadium, learn, health, office, market, hall, work`. `circle` = a crossing by which people find their way.
- `te` may be missing; then the English name stands. `about`: at most one sentence, only with a `page`.
- `page`: number in `pages`, or an id of `sources.csv` such as `"src:osm"`. A page counts only if it was opened.
- `tall`: only named houses that the public uses or offices, malls, hotels, hospitals; no homes. `floors` or `height` (m) published on the page. `"measured": true` with `height` = from the satellite, without `page`.
- `mistakes`: faults of the general program (`for`: near, tiles, far, landmarks2, telugu); not published in `out/`.

Heights of the streets of a ride: `heights.py` -> `heights.json` (run it after changing a ride).
