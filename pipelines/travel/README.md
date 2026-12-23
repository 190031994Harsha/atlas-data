# Travel data

| File in `out/travel` | Content | Made by |
|---|---|---|
| `roads-core.bin`, `roads-shape-00..15.bin` | main-road graph (below) | `graph.py` |
| `along/<kind>.json` | tolls, fuel, chargers, hospitals, police, food, rest, stations, bus stations: `items: [lon, lat, English, Telugu, detail]` | `along.py` |
| `places.json` | towns and villages for the planner: `[lon, lat, English, Telugu, rank]` | `places.py` |
| `sights.json`, `trips.json` | sights with own texts, pictures by name of the file on Wikimedia Commons with author and licence; day trips | `sights.py`, `sights.psv`, `trips.json` |

`detail` of a place is a list of key words with `;`: brand, `cng`, `emergency`, `veg`, `toilets`, plug types, `h:<opening hours of OpenStreetMap>`.
Toll plazas have no prices: the only open list ends in 2020.

## Build
1. `gh workflow run build-travel.yml --ref b/travel -f task=osm.sh` (3 minutes for the download, about 7 in all). It runs the no-label filter before anything is kept. The
   result is the only commit of the branch `try/travel-osm`: `git fetch origin try/travel-osm && git archive FETCH_HEAD | tar x -C work/osm`.
2. Heights: Copernicus GLO-30 tiles N12 to N19, E076 to E085 from the bucket `copernicus-dem-30m` into `work/dem`. Built-up land: ESA WorldCover 2021 v200 from `esa-worldcover` into `work/wc`.
3. `pip install osmium shapely rasterio scipy numpy pyyaml`, then with `PYTHONPATH=.`: `graph.py work/osm work out/travel` (100 s), `along.py work/osm out/travel`, `places.py work/osm out/travel`,
   `sights.py <facts of the task sights.py> work/osm/places.osm.pbf out/travel`, `catalog.py`.

## Road graph
Derived from OpenStreetMap, ODbL 1.0. Motorway to tertiary roads of Andhra Pradesh and 30 km around it; farther out (Hyderabad, Chennai, Bengaluru, southern Odisha) motorway, trunk and primary only.
Closed and private roads are left out, and every road from which one cannot get everywhere else and back.

`roads-core.bin` is gzip: `uint32` length of a JSON head, the head, then columns one after the other (`cols` gives name and byte length). A varint is little endian base 128 of the zigzag value.
- `nodes`: differences of lon, lat in 1e-5 degree. `a`, `b`: differences of the node numbers at the ends of each edge.
- `len` metres, `name` number in `names` (`[number, English, Telugu]`), `up`, `down` metres climbed from a to b, `ban` forbidden turns (edge, node, edge): plain varints.
- `cls` byte: bits 0 to 2 class (motorway, trunk, primary, secondary, tertiary), bit 3 one-way from a to b, bits 4 to 7 lanes (0 not known).
- `flags` byte: 1 divided (not used yet), 2 toll, 4 roundabout, 8 link road, 16 bridge or tunnel, 32 unpaved, 64 no motorbikes, 128 no walking. `urban` byte: share of built-up land beside the road, 0 to 100.

`roads-shape-NN.bin` (gzip) holds edges `files[NN]` to `files[NN + 1] - 1`: byte length of each edge, then for each edge: number of points, differences of the inner points (the ends are the nodes),
heights as differences in 0.2 m at equal distances of about `step` metres, from a to b. Lines are simplified to 5 m. Heights: low middle value over 200 m, then a soft curve; bridges are straight.
