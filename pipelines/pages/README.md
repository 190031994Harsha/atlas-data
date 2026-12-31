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
| `d/<code>/` | district: mandals, towns, projects; all numbers in `d/<code>/2/` |
| `m/<code>/` | mandal: numbers, projects, villages; if the list does not fit, it stands in `m/<code>/2/`, `3/` ...; `p.jpg` = picture for messages |
| `v/<code>/`, `t/<code>/` | village, town |

## Lines for `pages.yml` (they are in it; nothing changed on 31 December)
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
Measured 31 December 2026 with the data of that day and `du -s --apparent-size --block-size=1`, picture lines for messages included, the pictures themselves (18 MB) not:
before 130.5 MB (19,562 pages; the 94 MB of 23 December had grown with the minutes by car), now under 60 MB (18,881 pages). `--lean` still leaves the smaller census rows out.
How: the words of the rows of numbers (label, date, source, kind, both languages) stand once in a style file, not 17,957 times:
- `<p id=ab3>21<i>30</i>` = value here and in the unit above; `places/p.css` (villages, 10 KB), `m.css` (mandals), `d.css` (districts, towns) say what `ab3` means. `Atlas.label` makes the mark from the words
  themselves, so an old style file in the memory of a phone can lack a label but never show a wrong one; if two texts meet, one mark gets longer.
- The box carries `hidden`, and only the style file lifts it: without that file no number stands there without its words. Text, links, projects and neighbours can be read without it.
- The price: search engines, "find in page", copying and the reading view of a browser do not get the labels of the table (the text above it they do). Screen readers read them.
- All numbers of a district fit on one page now: `d/<code>/3/` and higher are gone.

## Text of a village page
People, buildings and tap water stand in the same words as in the app (`Atlas.story` follows `modules/village/story/rules.ts`). `story.json` holds the sentences of 400 villages, written by the app itself;
a test compares them. After a change of the rules or of the figures write it again, in `app/` of the other repository:
`ALL=1 WRITE=../../atlas-data/pipelines/pages/story.json npx vitest run tests/village-all.test.ts`

## Decisions
- Statuses of projects are never added up. A project without a position (820 of 951) is never "near"; it stands on the page of its district. Problems of the whole state are left out.
- Approximate villages: no distances, buildings or area; projects are those near the middle of the mandal. The same holds for villages drawn more than 4.5 km
  outside the box of their own mandal (a mismatch in the outlines); these are never offered as neighbours either.
- Buildings are left out where they cannot belong to the place (outline of the map wrong): village larger than its mandal, more than 3 buildings per person or fewer than half as many as homes of 2011; mandal with a shared outline,
  more buildings than people or fewer than a tenth. The page says so. The same rule is `misfit` in the story of the app.
- Nobody counted in 2011: the page says so and gives no shares. Shares of castes and tribes stand last in the table, never in a sentence. The text for messages names people and buildings only.
- Files of other builders, used when they exist: `out/stats/extra/*.json` (form in `docs/orders/c-finish-facts.md`), and `out/reach/villages-<district>.json` in this form, otherwise skipped:
  `{"as_of", "source", "kinds": {kind: {"en", "te"}}, "villages": {code: {kind: [minutes, km, name]}}}`.
