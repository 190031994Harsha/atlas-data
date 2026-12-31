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

**For everybody, not for one kind of patient** (31 December 2026). `ONE_KIND` in `places.py`: hospitals for mothers and children, eyes, teeth, ENT, mental illness, TB, chest, leprosy, cancer or fever are no "government hospital" (`care`); they stay in "any hospital" under a name that says what they are.
Dropped from `care`: Government Maternity Hospital in Tirupati, MCH Adoni, Government Fever Hospital in Guntur, and three maternity hospitals beyond the state line (Ballari, Raichur, Kothagudem). MCH Adoni had hidden the Area hospital of Adoni, which the directory lists at the same address; that one stands there now.
Also dropped: "Area hospital, Gudiwada" at a position in Vizianagaram; it belongs to the old Krishna district and is in the list at its true place (`MISPLACED`).
The check stays at 252 of 260: the three special ones in the state were never counted in it, Gudiwada went, Adoni came.

`recount.py OLD NEW graph.npz` puts such a change into the published files: `places.py` before and after on the same inputs, new minutes only where the nearest place is gone or a new one is nearer. EXTRA then: `geocode_health_centre.csv` of github.com/arka1985/Healthcare_Facility as `health.csv`, the zips of the PMGSY copy, Overture release 2026-12-16.
With the roads of 30 December the old list gave the published minutes for 16,706 of 16,746 rows; the other 40 keep their figures of 22 December.
