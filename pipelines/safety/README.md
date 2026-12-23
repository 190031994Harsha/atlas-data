# Safety data
1. `job.yml` is the workflow: copy it over `.github/workflows/spare-3.yml` on a throw-away branch `try/<name>`, start it there with `gh workflow run spare-3.yml --ref try/<name>`.
2. It reads the cleaned `ap.osm.pbf` (`job_osm.py`), IBTrACS (`tracks.py`) and IMD's climate tables (`job_heat.py`) and hands back `points.json`, `tracks.json`, `check.json`, `heat.txt` on `try/home-safety-out`.
3. Copy `tracks.json` to `out/safety/`. All that follows runs from the root with `PYTHONPATH=.` and needs `shapely pyyaml`.
4. `python pipelines/safety/districts.py points.json` writes `out/safety/district/<code>.json` (also reads `out/travel/along`).
5. `python pipelines/safety/base.py` writes the numbers and the advice, and `advice_proof.json` with the sentence of the page for each line.
6. `python pipelines/safety/past.py` writes floods, droughts and highest temperatures; every entry was read on the page named there.
7. Tests: `python -m pytest pipelines/safety`. Then `python tools/validate.py`.
8. Not there: telephone numbers of hospitals, names of persons, any forecast.
