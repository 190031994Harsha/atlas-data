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
