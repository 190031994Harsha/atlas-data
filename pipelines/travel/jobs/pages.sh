#!/usr/bin/env bash
# Reads public pages (list in pipelines/travel/pages.txt, at most 12 at a time) for a machine without open internet.
set -euo pipefail
sudo apt-get install -y -qq poppler-utils >/dev/null
python3 tools/fetch.py work/out $(grep -v '^#' pipelines/travel/pages.txt | head -12)
rm -f work/out/*.bin
