"""Runs the checks that need no download and writes one summary.

    python tools/check_run.py [--out work/check] [--tiles FOLDER] [--site FOLDER] [--history]

Always: validator, facts, privacy of the present files. --tiles: a sample of the tile files. --site: privacy of the built site.
--history: privacy of all branches and old versions of both repositories. The long ones (all names of all tiles, forbidden areas,
pictures, slow phone) run in the workflow `check` started by hand. Exit code 1 = at least one `stop`, or the validator failed.
"""
import argparse, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import check_common as cc

T = Path(__file__).resolve().parent
a = argparse.ArgumentParser(); a.add_argument("--out", default=str(cc.ROOT / "work/check")); a.add_argument("--tiles"); a.add_argument("--site"); a.add_argument("--history", action="store_true")
o = a.parse_args()
jobs = {"validator": [T / "validate.py"], "facts": [T / "check_facts.py", "--out", o.out],
        "privacy": [T / "check_privacy.py", "--out", o.out] + ([] if o.history else ["--tree"]) + (["--site", o.site] if o.site else [])}
if o.tiles:
    jobs["tiles"] = [T / "check_tiles.py", o.tiles, "--out", o.out]


def job(cmd):
    return subprocess.run([sys.executable, *map(str, cmd)], capture_output=True, text=True, timeout=1500)


with ThreadPoolExecutor(4) as pool:
    done = dict(zip(jobs, pool.map(job, jobs.values())))
for name, p in done.items():
    print(p.stdout.rstrip() if name != "validator" else "== validator\n" + p.stdout.rstrip())
    if p.returncode and "stop" not in p.stdout.lower() and name != "validator":
        print(f"!! {name} did not finish:\n{p.stderr[-1500:]}")
bad = [n for n, p in done.items() if p.returncode]
print("\nRESULT:", "no stop finding" if not bad else "look at: " + ", ".join(bad))
sys.exit(1 if bad else 0)
