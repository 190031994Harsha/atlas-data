"""Decides whether a run of live.yml has anything to do. Only the standard library: it runs before the packages are installed.

python3 -m pipelines.live.gate FOLDER EVENT   prints go=yes or go=no (for GITHUB_OUTPUT) and the reason on stderr
The timer and a start by hand always go. Other workflows and pushes go only if the official warnings were last read well more than 25 minutes ago:
a green run in which the warnings failed does not count as good, but it is tried again after 10 minutes at the earliest."""
from __future__ import annotations
import datetime as dt, json, sys
from pathlib import Path

ALWAYS = {"schedule", "workflow_dispatch"}
PAUSE, AGAIN = 25, 10  # minutes


def age(text: str, now: dt.datetime) -> float:
    minutes = (now - dt.datetime.fromisoformat(text.replace("Z", "+00:00"))).total_seconds() / 60
    return minutes if minutes >= -2 else float("inf")  # a time in the future is a broken file, not a fresh one


def decide(folder: Path, event: str, now: dt.datetime) -> tuple[bool, str]:
    if event in ALWAYS:
        return True, f"started by {event}"
    try:
        health = json.loads((folder / "health.json").read_text("utf-8"))
        run, warnings = age(health["run_at"], now), age(health["feeds"]["alerts"]["last_good"], now)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return True, "no readable health file"
    return run >= AGAIN and warnings >= PAUSE, f"last run {run:.0f} minutes ago, warnings read {warnings:.0f} minutes ago"


if __name__ == "__main__":
    go, why = decide(Path(sys.argv[1]), sys.argv[2], dt.datetime.now(dt.timezone.utc))
    print(why, file=sys.stderr); print(f"go={'yes' if go else 'no'}")
