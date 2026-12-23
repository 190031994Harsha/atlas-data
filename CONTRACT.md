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
| `base.pmtiles` | Protomaps basemap layers, made from filtered OpenStreetMap data for Andhra Pradesh plus a 30 km rim | 0 to 15 |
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
