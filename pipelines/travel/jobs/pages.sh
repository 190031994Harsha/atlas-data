#!/usr/bin/env bash
# Reads public pages (list in pipelines/travel/pages.txt, at most 12 at a time) for a machine without open internet.
set -euo pipefail
sudo apt-get install -y -qq poppler-utils >/dev/null
python3 tools/fetch.py work/out $(grep -v '^#' pipelines/travel/pages.txt | head -12)
rm -f work/out/*.bin
# no numbers or addresses of persons, even on a scratch branch
sed -i -E "s/[[:alnum:]._+-]+@[[:alnum:].-]+/(address)/g; s/(\\+?91[- ]?)?[6-9][0-9]{4}[- ]?[0-9]{5}/(number)/g" work/out/*.txt
