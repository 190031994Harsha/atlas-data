# Plain pages for every place, and the pictures for messages

`make_pages.py` writes about 19,200 plain pages (no scripts, Telugu and English) into the finished site; `make_previews.py` draws one picture for each
mandal and district. Neither result ever goes into git.

    python pipelines/pages/make_previews.py work/previews --imagery imagery.pmtiles --units units.pmtiles      # about 1 minute, 4 processors
    python pipelines/pages/make_pages.py _site --base-url https://example.org/atlas --previews work/previews   # about 5 seconds
    python pipelines/pages/test_pages.py _site        # size, no scripts, every internal link of the finished folder
    python -m pytest pipelines/pages                  # tests

`make_pages.py` needs only Python and PyYAML (for the no-label filter; GitHub machines have it). `make_previews.py` needs
`pip install pmtiles mapbox-vector-tile shapely numpy pillow`; Pillow must have libraqm (the wheels have it), else it stops. Fonts: `fonts/`, Anek Telugu, OFL (`fonts/OFL.txt`).

| Address | Page |
|---|---|
| `places/` | the 28 districts; `places/sources/` = all sources of the village pages with links |
| `d/<code>/` | district: mandals, towns, projects; all numbers in `d/<code>/2/`, `3/` |
| `m/<code>/` | mandal: numbers, projects, villages; if the list does not fit, it stands in `m/<code>/2/`, `3/` ...; `p.jpg` = picture for messages |
| `v/<code>/`, `t/<code>/` | village, town |

## Lines for `pages.yml` (its owner adds them)
1. In `env` of the job: `SITE_PUBLIC: "${{ vars.SITE_PUBLIC }}"`.
2. `actions/configure-pages` moves **up**, before the pages are written, and gets an id:

       - id: pages
         uses: actions/configure-pages@v6
3. After "Add small files and tiles", before the upload:

       - name: Plain pages for every place
         env: { GH_TOKEN: "${{ github.token }}", BASE_URL: "${{ steps.pages.outputs.base_url }}" }
         run: |
           set -euo pipefail
           mkdir -p previews
           gh release download tiles --repo "$GITHUB_REPOSITORY" --pattern previews.zip --dir . && unzip -q -o previews.zip -d previews || echo "no previews yet"
           public=(); if [ "${SITE_PUBLIC:-}" = yes ]; then public=(--public); fi
           python3 data/pipelines/pages/make_pages.py _site --base-url "$BASE_URL" --data data/out --previews previews "${public[@]}"
           if [ "${SITE_PUBLIC:-}" = yes ]; then cp _site/robots-places.txt _site/robots.txt; fi
           test "$(du -sm --apparent-size _site | cut -f1)" -lt 980
4. The old size test there, `du -sm _site`, counts blocks of the disk: 19,200 folders with small files count about twice their bytes. Use `--apparent-size` there too.

Without `--public` every page carries `noindex`, and no sitemap is written. With it: `sitemap-places.xml` and `robots-places.txt`.

## Size
Measured 23 December 2026: 19,214 pages, 94 MB, previews 18 MB (the order said 60 MB; both languages and all numbers do not fit into it). If the site has to become smaller, `--lean` leaves
the smaller census rows out of the village pages: 80 MB. The style is one shared file, `places/p.css`; the pages can be read without it.

## Decisions
- Statuses of projects are never added up. A project without a position (820 of 951) is never "near"; it stands on the page of its district. Problems of the whole state are left out.
- Approximate villages: no distances, buildings or area; projects are those near the middle of the mandal. The same holds for villages drawn more than 4.5 km
  outside the box of their own mandal (a mismatch in the outlines); these are never offered as neighbours either.
- Buildings are left out where they cannot belong to the place (outline of the map wrong): village larger than its mandal, more than 3 buildings per person or fewer than half as many as homes of 2011; mandal with a shared outline,
  more buildings than people or fewer than a tenth. The page says so. The same rule is `misfit` in the story of the app.
- Nobody counted in 2011: the page says so and gives no shares. Shares of castes and tribes stand last in the table, never in a sentence.
- Files of other builders, used when they exist: `out/stats/extra/*.json` (form in `docs/orders/c-finish-facts.md`), and `out/reach/villages-<district>.json` in this form, otherwise skipped:
  `{"as_of", "source", "kinds": {kind: {"en", "te"}}, "villages": {code: {kind: [minutes, km, name]}}}`.
