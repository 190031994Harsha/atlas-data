# Telugu names from sources

`names.json`: id -> [Telugu name, source, way of joining]. By code or by the exact name at the same place; nothing by sound alone, nothing transliterated. The ways are described at the top of `join.py`.

| file | what |
|---|---|
| `fetch.py` | raw rows on a GitHub machine (workflow `spare-1.yml`): cleaned map extract, Wikidata, public dump of Telugu Wikipedia; handed over on the branch `try/telugu-names` |
| `join.py` | `python -m pipelines.names.join HAND`; `... HAND todo` prints the pairs that wait for a reader. `HAND/wikidata.json` is the file of the first pass (branch `try/telugu-out`) |
| `read.txt`, `read_titles.tsv`, `read_tags.tsv` | pairs that were read one by one, with the verdict |
| `apply.py` | writes the names into `out/units/villages`, `out/search`, `out/travel/places.json`, `out/reach`; `apply osm IN OUT` adds `name:te` to the map extract |

Licences: Wikidata CC0; OpenStreetMap ODbL 1.0; Telugu Wikipedia CC BY-SA 4.0 (names as facts, article named in every row).

## So that the names stand on the map as well

The lists and the search have them now. The tiles need these runs, in this order, from `main` after the merge:

1. `gh workflow run build-base.yml --ref main` (puts the names into `ap.osm.pbf` of the release, then builds `base.pmtiles`)
2. `gh workflow run build-places.yml --ref main` and `gh workflow run build-units.yml --ref main` (both read the new extract; `units.py` takes the villages from `names.json`)
3. If somebody rebuilds the search (`search_index`), the journey planner or `out/reach`: `python -m pipelines.names.apply` afterwards. It can be run again at any time.

`fresh=no` in step 1 skips the step that adds the names: use the default.
