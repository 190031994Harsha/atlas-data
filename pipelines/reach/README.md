# Minutes to help
How long does it take by car from every village of Andhra Pradesh to a government hospital, health centre, college, station, town, highway, bank, police station?

| Step | Command (`PYTHONPATH=.:pipelines/travel`) | Time |
|---|---|---|
| 0 | `work/ap.osm.pbf` from the release `tiles`; heights `work/dem` (bucket `copernicus-dem-30m`), built-up land `work/wc` (bucket `esa-worldcover`) as in `pipelines/travel/README.md` | 2 min |
| 1 places | `python -m pipelines.reach.places work/ap.osm.pbf work/reach EXTRA` (what belongs into EXTRA stands at the head of the file) | 100 s |
| 2 roads | `python pipelines/reach/graph.py work/ap.osm.pbf work work/reach/graph.npz` | 110 s |
| 3 minutes | `python pipelines/reach/minutes.py work/reach/graph.npz work/reach/raw.npz` | 100 s |
| 4 files | `python pipelines/reach/build.py`, then `python tools/catalog.py` | 3 s |
| check | `python pipelines/reach/pairs.py`, push (starts `reach-check.yml`), then `python pipelines/reach/check.py answers.json` with the file of the branch `try/reach-check` | 3 min |

`speeds.json` holds the speeds. Its first five rows are the table of the route planner in the app; a test of the app compares both. Changing speeds needs only steps 3 and 4.

**Method.** All drivable roads, 1.45 million crossings, village lanes and tracks included; closed, private and unfinished roads are out, ferries too. Slope and built-up land slow a road down. The start is the settlement (or the middle of the village
outline), with the straight way to the nearest road at 10 km/h. One search from all places of a kind at once, against the direction of travel, finds the nearest for everybody.
**No figure** where the position of the village is not known or no road lies within 3 km. A start over 1 km from any road is marked approximate and is not in the list of the farthest.
**Not in it:** waiting, traffic jams, rain, the way of an ambulance to the village.

**Places** come from OpenStreetMap, PMGSY's facility list, the Health Centres Directory and Overture. Below half of the official number a kind is left out (high schools: 6,148 of 12,631).
