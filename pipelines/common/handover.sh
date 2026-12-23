#!/usr/bin/env bash
# Puts a folder alone on a branch (orphan commit), so that a cloud session that cannot fetch artifacts can read it.
#   handover.sh FOLDER try/<name>      public branch: only what may be public; needs permissions: contents: write
set -euo pipefail
case "$2" in try/*) ;; *) echo "only branches try/..."; exit 1;; esac
t=$(mktemp -d); cp -r "$1/." "$t/"; cd "$t"
git init -q -b out; git config user.name "Bharat Atlas"; git config user.email "builder@bharatatlas.invalid"
git add -A; git commit -qm "Hand-over"
git push -q --force "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}" "out:refs/heads/$2"
