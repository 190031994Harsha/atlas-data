# open: what everybody may take, and how sure we are

Runs inside `pages.yml` at the moment of publishing; nothing of it is committed. Form of the two JSON files: `app/src/shell/pages/files.ts` of the app.

| File | Does |
|---|---|
| `downloads.py` | tables (CSV for Excel, UTF-8 with BOM) and outlines (GeoJSON) into `data/open/files/`, list in `downloads.json` |
| `trust.py`, `sets.json` | one row for each data set: hand-written text, counted numbers; `trust.json` |
| `guard.py` | no forbidden name, no personal data, no account name in these files; one find stops the publication |
| `unpack.py` | `space.zip` of the release `tiles` into `data/space/` |
| `finish.py` | `noindex` in every page and `robots.txt` until `SITE_PUBLIC` is `yes`; on an own address full addresses, the picture for messages, `en/`, `te/` and the sitemap; searches the whole site for the account name (own address: a find stops it); stops at 980 MB. `finish.py REPOSITORY --refs` searches all branches |
| `first_view.mjs` | first view of a phone, limit 1.5 MB |

    python pipelines/open/downloads.py --data out --out work/open && python pipelines/open/trust.py --data out --out work/open && python pipelines/open/guard.py work/open
    python -m pytest -q pipelines/open
    gh workflow run pages.yml --ref <branch> -f trial=true        # everything but publishing

- **A file is offered only if every source has `publish=data` in `sources.csv`.** Sources that the published file does not name stand in `HIDDEN` and `HIDDEN_METRICS` in `downloads.py`,
  each with the program that uses them. If a source changes to `data`, or the way a file is made changes, take the entry out: the file then appears by itself.
- New data set: add its catalogue id to a set in `sets.json`, or write a new set. Until then all such files share one row, and the log names each of them.
- `checked` in `sets.json` must be literally true. `null` means that only the builder looked.
