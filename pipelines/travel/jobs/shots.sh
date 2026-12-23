#!/usr/bin/env bash
# Pictures of a trial build with open internet. The branch `try/travel` holds the built app, its data and views.json; the pictures come back on `try/travel-shots`.
set -euo pipefail
git fetch -q --depth 1 origin try/travel && mkdir -p _site && git archive FETCH_HEAD | tar x -C _site
npm install --no-save --no-audit --no-fund playwright@1.66.1 >/dev/null && npx playwright install --with-deps --only-shell chromium >/dev/null 2>&1
node tools/shots.mjs _site _site/views.json work/out
