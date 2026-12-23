# Bharat Atlas: open data builds

Programs and small published files behind Bharat Atlas, an independent 3D atlas of India with Andhra Pradesh in full depth.
Not a government site.

- `CONTRACT.md`: formats of all published files. `schemas/`: the same for machines.
- `sources.csv`: every source with its licence. Data derived from OpenStreetMap is under the ODbL; other files name their licence in `out/catalog.json`.
- `rules/no_label.yaml`: kinds of places that maps of India may not label. The build removes them.
- `pipelines/`: how the files are made. `out/`: the small files. Tile files are in the release `tiles`.

Code: MIT licence. Contact: contact@bharatatlas.in
