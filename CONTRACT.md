# Data contract

This file is the agreement between the data builders (`atlas-data`) and the app (`atlas`). It lets several builders
work at the same time. Do not change a field that exists. To add something, add an optional field, describe it here in
the section "Additions", and say so in your status file.

## 1. Identifiers
Codes come from the Local Government Directory (LGD).

| Thing | Form | Example |
|---|---|---|
| State or union territory | `s:<lgd state code>` | `s:28` (Andhra Pradesh) |
| District | `d:<lgd district code>` | |
| Mandal | `m:<lgd subdistrict code>` | |
| Village | `v:<lgd village code>` | |
| Town with a municipal body | `t:<lgd urban body code>` | |
| Project | `p:<slug>` | `p:polavaram` |
| Problem | `x:<slug>` | `x:uddanam-kidney-disease` |
| Place of interest | `o:n123`, `o:w123`, `o:r123` (OpenStreetMap), `ov:<id>` (Overture) | |
| Source | `src:<slug>`, listed in `sources.csv` | `src:mospi-2026-10` |

If a unit has no LGD code yet (new mandals), use the code of the newest LGD release; never invent one.
Andhra Pradesh has **28 districts** (since 31 December 2025) and 688 mandals.

Text for people is always `{"en": "...", "te": "..."}`. Telugu may be missing; the app then shows English.
Coordinates are WGS84, longitude first. Dates are ISO (`2026`, `2026-10` or `2026-10-31`). Money is in crore rupees.

## 2. Facts
Every number that a visitor can see is a fact:
```json
{"key": "population", "value": 1234567, "unit": "people", "as_of": "2026-03-01",
 "kind": "official", "source": "src:des-ddp-2025", "note": {"en": "Projection of the state"}, "method": null}
```
`kind`: `measured` (instrument, satellite), `official` (published by a government body), `reported` (press, company),
`estimated` (our own calculation; `method` is then required), `planned` (a target or promise).
No fact without `as_of` and `source`. A value we could not find is left out, never guessed and never zero.

## 3. Sources
`sources.csv`: `id,title,publisher,url,licence,terms_note,retrieved_at,publish`. `publish` is `data` (we may publish the
data set), `figures` (single figures with a link only) or `no`.

## 4. Published files
Small files live in `out/` on `main`. Large tile files are release assets (section 5). Everything the app may load is
listed in `out/catalog.json`.

| File | Content | Written by |
|---|---|---|
| `out/catalog.d/<builder>.json` | the builder's own list of layers and files; `tools/catalog.py` joins them into `out/catalog.json` | everyone |
| `out/units/states.json`, `districts.json`, `mandals.json`, `towns.json` | id, names, parent, centre `[lon,lat]`, bbox, area_km2, headquarters | base |
| `out/units/districts.geojson`, `states.geojson`, `india.geojson` | simplified outlines; `india.geojson` is the Survey of India outline | base |
| `out/search/<shard>.json` | search index (names in English and Telugu, id, centre, kind, rank) | base |
| `out/stats/metrics.json` | list of metrics: key, label, unit, group, levels, as_of, source, better (`high`, `low`, `none`), format | numbers |
| `out/stats/matrix/<level>.json` | `{"metrics": [...], "units": [...], "values": [[...]]}` for colouring, `null` where missing | numbers |
| `out/stats/unit/<level>/<code>.json` | all facts of one unit | numbers |
| `out/projects/index.json` | light list for the map (section 6) | projects |
| `out/projects/item/<slug>.json` | full project | projects |
| `out/projects/india.json` | central projects outside Andhra Pradesh, light list | projects |
| `out/projects/capital/*.geojson` | capital plan layers | projects |
| `out/problems/index.json` | problems (section 7) | projects |
| `out/travel/*.json` | tolls, fuel, chargers, hospitals, rest areas, sights, main-road graph | travel |
| `out/towns/<code>.json` | what the deep-town view needs beyond tiles: centre, view, palette, landmarks, signs | towns |
| branch `live`, `live/<feed>.json` | live feeds (section 8) | live |

No single file in `out/` over 2 MB; split by district or by first letter. JSON without spaces, UTF-8.

## 5. Tile files (PMTiles)
Release assets of tag `tiles` (always the newest) in this repository. The page build copies them to `tiles/`, cut into
pieces, so the app must use its own `PiecesSource`.

| File | Layers and attributes | Zoom |
|---|---|---|
| `base.pmtiles` | Protomaps basemap layers, made from filtered OpenStreetMap data for Andhra Pradesh plus a 30 km rim; the app draws zoom 14 larger | 0 to 14 (until 31 December 2026: 15) |
| `india.pmtiles` | roads, rails, water, places of India, small scale, no borders | 0 to 9 |
| `units.pmtiles` | `district`, `mandal`, `village`, `town`: `id`, `en`, `te` | 4 to 13 |
| `buildings.pmtiles` | `b`: `h` height in decimetres, `a` area m2, `t` type code, `y` first year seen (2016 to 2023), `n` name if public | 13 to 14 |
| `places.pmtiles` | `p`: `id`, `k` category, `en`, `te`, `r` rank 0 to 9 | 5 to 14 |
| `people.pmtiles` | `d`: `n` people per dot (100 000, 10 000, 1 000, 100) | 3 to 12 |
| `trees.pmtiles` | `t`: `h` height in decimetres | 13 to 14 |

Building type codes: 0 unknown, 1 house, 2 apartments, 3 shop, 4 office, 5 industry, 6 school or college, 7 health,
8 worship, 9 government, 10 farm or shed, 11 transport.
Place categories: `food, shop, health, school, college, worship, sight, museum, park, beach, viewpoint, hotel, fuel,
charger, bank, police, post, office, factory, power, water, rail, bus, airport, port, toll, sport, market, other`.
Preview budget for all tile files together: 850 MB.

## 6. Projects
```json
{"id": "p:polavaram", "name": {"en": "", "te": ""}, "kind": "dam", "district": "d:", "mandal": "m:",
 "at": [81.651, 17.289], "position": "exact",
 "status": "construction", "status_as_of": "2026-10-31",
 "progress": [{"date": "2026-10-31", "percent": 86.4, "source": "src:"}],
 "money": [{"crore": 55549, "what": "revised", "as_of": "2026-10", "source": "src:"}],
 "jobs": [{"value": 0, "what": "announced", "source": "src:"}],
 "timeline": [{"date": "2005", "type": "started", "text": {"en": ""}, "source": "src:"}],
 "target": {"date": "2027-06", "first_target": "2019-12", "source": "src:"},
 "today": {"en": "", "te": ""}, "future": {"en": "", "te": "", "source": "src:"},
 "problems": [{"text": {"en": ""}, "source": "src:"}],
 "disagree": [{"topic": {"en": ""}, "views": [{"text": {"en": ""}, "source": "src:"}]}],
 "promoter": "", "shape": null, "model": null, "confidence": "high", "updated": "2026-12-23"}
```
- `kind`: `dam, canal, water, port, airport, road, rail, metro, city, housing, industry, datacentre, it, energy, health,
  education, tourism, farm, other`
- `status`: `announced` (memorandum or speech), `approved` (SIPB, cabinet, sanction), `preparation` (land, clearance,
  tender), `construction`, `partly_operating`, `operating`, `stalled`, `cancelled`. Never merge them. The state's word
  "grounded" is not a status; keep it as a fact with its source.
- `position`: `exact`, `approximate` (village or estate centre), `district` (only the district is known; the app draws it
  in the district card, not as a pin).
- `confidence`: `high` = official or company document opened; `medium` = two independent reports; `low` = one report.
- A light entry in `index.json` has: id, name, kind, status, at, position, district, percent, crore, target, late_months,
  confidence. `late_months` counts from `first_target` if known, else from `target`.
- `shape` is a GeoJSON geometry or a file name in `out/projects/shape/`. `model` is a file name of the app's model library.

## 7. Problems
`id, kind (flood, cyclone, drought, groundwater, water_quality, air, roads, health, land, erosion, power, jobs, prices,
waste, other), name, area (unit ids) or shape, level (1 to 3, with the rule used), since, status (open, easing, solved),
facts[], text, sources[]`. Problems describe places, never persons. No blame without a source that says it.

## 8. Live feeds
```json
{"feed": "alerts", "fetched_at": "2026-12-23T18:00:00Z", "valid_until": "2026-12-23T20:00:00Z",
 "source": "src:sachet", "attribution": "NDMA SACHET", "items": [
 {"id": "", "title": {"en": "", "te": ""}, "text": {"en": ""}, "time": "", "level": 2, "at": [0, 0], "units": ["d:"], "url": ""}]}
```
The app hides a feed after `valid_until` and shows the time of the last good fetch. A failed fetch keeps the old file.

## 9. Never published
Names of private persons, land owners or voters; phone numbers; anything on `rules/no_label.yaml`; boundaries of India
other than the Survey of India outline; text or pictures copied from newspapers (headline, link and source only).

## Additions
(builders write here: date, builder, field, meaning)
- 2026-12-23, buildings, `buildings.pmtiles` layer `b`: `e` = 1 if the height is the median of neighbours of similar size (no usable measurement there; about a fifth of all, mostly small buildings); missing otherwise.
  `t`, `y`, `n` are missing when unknown (read a missing `t` as 0; a missing `y` means "not clear", show such a building in every year).
  `a` is rounded in steps (5 m2 below 100, 10 below 300, 50 below 1,000, 100 below 5,000, then 500). At zoom 13 only buildings of 150 m2 and more.
  Licence of the file: ODbL (Google offers its data under CC BY 4.0 or ODbL; types and names come from OpenStreetMap).
- 2026-12-23, buildings, `buildings-sample.pmtiles`: the same format, only Vijayawada and Amaravati (80.46,16.47 to 80.70,16.56).
- 2026-12-23, base: `units/*.json` are `{"as_of", "source", "method", "units": [...]}`; a unit has `id, name {en, te}, parent, centre, bbox, area_km2, headquarters {en, te}`. Extra
  optional fields: `mandals`, `villages` (counts), `type` (`state`, `ut`; for towns the kind of municipal body), `mandal` (of a town), `note {en, te}`,
  `outline` (id of the unit whose outline is shared: 14 city or hill mandals share 5 outlines and have no `area_km2` of their own),
  `approximate: true` (position not known, `centre` is the middle of the mandal).
- 2026-12-23, base: `units/villages/<district code>.json`: villages of one district, same fields.
- 2026-12-23, base: `units/state_lines.geojson`: only the lines between states, for drawing; the outer line comes from `india.geojson`.
- 2026-12-23, base: `units.pmtiles`, all layers: `p` parent id, `a` area in km2; `mandal` also `with` (ids of the other mandals in a shared outline, comma between them).
- 2026-12-23, base: `search/top.json` (states, districts, mandals, towns) and `search/<first two letters of the sound key>.json`: `{"rows": [[id, en, te, lon, lat, rank, parent, other names with | between]]}`,
  empty fields at the end left out. A builder with own things to find (projects) writes `search/projects.json` in the same form; the search box reads it.
- 2026-12-23, base: `ap.osm.pbf` in the release `tiles`: cleaned OpenStreetMap extract (state plus 30 km, no-label rules applied, no telephone numbers), ODbL. Use this, never a raw extract.
- 2026-12-23, base: `imagery.pmtiles`: own picture mosaic, WebP, 512 px, zoom 7 to 11; the full file to zoom 13 is `imagery-<year>.pmtiles` in the release `imagery`.
- 2026-12-23, buildings, `towns/index.json`: list, largest first (124 urban bodies, `t:x-amaravati`, `t:x-tirumala`): `id, name, type, district, at, view {center, zoom, pitch, bearing}, area_km2,
  bbox, outline` (id of the municipal outline in `units.pmtiles`; the two `t:x-` ids have none), `file, buildings, facts` (population only).
- 2026-12-23, buildings, `towns/<code>.json`: the same plus all `facts`; `floors` (share of buildings by floors, estimated from height), `tall` (buildings of 18 m and more), `types_known` (counts, only where
  OpenStreetMap knows the use), `types_known_share`, `first_seen` (buildings by first year), `palette {date, large_roof[], ground[], pixels, method}` with `{hex, share}` from Sentinel-2 (`large_roof` is the tone of sheds and halls from 400 m2, use it only for industry and large buildings; missing if there are none).
  `area_kind`: `built-up` = connected built-up area drawn by us, `circle` = 8 km around the centre. Numbers belong to that area, NOT to the municipal limit; say so when showing them.
- 2026-12-23, buildings, `towns/areas.geojson`: these areas. `towns/fixes.json`: published floors and heights of tall buildings (`status` built or approved; `at` list of points or null).
- 2026-12-23, buildings, `built.pmtiles`, zoom 6 to 12, layer `c`: points in the middle of cells (48 by 48 in a tile, about 200 m at zoom 12): `a`, `b`, `c` buildings of 2023 already seen in 2016, 2019, 2023 (rounded),
  `r` roofed share of the cell in percent, `q` = 1 where the first year is not trustworthy (then a = b = c; draw no change). Buildings without a clear year count in all three years, so 2016 looks a little too full.
- 2026-12-23, buildings, `towns/houses/{districts,mandals,towns,villages-<district code>}.json`: `columns` and `rows`: `id, b2016, b2019, b2023, share_no_year, roof_ha, no_change`. Say "first seen in pictures of", never "built in".
- 2026-12-23, 16:36 UTC, buildings, sizes in the release `tiles`, all measured, MB: base 247.1, buildings 270.0, buildings-sample 3.9, built 11.0, imagery 52.5, imagery-towns 58.9, india 16.3, people 5.9,
  places 9.0, scenery 4.2, trees 16.6, units 21.8. Together 717 of 850. (`ap.osm.pbf` and `area.geojson` are inputs, not tiles.)

- 2026-12-23, numbers, `stats/metrics.json`: optional `period` {en, te} (what a legend writes beside the colours, for example "2025-26, first advance
  estimate"), `kind`, `method`, `scope` (`"india"`: the metric belongs to `matrix/state.json`, its key starts with `s_`). `levels: []` = card only.
- 2026-12-23, numbers, `stats/unit/village/<mandal code>.json`: all villages of one mandal as a table instead of facts: `village_metrics` (keys of
  `metrics.json`, where unit, date, source and kind are) and `villages` {village code: values in the same order, `null` = no data}; `facts` is empty.
- 2026-12-23, numbers, `stats/metrics.json`: optional `sources_by_level` {level: [source ids]} where a level has other sources than `source`.
- 2026-12-23, numbers, `stats/years/<level>.json`: `{"years": [...], "units": [...], "values": [[...]], "source", "kind", "method"}`: population through time.
- 2026-12-23, numbers, `stats/unit/<level>/<code>.json`: a figure of a district whose borders changed carries the old borders in its `note`.
- 2026-12-23, projects, `out/projects/index.json` rows: `sec` (`central` MoSPI list, `state` survey or plan of the state, `road` highway contracts, `list` the state's list of investments), `as_of`,
  `start` (start of work), `done` (date of first use), `first` (first promised date), `passed` (the promised date has passed), `word` (the state's own word: `grounded`, `converted`, `open`), `flag` (important project).
- 2026-12-23, projects, project items: `official_name`, `facts[]` (section 2), `pin` and `pin_source` (named place at which an approximate pin stands), `forecast` (`date`, `method`, `points`, `per_month`, `kind: estimated`), `late_months`, `page` (pages of the source).
- 2026-12-23, projects, `out/projects/india.json` rows: `states` (state ids). `position` is `district` with `district: null` when only the state is known.
- 2026-12-23, projects, `late_months` of an unfinished project whose promised date has passed counts up to the date of the report.
- 2026-12-23, projects, `out/projects/capital/`: `areas, roads, theme_cities, plots, allotments, lines, water` (`plots`: `fsi`, `m2`, `floor_m2`, `h` possible height in metres by the rules).
- 2026-12-23, projects, `out/problems/index.json` rows: `at` (pin, optional), `rule` (why this level), `sources`. `out/problems/clearances.json`: environmental clearance proposals by district.
- 2026-12-23, projects, `out/tours/<id>.json`: `id, title, text, steps[{view: {at, zoom, pitch, bearing}, title, text, year, layers: {id: true}, spot, sources[]}]`, list in `out/tours/index.json`.
- 2026-12-23, live, section 8: branch `live` also holds `live/health.json` (`run_at`, `runs`, `feeds.<name>.{status,why,last_good,failed_in_a_row}`;
  status `ok`, `partly`, `failed`). Feeds: `alerts, weather, air, cyclones, fires, quakes, rivers, sea, tirumala, news`. Fields may be missing or `null`.
  `level`: 1 notice, 2 be careful, 3 danger. Only `alerts` and `sea` items of `kind: alert` are official; other levels are our own thresholds on model data.
- 2026-12-23, live, `weather` items (40 places, id `w:<slug>`, `at`): `now` {t, feels °C; humidity, cloud %; rain mm in 15 min; wind, gust km/h; from degrees; sight m; code WMO;
  day}, `hours` {start; t, rain, chance, code: one value per hour, 48 hours}, `days` [{date, code, max, min, rain, chance, gust}].
- 2026-12-23, live, `weather` items, `fx` for the deep-town view, all 0 to 1, take the nearest place: `wet` = wet ground, 1 - exp(-(rain of now + 0.6, 0.35, 0.15 of the last 3
  hours in mm)); `rain` = falling rain, 1 = 10 mm/h or more; `haze` = 0 at 20 km sight or PM2.5 of 30, 1 at 1 km sight or PM2.5 of 250; `cloud` = cloud cover; `wind` = 1 at
  60 km/h (direction in `now.from`). `haze`, `cloud`, `wind` can be missing.
- 2026-12-23, live, others: `alerts` {from, until, shape (MultiPolygon or null), area, severity, certainty}, top level `ended` = last warnings that are over, never show them as current;
  `air` {index (CPCB scale), model true or false, pm2_5_24h, pm10_24h}; `rivers` {flow m³/s, days, peak2, peak5}; `sea` {kind model or alert, height, period, top48};
  `cyclones` {track, past, cone, nearest_km, official}; `quakes` {mag, depth_km, ap}; `fires` {frp MW, sat, sure}; `tirumala` {day, pilgrims, wait_h}; `news` {site, lang, place}.
  An item may carry `by`: the source id if the feed joins two sources.
- 2026-12-23, live: `live/history/alerts-YYYY-MM.json` {month, source, items: [{id, event, title, units, from, until, level, url}]} = every official warning seen, and `live/history/daily-YYYY-MM.json`
  {fires: {date: {district: heat points}}, rivers: {date: {site id: m³/s, model}}}, Indian days. Rows are only added. Heat points are not proof of a fire: say "heat points" and name no cause.
- 2026-12-31, live, `wind` (section 8, `items` always empty): `grid` {west, south, step, nx, ny}, `times` (9 steps of 3 hours, UTC), `u` (towards the east) and `v` (towards the north) in km/h: `[time][row from the south * nx + column from the west]`,
  a missing value is `null`, never filled; `model`. A forecast model on a grid of 1 degree, 10 m above ground: for a picture of the wind from far, not for one place.
- 2026-12-31, live, `tides`: items `tide:<slug>` at the ten points of `sea`: `turns` [{time (rounded to 10 minutes), kind `high` or `low`}] for today and two days (Indian time). `note`: model, not for navigation, not right at river mouths. No heights.
  Left out: neighbouring turns less than 3 hours apart or with less than 10 cm between them. A point without values stands in `missing`.
- 2026-12-31, live, `day` ("What happened today"): after 19:00 Indian time, valid until 12:00 of the next day; `date` (Indian day the lines are about: show it), `made_at`, `read` {from, to, runs}, `late: true` if made only the next morning.
  `items`, at most five, in order: {id, kind (`in_force`, `soon`, `warnings`, `cyclone`, `sea`, `rain`, `heat`, `quake`, `tirumala`, `heat_points`), text {en, te}, source, time, level}. `gap: true` = the warnings were not read over the whole day.
  `in_force` and `soon` also carry `from` and `until`: hide such a line after `until`.
- 2026-12-31, live, `health.json`: `feeds.<name>.every` = minutes between two good fetches (0 = every run); `feeds.day.next` = when new lines are expected; `history` {status, why}: a damaged history file is named here and left as it is.
- 2026-12-31, live, `live/history/daily-YYYY-MM.json`, new `day`: {date: record}, from which `day` is made: `runs`, `read` (warnings), `warnings`, `now_high`, `now_low`, `rain`, `high`, `low`, `quakes`, `tirumala`, `heat`, `waves`, `notices`, `air`, `cyclones`. Not for the app.
- 2026-12-31, live, `cyclones`: `cone` is only the cone that GDACS published (`cone_by` = `src:gdacs`), otherwise null; older files with a cone and no `cone_by` hold our own drawing and are not shown. New: `areas` [{time, kmh 60/90/120, shape}], `nearest` {km, time, at, place} = closest pass of the forecast centre, not landfall; `towns` [{km, time, place}] = at most six towns within 100 km of its line, in order of time. `kmh` may be missing. `out/live/storms/`: look back on past storms (`schemas/storm.schema.json`).
- 2026-12-23, travel: `out/travel/` also holds `roads-core.bin`, `roads-shape-NN.bin` (main-road graph, gzip, format in `pipelines/travel/README.md`), `along/<kind>.json`
  (rows `[lon, lat, English, Telugu, detail]`), `places.json`, `sights.json`, `trips.json`. Sights without an OpenStreetMap object have the id `wd:<Wikidata id>`.
- 2026-12-23, towns: `scenery.pmtiles` (release `tiles`, zoom 12 to 14), layer `s`: `k` = tower, turbine, water (tower), chimney, light (lighthouse), lamp, signal;
  `h` height in decimetres if mapped. Points only, no names, no lines of the power network. App id `scenery`.
- 2026-12-23, merge job, cleaned extract and tiles: a named road, railway or area that touches a cleared area anywhere has no name (settlements, districts and waters keep theirs); `addr:*` values with a telephone number are left out;
  names that contradict the outline of India are left out.
- 2026-12-23, solid: `skyline.pmtiles` (release `tiles`, zoom 7 to 13), layer `s`: towns and dense villages as square cells, added up from `buildings.pmtiles`: `r` roof share of the cell in percent,
  `h` height in decimetres (half the mean by roof area, half the height below which 85 % of the roof area lies), `n` buildings. A picture from far, not a count: thin cells and small places are left out, more of them the farther away. App id `skyline`.
- 2026-12-31, far: `towns-far.pmtiles` (release `tiles`, zoom 9 to 12), layer `b`: the same towns as small bodies, each the box around the real buildings between two streets, turned like them, made a little smaller where little is built:
  `h` height in decimetres (as in `skyline`), `k` = tone (0 to 5 houses, 6 and 7 one large roof; tones are drawing, not a fact) + 8 times the size class by roof area (0 to 3). Same mask as `skyline`; not a count. App id `towns-far`.
  Later on the same day, look: villages, too, with at most 1, 2 and 3 bodies at zoom 10, 11 and 12 (their largest parts, each around its real buildings); the largest body of a village has at least size class 1.
- 2026-12-23, finish-facts, **`stats/extra/<name>.json`: metrics of any builder that appear in Numbers by themselves** (map colours, legend, ranking, "Compare", card). List the file in `stats/extra/index.json` = `["reach.json", ...]`.
  Form: `{"metrics": [entries as in stats/metrics.json], "matrix": {"district": {"units": ["d:502"], "values": [[1, null]]}, "mandal": {...}, "state": {...}, "town": {...}, "village:<district code>": {...}}, "note": {en, te}}`.
  Columns follow the order of `metrics`, or an own list `metrics: [keys]` inside the table. Instead of a table a string may stand: the path of a file beside it with the same table including `metrics` (use this for villages: `"village:744": "reach/744.json"`), so
  that only the needed district is loaded. Keep the main file below 150 KB. `null` = no data. `levels` of a metric names every level that has a table. The `note` of the file is used for metrics without their own.
  Files are read when the panel or a card opens, not at the start. A key that exists already is ignored. `kind` defaults to `estimated`; then write `method` (one plain sentence).
  Only rates can colour the map. Known rate units: `%, women, girls, INR, people/km2, km/100 km2, kWh, mm, m, km, min, deaths, per 10,000, per 1,000, score`. For another unit give `unit_label` {en, te} and `rate: true`.
  `group`: `people, money, work, learning, health, services, land, safety`. Schema: `extra-stats`, checked by `tools/validate.py`.
  `extra/index.json` conflicts in every merge: take either side, then run `python tools/extras.py`, which writes it anew from the files in the folder.
- 2026-12-23, finish-facts, `out/problems/index.json`: optional `rule_te` (the rule of the level in Telugu; one rule for each kind, table `RULES` in `pipelines/projects/problems.py`) and `period` {en, te} (the years the entry speaks of; first line of its row).
  Levels of different kinds cannot be compared: colour no map by them.
  Also optional: `main` (key of the fact shown in the row), `by` {district id: number} and `level_by` {district id: level} for the card of a district, `only` [district ids] (a state-wide entry is shown only in cards of these districts, for example the coast), `unnamed: true` (it is not known to us which mandals are meant).
- 2026-12-23, finish-facts, `stats/state_facts.json`: `{"unit": "s:28", "lines": [{"text": {en, te}, "values": [{value, unit, as_of}], "as_of", "kind", "sources"}]}`: dated lines for the state card; `**` in the text marks the main number.
- 2026-12-23, promise, `changes/index.json`: `{built, months: [{month, against, file, seen, counts, text {en, te}}]}`, newest first. `counts` keys: `moved_on, restated, date_renewed, date_later, date_earlier, cost_changed, finished, first_seen, status, added`; `gone` only if it happens.
- 2026-12-23, promise, `changes/<yyyy-mm>.json`: `{month, against, source, items: [{key, id, name, district, at, what, before, after, against, source, seen, build?}]}`. `before`, `after` are percent, month, crore or status, depending on `what`. `date_renewed` = the old date had run out when
  the new one came, `date_later` = changed while still ahead, `restated` = a percent that falls by more than 1 or rises by more than 15 (no progress, no loss), `first_seen` = first seen in the reports we read, NOT a new project. `seen` = day on which this atlas learned it; `build: true` = found by comparing two builds.
- 2026-12-23, promise, `changes/feed-s28.xml`, `changes/feed-<district code>.xml`: Atom, at most 50 entries, addresses relative.
- 2026-12-23, promise, projects index rows: `group` (id in `projects/groups.json` = {id: {name, members}}, packages of one road), `also` [other names, for the search]. `passed` = the date promised TODAY lies before the month of the report and the work is unfinished; `late_months` is then a lower bound, counted to the report.
- 2026-12-23, promise, project items: `breaks` [months in which the percent was restated], `still_since` (month since which the percent has not moved, from 5 months), `pace {points, months, from, to}` (only after the last break), `date_changes [{date, from, to, kind: renewed|delayed|earlier, source}]`,
  `target.first_source`, `of {crore, what, as_of, source}` on money of the kind `spent`. `forecast` is no longer written.
- 2026-12-23, promise, `projects/check.json`: `{as_of, columns, rows}`, columns `id, first, target, late, approved, cost, spent, percent, still_since, pace, pace_months, as_of, page, changes, at_least, source`; `check.csv`: the same with names and links. Never the state's list of investments: it has no dates and no progress.
- 2026-12-23, promise, `projects/invest.json`: `{as_of, cells: [{sec: list|central, kind, district|null, stage: announced|approved|building|working, n, crore, jobs, no_crore?, no_jobs?}]}`; the stages are never added together. `projects/by_district.json`: the state's list and central projects per district, `no_district` apart.
- 2026-12-23, promise, `stats/extra/projects.json`: five metrics by district in the form of finish-facts.
- 2026-12-23, promise, `projects`: `sec` has a new value `opened` (entry from pages opened on 23 December 2026, figures mostly `reported`). `checked` (date; index and item) = an entry of the state's list whose stage was verified in an opened page; its `status` is then no longer the bare "announced" of the list. `opened` (item) = day on which pages were read.
  `completed` (month of the report; index, item, last column of `check.json`) = the ministry's report lists it as completed; `completed_on` only if a day is printed. `facts[].note` says in words what a figure means. `invest.json` cells: `checked` = how many entries of the cell were verified; entries of `sec` `opened` are not in it.
  Sources of opened pages have ids `src:o-<host>-<hash>`.
- 2026-12-23, promise, `projects` index rows and items: `districts` ["d:..", ...] for a project through several districts (`district` is then null). Read as "district or one of districts". A district comes from the source, or from the place in the title if our units know that name in one district only (`pipelines/projects/data/districts_by_name.tsv`).
- 2026-12-23, space: `out/space/index.json` {credit, size [512,384], metres 10, rows: [{id, at, box [w,s,e,n], name (chosen places only), near (true = the pin is approximate), shots: [[year, day, scene name of Sentinel-2]]}]}:
  rows of satellite pictures for cards. `id` is a project or `y:<name>`, a chosen place. The pictures are `data/space/<id with - for :>/<year>.webp` on the site, from `space.zip` in the release `tiles` (unpacked by `pages.yml`), never in git.
  Each picture is one scene of one day (January to March); a year without a clear picture is missing. Only rows that were looked at (`keep` in `pipelines/space/places.json`).
- 2026-12-23, space: `out/stats/extra/night_lights.json`: light at night by district (2013 to 2025 in the optional part `years`, form as `stats/years/<level>.json`) and mandal (2025).
- 2026-12-23, space: `out/space/change.json` {as_of, from, method, sources, checked {points, right, kinds}, items: [{id, at, kind (`bare` = new built or bare ground, `water`), km2 (estimated), text, near, district, project?}]}: the biggest lasting changes 2018 to 2026.
  `change.pmtiles` (release `tiles`, zoom 6 to 12), layer `c`, `k` 1 = bare or built ground, 2 = new water. What is not marked means "no lasting change found", never "nothing changed". The last filter runs where the raw extract is in memory; drafts are never public.
- 2026-12-23, reach, `out/reach/index.json`: `kinds` [{id, label, mapped, official, share, verdict}] (`full` from 90 % of the official number, `partly` from 50 %, `none` below, `unknown` = no official number),
  `districts` {id: {villages, empty_2011, no_position, no_road, road_not_in_map, median, over30, over60, share, finding}}, `spread` (quick, slow), `seats` {mandal: position of its seat}, `method`, `check`. Kinds of verdict `none` are in no file.
- 2026-12-23, reach, `out/reach/villages-<district code>.json`: `kinds`, `places` [[en, te, lon, lat]], `rows` {`v:`, `m:` (from its seat) or `t:` id: [metres to the road, flags (1 start only approximate, 2 ford on the way),
  then minutes, km, number in `places` for each kind]}. `null` = not reachable or not known. No row = position not known. Minutes: car, one way, dry road, rounded up.
- 2026-12-23, reach, `out/reach/far.json`: `rows` [[id, lon, lat, people 2011, minutes to a government hospital, mandal, district]] from 30 minutes, `farthest` {district: 30 rows}. `out/reach/inside.json`: villages with people, and places
  by kind, for "What can I reach from here?".
- 2026-12-23, reach, `out/stats/extra/reach.json`: minutes of the middle village and share of village people beyond 30 and 60 minutes, by mandal and district, `estimated`.
- 2026-12-23, reach, `out/reach/places-<district code>.json`: places of care for everybody who needs them, district and 30 km around: `kinds` {`care` (government hospital or community health centre), `hospital`, `health_centre`: [[lon, lat, en, te]]}.
- 2026-12-23, finder, `out/stats/extra/finder.json` (height, sea, airport, heat, normal rain, children of 2011, highway, station; mandals and towns) and `finder-minutes.json` (stand-in for `reach.json`, not in `index.json`): the form of the extra files, plus
  `airports` {code: name} and `nearest_airport` {unit id: code}.
- 2026-12-23, home, `roof/sun.json`: `{as_of, period, source, kind, unit, method, mandals: {"m:..": kWh per kWp and year}, districts, state}`; free-standing panels at the best tilt, no shade; mean over the box of the mandal, not its outline.
- 2026-12-23, home, `roof/rules.json`: `area_per_kw {low, high}`, `subsidy {rows, conditions}`, `tariff {period, slabs [{from, to, value}], fixed, notes}`, `companies`; each figure with value, unit, as_of, source, url, kind.
- 2026-12-23, home, `stats/extra/roof.json`, villages in `stats/extra/roof/<district code>.json`: metrics `roof_ha`, `roof_solar_mw`, `roof_solar_gwh`, all `estimated`.
- 2026-12-23, home, section 9: public emergency numbers of the state and the union from opened official pages (`safety/base.json`) are the only telephone numbers that are published; no others.
- 2026-12-23, home, `safety/base.json`: `numbers` {tel, name, note?, group `first` or `more`, as_of, source, url}; `advice` {id, title, lines, source, url, as_of, `also`? = further pages}.
- 2026-12-23, home, `safety/district/<code>.json`: `rim_km` 25; rows [lon, lat, en, te] in `hospital_emergency, hospital, police, fire, shelter`, sorted by longitude; both names can be "". Not complete.
- 2026-12-23, home, `safety/tracks.json` storms: `km` (nearest distance of the centre to the state, 0 = crossed it), `kind` (`cyclone` from 34 knots, `depression`, `unknown`), `kind_by`, `top_kmh`, `provisional`?; points [lon, lat, day, km/h or null].
- 2026-12-23, home, `safety/past.json` items: {kind, year, units, text, value?, unit?, date?, as_of, source, url}; `as_of` = state of the source, `date` = day of the temperature.
- 2026-12-23, village: `pipelines/pages/make_pages.py` writes plain pages `places/`, `d/<code>/`, `m/<code>/`, `t/<code>/`, `v/<code>/` into the finished site (never into git); `previews.zip` in the release `tiles` = `<code>.jpg`,
  600 x 315, for each mandal and district (18 MB). 8 villages lie more than 4.5 km outside the box of their own mandal (outline of a namesake): the pages and the story treat them as `approximate`.
- 2026-12-23, ask, `out/ask/near/<what>.json` (beach, airport, port, college, post, hotel, market, park, museum) and `out/ask/near/<what>/<floor lon>_<floor lat>.json` (temple, school, bank, shop): `{"source", "as_of", "rows": [[lon, lat, en, te, id]]}`;
  `out/ask/near/index.json`: `{<what>: {cells: [...] or null, count, source, sources, as_of}}`. From the open map, not complete: say "the nearest that the map knows". `out/ask/alias.json`: `{"rows": [[everyday or old name, id]]}`.
- 2026-12-23, play, `out/play/places.json`: `lists` (five lists of place ids, lengths without common divisor), `places` {id: {name, at, kind, district, level, r (km that count as a full hit), view {at, zoom, pitch, bearing}, facts [{text, source}], spot}}.
  The place of a day is `list[d mod length]`, d = days since 1 January 1970 in India. Do not change the order of a list after the start: everybody's puzzle would change.
- 2026-12-23, play, `out/play/state.json`: light district outlines and five rivers, 1/1000 degree, first point then steps (`pipelines/play/state.py`). `out/play/school/<district code>.json`: mandal outlines, rivers and neighbours for the printed sheet.
- 2026-12-23, play, `out/tours/index.json`: `steps` (count) and `minutes` (estimate) besides `id, title, text`; written by `pipelines/play/tours.py`.
- 2026-12-23, report, `report/index.json`: `as_of`; `districts` (`id, en, te, hq` headquarters, `o` rings simplified to 150 m); `offices` (from `pipelines/report/data/`, only confirmed ways: `id, name, ways
  {way: call|portal|mail|visit|app, value, steps}, pages {url, kind: official|press}, checked_on`); `power` (district id: ids of the electricity companies that name the district themselves; missing = not confirmed).
- 2026-12-23, report, `report/area/<district code>.json`: `mandals [[en, te]]`, `villages [[en, te, lon, lat, number of the mandal]]` (only with a known position), `towns {id, en, te, at, m, corp, o}`,
  `roads {number: [line]}` (national and state highways, 12 m). Rings and lines are flat whole numbers of 1e-5 degree: first point, then differences. From OpenStreetMap (ODbL) and LGD.
- 2026-12-31, tiles: `units/villages/*.json`: optional `centre_source` (list of source ids): the position comes from sources of two or more kinds that agree within 1 km, the first gives the point. Missing = as before.
- 2026-12-31, tiles: `base.pmtiles` ends at zoom 14 and holds the layers `earth, landcover, landuse, water, roads, places`; `buildings.pmtiles`: `h` in steps of 5 decimetres.
- 2026-12-31, tiles: `towns/houses/mandals.json`: no row for mandals that share one outline.
- 2026-12-31, tiles: names put together by us from generic words and known settlements carry `name:te:by` = `rule` (`base.pmtiles`) or `by` = `rule` (`places.pmtiles`): a card can say "written by us". No mark = from the source or our unit lists.
- 2026-12-31, near: `civic.pmtiles` (release `tiles`, zoom 14 only), layer `c`: what buildings and grounds are for, from the cleaned OpenStreetMap extract. `k` kind (`station, platform, bus, stop, hospital, clinic, school, college, worship, market, cinema, stadium, fuel, hall,
  office, police, fire, post, bank, library, mall, hotel, hostel, museum, mill, warehouse, factory, flats, shops, house, hut, shed, roof, site, toll, pitch, track, play, pool, pond, salt, grove, graves, wall, rampart, fence, hedge, divider, gate, crossing, island, pier, gates, well, statue, fort, parking ...`,
  list and rules in `pipelines/civic/civic.py`), `s` shape (`b` building, `a` ground, `n` point, `l` line), optional `en`, `te` (names, filtered; never for clinics), `f` faith (`h c m b s j`; for a stop `y` = shelter), `l` floors, `h` height in tenths of a metre, `r` roof form, `m` roof material, `p` sport, `w` = 1 well known (entry in Wikidata or Wikipedia). Built by `build-civic.yml`.
- 2026-12-31, near: `cover.pmtiles` (release `tiles`, zoom 12 only, own bytes, tile type unknown, no compression): land cover of 2021 for trees and fields close up. A tile = 128 x 128 cells of about 73 m, north-west first, in an arithmetic code (`encode` in `pipelines/landcover/landcover.py`, reader `towns/near/landCover.ts` in the app).
  Byte of a cell = tree step * 8 + class. Steps from 0, 6, 16, 36, 70 percent trees; class 0 nothing said, 2 scrub or grass, 4 crops, 5 wetland, 6 mangrove, 7 water. Built-up and bare land are 0, so nothing hints at places the map leaves out. Source ESA WorldCover 10 m 2021 v200 (CC BY 4.0). Built by `build-cover.yml`.
- 2026-12-31, cities, `out/cities/index.json` {towns [{id, slug, name, bbox}]} and `out/cities/<code>.json` (27 towns): `places` [{id, en, te?, k, at, about?, page?}] (`k`: rail, bus, road, circle, worship, sight, water, park, stadium, learn, health, office, market, hall, work;
  ids of the open map, of sights, `l:<model>` or `c:<slug>-<name>` = known only from an opened page), `quarters`, `tall` (published floors or height with page, or `measured`), `facts`, `projects` (ids; the state of a work is always read from `projects/`),
  `ride` {line, metres, say [{m, at, en, te?}], h (height in metres at eleven even points of the way)}, `pages`; `page` = number in `pages` or {src}. Written by `pipelines/towns/cities/build.py` from one file per town. Tours: `out/tours/city-<slug>.json`, not in the list of tours.
- 2026-12-31, cities, `out/search/*.json`: rows with rank 1.5 come from these files; run `build.py --join` again after every build of `out/search`. `towns/fixes.json`: ids `c-...` come from there too; a fact may carry `url` instead of `source`.
- 2026-12-31, repair, `out/cities/<code>.json`: a place may carry `from` (first year in which its mark is shown; only with a source; without it the mark always stands).
- 2026-12-31, towns-a, `out/cities/index.json`: all towns; also `district`, `places` (number; 0 = no file `cities/<code>.json`), `tour` (number of stops, 0 = none), `ride` (0 or 1). `out/cities/<code>.json`: also `tour`; `ride` can be null.
  `out/cities/around/<code>.json` (every town of `out/towns`): `name`, `district`, `mandal` {id, en, te} (missing for the two `t:x-`), `town` (municipal limit and built-up area) and `land` (mandal) as lists of rings; a ring is a flat list of whole numbers in 1/10000 degree, first point, then steps; holes are left out.
- 2026-12-31, drive, `tiles/streets.pmtiles` (release `tiles`, 15.4 MB, catalogue id `streets`): all small streets of the state and 30 km around. **No vector tiles**: tile type unknown, zoom 12 road graph, zoom 11 landmarks at turns and speed breakers, zoom 10 names of streets and mapped doors for the search. Format: `pipelines/travel/STREETS.md`. It belongs to one `out/travel/roads-core.bin` (stamp in the metadata; another stamp = the app ignores the file).
- 2026-12-31, drive, `out/travel/places-units.json`: mandal and district (English, Telugu) of the towns in `places.json`.
- 2026-12-31, facts3, project items: `steps` [{by: year, month or day, text {en, te}, source, kind: "planned"}], sorted by `by`; index rows: `steps` [years], only where there are any. A step without the address of a paper is not taken.
- 2026-12-31, facts3, `projects/by_district.json`, `projects/invest.json`: `report` {as_of, source, projects, converted, grounded, open, shown {projects, converted, grounded, open}, text {en, te}}. In `report` "converted" contains "grounded". `words.converted` = converted but not grounded; `words.converted_all` = both.
- 2026-12-31, facts3, project index rows: no `late_months` for `operating` and `cancelled`; the item and `check.json` keep it.
- 2026-12-31, facts3, project items: `disagree` holds only views of different publishers within 100 days, never Wikipedia (except original completion date and original cost, where two statements of the ministry stand side by side); other dated views stand in `timeline` as `other`.
  What only Wikipedia says carries "(from Wikipedia, its own source not opened)"; an entry whose stage, target date or amount rests on it is `low`.
- 2026-12-31, facts3: the newest report of the ministry is the newest month in `pipelines/projects/data/mospi_ap.json`; a new one is found and read by `build-projects.yml`, joined by `mospi_month.py`. Finished works keep their `series` in `mospi_done.json`, so older months of `changes/` stay as they were.
- 2026-12-31, facts3, `projects/steps.json`: `{as_of, years, rows: [{id, at|null, pos: exact|approximate|district, kind, by: YYYY[-MM[-DD]], state: open|phase|finished, text {en, te?}, source, shape?, height_m?, design?}]}`: every dated plan of a flagship project. A body is drawn only with a polygon `shape`, `height_m` and `design`; else a flat dashed ring at the named place, or only the list.
- 2026-12-31, facts3, `projects/capital/allotments.geojson` properties: `id, en, te?, group? (key), acres, at`; file `as_of` 2025-02. Later changes of an allotment are not in the layer of the capital authority.
- 2026-12-31, facts3, project items: `status_source` (optional) = the paper that tells the stage.
- 2026-12-31, facts3, `stats/unit/district`: every fact has `basis`: `today` (borders of today), `old` (borders before 31 December 2025) or `mandals` (added up from the mandals that belong to the district today, all of them or no figure).
- 2026-12-31, facts3, `stats/metrics.json`: new `roads_length` (state, district; no longer in `extra/farm.json`), `livestock_2012`, `poultry_2012` (district, mandal; the books head these tables 2012, never mixed with the census of 2019); `hospital_beds` also by mandal.
- 2026-12-31, facts3, `out/problems`: new kind `heat` (hot season; level by the highest temperature measured: 3 = 47 °C or more, 2 = 45 to under 47, 1 = lower).
- 2026-12-31, facts3, `changes/<month>.json` items found by comparing builds: `dated` = the day the paper speaks of; `changes/index.json` months: `older` = how many of the items happened before the month and were learned only now (the sentence counts them apart).
- 2026-12-31, facts3, `density` of a district uses the area inside the outline of our map (`units/districts.json`), the same that cards print.
- 2026-12-31, facts3, `out/problems/index.json`: `status` has a fourth value `unclear` ("not known today": our papers end at a date and none tells the state since); `why` {en, te} = the reason for the status in a few words; `status_rule` {en, te} = the one rule for all; `district_count` = districts counted by the source of the main figure.
- 2026-12-31, facts3, `out/reach/index.json` `kinds[].note` {en, te} (optional): what a kind leaves out; `care` holds no hospital for one kind of patient (maternity, fever and the like).
- 2026-12-31, facts3, `stats/extra/season.json`: `rain_2026_change`, `rain_2026` (June to October), `drought_2026_share`, `drought_2026` (mandals declared) for 28 districts and the state.
- 2026-12-31, facts3, `stats/state_facts.json` lines: `group` (money, work, energy, transport, homes, health, learning); `kind` may be `official`.
- 2026-12-31, facts3, `projects/index.json` rows: `paper` = source id of the paper that gives the sum of the row (`crore`), else its stage. Missing in the state's list (always the list) and where only Wikipedia is known. The app names this paper and never infers one from `sec` or a date.
- 2026-12-31, facts3, `projects/capital/allotments.geojson` properties: optional `stage`, `stage_as_of`, `village`, `paper_acres`, `paper` (newer paper on the same plot).
- 2026-12-31, facts3, `changes/`: what only makes the atlas more exact (a stage set back, a year that gets its month, the sum of another newspaper) is no item.
- 2026-12-31, facts3, `out/problems/index.json`: optional `until` = last day that the main figure counts (a year that is not over).
- 2026-12-31, facts3, `projects/invest.json`: `stage` may also be `preparation` (land, clearance, tender: approved, not yet being built). `projects/check.json`: last column `first_other` = the other original date where the reports print more than one, the latest of them ("YYYY-MM"), otherwise `null`; `first` stays the date of the newest report.
- 2026-12-31, sites, project items: `site` {result `site`, `estate`, `village`, `town`, `area` (works in many places: no mark, `position` stays `district`) or `line` (middle of the course); how `paper_coordinates`, `osm_object`,
  `open_dataset`, `named_place_only`; radius_m; reported true = the place is known from the press only; source = the paper that names the place; village; other {pin, source} = a paper that names another place}. `exact` = the project's own site
  from a paper or a map object, radius up to 300 m. Made by `pipelines/projects/sites.py` from `data/sites.json`; roads, railways and canals take their mark from `data/line_marks.json` {`p:id`: [lon, lat] or {at, pin, pin_source}}.
- 2026-12-31, lines, `projects/lines.geojson` (corners to 1 m, for zoom 9 and closer) and `projects/lines-far.geojson` (simplified to 250 m): one feature for each road, railway or canal project whose course is known, `LineString` or `MultiLineString`, properties `id` (as in the index), `km` (length as drawn), `plan: 1` = draft course from the plan of an authority, `cut: 1` = the ends follow the kilometres of the paper, not a named place, and can be off by a few km, `of` = km in the paper where the line is much shorter (the rest is not in the map, or the paper counts each track), `dash: 1` = course not published, a straight line between the named ends, never drawn closer than zoom 10. Stage and share of work are read from `projects/index.json`, never from here. No line says which stretch is finished.
- 2026-12-31, lines, `pipelines/projects/data/line_marks.json`: `{"p:id": {at, how: course|point, km?, osm?, pin?, pin_source?}}` for `build.py`: middle of the course, or the one place of the work. `data/line_list.tsv`: all of these projects with result, both lengths and the reason where nothing is drawn.
- 2026-12-31, india, `out/india/landmarks.json` {as_of, items}: one landmark for each state and territory except Andhra Pradesh: `id, state, name, kind, year?, at, bearing` (compass direction of the x axis of the model), `look` (direction in which a camera sees the front), `zoom, pitch,
  about, about_source, sizes[], by_eye, unseen?, rim?` (`rim: true` = within 25 km of a land border: only the miniature seen from far). Models: `out/india/models/<id>.glb.gz` and `<id>.lite.glb.gz` (at most 3,000 and 1,500 triangles, form of `towns/landmarks/glb.ts`, made by `app/src/modules/india/models/make.ts`). App ids `il:<id>`.
- 2026-12-31, india, `out/india/projects.json` {as_of, items}: about 60 big projects of the country: `id` (`ip:<slug>`), `name, kind, form?, states[], at, position, line?` (towns of the route joined by straight pieces, not the exact course), `status, status_as_of, status_source, percent {value, as_of, source, note?}, money[]`
  (`what`: approved, revised, spent, built = cost of the finished work, estimate), `size[], timeline[], target {date, first_target?, source}, about, mospi?` (id in `projects/india.json`), `confidence`. Points of a route within 25 km of a land border are refused by `pipelines/india/build.py`.
- 2026-12-31, india, `out/india/states.json` {as_of, states: {id: {known, known_sources[], wonder {text, source}, languages, languages_source}}}.
- 2026-12-31, india, `out/india/names.geojson`: names of rivers, hills, coasts, seas, lakes along lines made for the text only; `k` (river, range, peak, coast, sea, lake, land, islands), `en, hi, te, r` rank, `from` zoom, `h` height in metres, `checked: false` = the Telugu or Hindi name was found on no page.
- 2026-12-31, india, `out/tours/india.json`, written by `pipelines/india/tour.py`, which also renews its own line in `out/tours/index.json` (run it after `pipelines/play/tours.py`). `sources.csv`: ids `src:in-...` are written by `pipelines/india/build.py` from `pipelines/india/data/`; change them there.
- 2026-12-31, telugu, `out/names/own.json` (app id `names-own`): `{as_of, source, kind: "estimated", method {en, te}, accuracy, from, names: {"v:<code>": Telugu}}`: villages that have no Telugu name in any source, **written by us**
  from the English spelling. Only for the inside of a card, with the note that it is ours. Never copy it into a field `te`, a tile, the search, a label, a list, a page or a story; as soon as a source has the name, the source wins
  and the entry disappears. `accuracy` is measured on sourced villages that the speller had not seen. Program: `pipelines/names/` (`train.mjs`, `own.py`); the reading side of the model is part of the app.
- 2026-12-31, telugu, `out/stats/methods.json` (app id `stats-methods`): `{"<method, letter for letter>": "<Telugu>"}` for every `method` in `out/stats`. `method` itself stays one English sentence. An app that shows Telugu looks the
  sentence up here and leaves the line out if it is missing. Written by `python -m pipelines.stats.methods`, which names a method without Telugu; run it after a new method text.
- 2026-12-31, telugu, `sources_te.csv` (beside `sources.csv`, same `id`): `id, title_te, publisher_te`. Optional for each source; years and numbers as in the English title. The app takes it in when it is built; without a row the English name stays. New sources need no row here.
- 2026-12-31, people, `safety/base.json`: `advice.lines[].other` {text, source, url} = what a second official page says differently; `numbers[].also` [{source?, url}] = pages that name another number (it stands in `note`).
- 2026-12-31, people, `report/index.json`: offices may carry `for` [{kind, parts?, where?, step}], `needs`, `time`, `takes` (all {en, te} but `for`); from `pipelines/report/data/services.json`, only with `state: confirmed`.
- 2026-12-31, people, `safety/care/<district code>.json`: {id, as_of, sources, fields, mandals, care, stated, public, shelters_known}: government hospitals and those with stated emergency care for `nearestHospital()` (`modules/safety/hospital.ts`); mandals count from their seat (`pipelines/safety/care.py`).
- 2026-12-31, people, `report/roads/<district code>.json` = {id, roads}; `roads` in `report/area/*` stays empty (older copies of the app). In `report/index.json` `for` may carry `district` and `why`; `ways` may carry `label`, `said`, `page`, `checked_on`.
- 2026-12-31, play, `out/play/places.json`: new field `before` {day number: five ids} for the days up to 1 January 2027. From that day on the app draws the kind and the questions from the date (`app/src/modules/play/plan.ts`); `list[d mod length]` no longer holds, and the order of a list means nothing.
- 2026-12-31, play, `out/play/rounds.json`: `as_of`, `stories` [place id], `rivers` {key: {name, on [ids at most 1 km away], off [ids at least 25 km away]}}, `towns` [ids], `figures` [{key, unit, digits, as_of, period?, source, kind, rows {id: value}}]. Written by `pipelines/play/rounds.py`, after `places.py`.
- 2026-12-31, play, `out/play/school/lesson.json`: ten numbers, rivers, storms (centre over the district or within 50 km of its border since 1975) and `areas` of each district for a lesson; `out/play/school/<code>.json` has `area` {km2, as_of, kind: official | estimated (measured on the map), source} (`python -m pipelines.play.school lesson`).
- 2026-12-31, people, `report/index.json`: `power_from` (where the area of a company is named), `power_mandals` (Eluru: company by mandal), `pages[].label`, `for[].step` may be 3.
- 2026-12-31, india, `search/india.json`: `{"rows": [...]}` in the form of `search/top.json`, the landmarks (`il:`) and big projects (`ip:`) of the other states, all with rank 9 (behind every row of the state). Written by `pipelines/india/build.py`; other spellings in `pipelines/india/data/search_names.json`. Only the search box reads it.
- 2026-12-31, india, `search/map/<two letters of the sound key>.json`: villages and hamlets that stand on the map and in no other search file: `{"v": [row], "h": [row]}`, row = `[name, longitude * 1000, latitude * 1000, code of the mandal, OpenStreetMap node in base 36, Telugu name if there is one]`. Id in the app: `om:<two letters><node in base 36>`. Written by `pipelines/base/map_names.py` after every change of `out/search` or of the base tiles.
- 2026-12-31, projects, `status`: `preparation` begins when an order, the cabinet or an authority has given the land (not when a company asks for it, nor when a board clears a plan that names a size), when clearance or a tender is under way, or when a foundation stone was laid and no page reports building. A memorandum with building "soon" is `announced`. Applied to the state's list and the opened entries (`pipelines/projects/reopened.py`, `PREPARATION`); the build stops when an exact pin lies more than about 1.5 km outside the district that its entry names.
