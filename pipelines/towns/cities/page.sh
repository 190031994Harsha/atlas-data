#!/bin/sh
# Opens pages on a GitHub machine and prints the matching lines: sh page.sh NAME "words|as|regex" https://a https://b ...   (at most 12 addresses, the queue can take 1 to 30 minutes: start it in the background and go on)
# NAME: <slug>-<number>, new for every call. The lines stay on the public throw-away branch try/city-NAME-facts.
name=city-$1; words=$2; shift 2
cd "$(dirname "$0")/../../.." || exit 1
repo=$(git remote get-url origin | sed -E 's#.*[/:]([^/]+/[^/]+)$#\1#; s#\.git$##')
gh workflow run facts.yml --repo "$repo" --ref main -f name="$name" -f words="$words" -f urls="$*" >/dev/null || exit 1
i=0; run=
while [ $i -lt 200 ]; do
  sleep 15; i=$((i + 1))
  [ -n "$run" ] || run=$(gh api "repos/$repo/actions/workflows/facts.yml/runs?per_page=60" --jq "[.workflow_runs[] | select(.display_title==\"facts $name\")][0].id // empty")
  [ -n "$run" ] || continue
  state=$(gh api "repos/$repo/actions/runs/$run" --jq '.status + " " + (.conclusion // "")')
  case "$state" in completed*) break;; esac
done
echo "run $run: $state"
t=$(mktemp -d);
for try in 1 2 3; do git fetch -q --no-tags origin "+refs/heads/try/$name-facts:refs/pages/$name" && break; sleep $((try * 3)); done   # an own ref, no --depth: helpers work side by side and git allows one change of its shallow file at a time
git archive "refs/pages/$name" | tar -x -C "$t"
python3 - "$t" <<'P'
import json, sys
from pathlib import Path
d = Path(sys.argv[1]); print((d / "index.json").read_text("utf-8")[:3000] if (d / "index.json").exists() else "nothing came back")
for f in sorted(d.glob("*.txt")): print(f"--- {f.name}\n{f.read_text('utf-8')}")
P
