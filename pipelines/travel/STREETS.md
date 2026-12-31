# streets.pmtiles: all small streets, in pieces by region (interface between pipeline and app)
A PMTiles archive (so `pages.yml`, pieces and offline packs work unchanged). Tile type "unknown" (0), tile compression gzip. Release `tiles`, at most 20 MB.
Metadata JSON: `{"core": <stamp>, "osm": ..., "license": "ODbL"}`. `stamp` = `"<edges>-<nodes>-<osm time>"` of the `roads-core.bin` made in the SAME run. If it differs from the core that is loaded, the app ignores the streets.
Varint: little endian base 128 of the zigzag value, as in `roads-core.bin`.

## Zoom 12: the road graph of small streets
Holds highway = unclassified, residential, living_street, service, road, pedestrian(foot only) of the state and 30 km around, not closed or private (rules of `graph.py`), no driveways, parking aisles or emergency ways.
An edge belongs to the tile of its first point; edges are cut only at junctions, at attachments, where name, class, direction or flags change, and where they leave the tile's area is NOT a cut.
Only edges from which one can get everywhere and back in the joined graph (core + streets) are kept.
Bytes: varint version (1); varint x0, y0 (origin, degrees x 1e5); varint length of the JSON of names, then that JSON `[[number, English, Telugu], ...]` (first entry `["","",""]`);
then varint count of nodes N, and for each node:
  dx, dy to the node before (the first to the origin), varint kind: 0 free; 1 = is node `n` of the core graph, then varint n (difference to the last n); 2 = lies on edge `e` of the core graph, then varint e (difference to the last e), varint part (position from a to b, 0..100000).
then varint count of edges E, and for each edge:
  varint a, varint b (numbers of nodes in this tile, b as difference to a), varint len (metres), byte cls (bits 0-2: 5 unclassified, 6 residential/living_street/road, 7 service/pedestrian; bit 3 one-way a to b; bits 4-7 lanes, 0 unknown), byte flags (as in the core),
  varint name (number in the names of this tile), varint climb (metres, height of b minus height of a, smoothed), varint p (count of inner points), then p x (dx, dy) from point to point beginning at a. Simplified to about 3 m.
then varint count of forbidden turns, each: varint from, varint node, varint to; `from`/`to`: 2*k = edge k of this tile, 2*e+1 = edge e of the core graph.
then varint count of limits, each: edge, kind, value (kinds as in the core).
Free nodes of neighbouring tiles are the same point when their coordinates are the same (pipeline makes sure that two different points never share one).
Readers ignore bytes after what they know.

## Zoom 10: names and doors for the search
UTF-8 JSON: `{"s": [[x, y, "English", "Telugu", "locality"], ...], "d": [[x, y, "housenumber", "street"], ...]}`; x, y in degrees x 1e5 relative to nothing (absolute).
`s`: named streets, one entry per street and locality (pieces of the same name within about 1 km are one; the point lies on the street). `d`: only `addr:housenumber` with `addr:street`; never a name of a house, a family or a person; no `addr:housename`.

## Zoom 11: landmarks for turns, and speed breakers
UTF-8 JSON: `{"l": [[x, y, "kind", "English", "Telugu"], ...], "h": [[x, y], ...]}`; x, y in degrees x 1e5, absolute. At most about 1.5 MB in all.
`l`: only what lies within 60 m of a road of the core or the streets. Kinds: `temple`, `mosque`, `church`, `worship` (other or unknown religion), `fuel`, `bus` (bus stations; bus stops only with a name and in towns),
`rail` (station), `gate` (level crossing), `canal`, `river` (middle of a road bridge over it), `statue` (also clock towers), `tank` (water tower), `school`, `hospital`, `market`, `cinema`.
Both names may be empty: the kind is enough. `fuel` carries only the brand. A place of worship without a religion on the map takes its kind from its name if that says it. A hospital named after a doctor and anything that looks like a person's home has no name here. The same kind twice within 60 m is there once, unless both have different names.
`h`: `traffic_calming` = bump, hump, table, cushion, mini_bumps, rumble_strip or yes, at a point of our roads. Only what is mapped: no entry does not mean that there is no speed breaker.

## Additions (31 December 2026, by the pipeline; nothing above changes its meaning)
- `cls` bits 0-2 can also be 0 to 4 (motorway ... tertiary, as in the core): about 1,700 pieces of main roads that hang on the core only over small streets, or end at a closed gate.
- Limits, kind 6 value 1: **foot only, no vehicle at all** (`highway=pedestrian`). Such an edge has class 7 and the flag 64 (no motorbikes). Routes for cars, motorbikes and cycles must leave it out;
  that everything can be reached from everywhere holds without these edges, too.
- `flags` 1 (one side of a divided road) is worked out among the small streets only.
- An edge never begins and ends at the same point: a loop has a free point in its middle. Two edges may join the same two points.
- A bollard, a block or a locked gate ends the street on both sides. The two ends are different free points, 1 to 2 m apart.
- A forbidden turn between two streets of different tiles cannot be written; the build reports how many there are (`bans lost between two tiles`).
- `locality` in the search is "Quarter, Town" when a quarter or village lies in or near a town, else one name; empty if no place is near. Names of main roads are in `s` as well,
  those longer than 60 km in all only in and near towns.
- Left out: names that fall under `rules/no_label.yaml` and names that look like the home of a person ("... house", "way to my home"). A name also needs a word for a street or a quarter in English or Telugu
  (road, street, lane, veedhi, nagar, colony, వీధి, రోడ్డు ...; the list is `STREET` in `streets.py`): what stands alone is too often a person or a house. The same holds for the street of a door.
- `s` also has the other names of a street (`alt_name`, `old_name`, `loc_name`, `official_name`) as entries of their own at the same place.

## Build and numbers
`gh workflow run build-travel.yml --ref BRANCH -f task=graph.sh` builds the core and the streets in one job, puts `streets.pmtiles` into the release `tiles`
and hands over `roads-*.bin` and `streets-report.json` (km by class, sizes, stamp) on `try/travel-graph`. The new `roads-*.bin` must be merged for the streets to work: the app compares the stamp.
Reader and writer in Python: `streets.py` (`decode`, `encode`); test: `python -m pytest -q pipelines/travel/test_streets.py`.
