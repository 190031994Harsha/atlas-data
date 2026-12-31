#!/bin/sh
# After branches were joined: every corrected Telugu text, the lines of the project cards and the names go into the sources and out/ again. Half a minute. Where facts3 has its own Telugu for a line (texts_te.tsv) that one stays.
cd "$(dirname "$0")/../.." || exit 1
python -m pipelines.telugu.texts apply pipelines/telugu/fixes.json | head -4
# texts that other teams of the second wave wrote, read on their branches; refused entries are normal (the team has changed the text itself)
for f in pipelines/telugu/fixes/later-*.json; do echo "$f $(python -m pipelines.telugu.texts apply "$f" | grep '"changed"')"; done
python -m pipelines.telugu.texts refresh pipelines/telugu/fixes.json | tail -1
python pipelines/projects/lines.py fill
python -m pipelines.names.apply
python pipelines/names/own.py
python tools/catalog.py | tail -1
python tools/validate.py | tail -3
