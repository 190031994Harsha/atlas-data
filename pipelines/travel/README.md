# Travel data

| File in `out/travel` | Content | Made by |
|---|---|---|
| `roads-core.bin`, `roads-shape-00..15.bin` | main-road graph (below) | `graph.py` |
| release `tiles`: `streets.pmtiles` | all small streets that hang on the main-road graph, street names and doors for the search ([STREETS.md](STREETS.md)) | `streets.py` |
| `along/<kind>.json` | tolls, fuel, chargers, hospitals, police, food, rest, stations, bus stations: `items: [lon, lat, English, Telugu, detail]` | `along.py` |
| `places.json` | towns and villages for the planner: `[lon, lat, English, Telugu, rank]` | `places.py` |
| `sights.json`, `trips.json` | sights with own texts, pictures by name of the file on Wikimedia Commons with author and licence; day trips | `sights.py`, `sights.psv`, `trips.json` |

`detail` of a place is a list of key words with `;`: brand, `cng`, `emergency`, `veg`, `toilets`, plug types, `h:<opening hours of OpenStreetMap>`.
Toll plazas have no prices: the only open list ends in 2020.

## Build
The road graph and the small streets, all in one job: `gh workflow run build-travel.yml --ref BRANCH -f task=graph.sh`. `roads-*.bin` come back (`streets-report.json` holds only numbers, do not copy it), `streets.pmtiles` goes into the release `tiles`. The two fit together only when they come from the same run. The branch is `try/travel-graph`:
`git fetch origin try/travel-graph && git archive FETCH_HEAD | tar x -C out/travel --exclude=streets-report.json`, then `python tools/validate.py`. Step by step, also for the places:
1. `gh workflow run build-travel.yml --ref b/travel -f task=osm.sh` (3 minutes for the download, about 7 in all). It runs the no-label filter before anything is kept. The
   result is the only commit of the branch `try/travel-osm`: `git fetch origin try/travel-osm && git archive FETCH_HEAD | tar x -C work/osm`.
2. Heights: Copernicus GLO-30 tiles N12 to N19, E076 to E085 from the bucket `copernicus-dem-30m` into `work/dem`. Built-up land: ESA WorldCover 2021 v200 from `esa-worldcover` into `work/wc`.
3. `pip install osmium shapely rasterio scipy numpy pyyaml`, then with `PYTHONPATH=.`: `graph.py work/osm work out/travel` (100 s; `python -m pipelines.travel.streets work/osm work out/travel work/streets.pmtiles` instead makes the small streets as well, if `osm.sh` ran with `STREETS=1`), `along.py work/osm out/travel`, `places.py work/osm out/travel`,
   `sights.py <facts of the task sights.py> work/osm/places.osm.pbf out/travel`, `catalog.py`.

## Road graph
Derived from OpenStreetMap, ODbL 1.0. Motorway to tertiary roads of Andhra Pradesh and 30 km around it; farther out (Hyderabad, Chennai, Bengaluru, southern Odisha) motorway, trunk and primary only.
Closed and private roads are left out, and every road from which one cannot get everywhere else and back.

`roads-core.bin` is gzip: `uint32` length of a JSON head, the head, then columns one after the other (`cols` gives name and byte length). A varint is little endian base 128 of the zigzag value.
- `nodes`: differences of lon, lat in 1e-5 degree. `a`, `b`: differences of the node numbers at the ends of each edge.
- `len` metres, `name` number in `names` (`[number, English, Telugu]`), `up`, `down` metres climbed from a to b, `ban` forbidden turns (edge, node, edge): plain varints.
- `cls` byte: bits 0 to 2 class (motorway, trunk, primary, secondary, tertiary), bit 3 one-way from a to b, bits 4 to 7 lanes (0 not known).
- `flags` byte: 1 one side of a divided road (another one-way road runs the other way within 45 m; only in files with the column `speed`), 2 toll, 4 roundabout, 8 link road, 16 bridge or tunnel, 32 unpaved, 64 no motorbikes, 128 no walking. `urban` byte: share of built-up land beside the road, 0 to 100.

Columns added on 23 December 2026. Readers must ignore columns they do not know, and work without these. The first five are rows of varints; the first number of a row is the difference to the row before.
- `limits`: edge, kind, value x 100. Kinds: 0 height (m), 1 weight (t), 2 width (m), 3 no lorries, 4 no buses, 5 tunnel. They hold for the whole edge: roads are cut where limits change.
- `posts`: edge, position from a to b in thousandths, kind, value x 100. Kinds: 0 level crossing, 1 height bar, 2 width bar, 3 a small road leaves a roundabout here (for counting exits; the road is not in the graph).
- `turns`: arc (edge x 2, plus 1 from b to a), number in the head's list `turns`: arrows of the lanes at the end of the arc, left to right, as in `turn:lanes`.
- `signs`: arc, number in the head's list `signs`: names of `destination`, Latin letters only, each checked against the no-label rules.
- `bends`: edge, bends of 60 degrees within 120 m, hairpins of 130 degrees or more.
- `speed`: one byte an edge, speed limit in km/h as mapped, 0 = not mapped (7,000 of 152,000 km have one).

`roads-shape-NN.bin` (gzip) holds edges `files[NN]` to `files[NN + 1] - 1`: byte length of each edge, then for each edge: number of points, differences of the inner points (the ends are the nodes),
heights as differences in 0.2 m at equal distances of about `step` metres, from a to b. Lines are simplified to 5 m. Heights: low middle value over 200 m, then a soft curve; bridges are straight.
