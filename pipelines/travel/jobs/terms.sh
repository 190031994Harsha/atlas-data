# Opens a page that needs a full browser and hands over only the sentences that answer our questions about use on another map.
set -euo pipefail
npm install --no-save --no-audit --no-fund playwright@1.66.1 >/dev/null
timeout 200 npx playwright install --with-deps --only-shell chromium >/dev/null
timeout 400 node pipelines/travel/jobs/terms.mjs
