"""Runs all feeds and writes live/<feed>.json, live/history/, live/day.json (lines of the day, after 19:00 Indian time) and live/health.json.

python -m pipelines.live.run FOLDER [--only weather,air] [--force]
FOLDER holds the last good files (branch `live`). A feed that fails keeps its old file; health.json says so."""
from __future__ import annotations
import argparse, datetime as dt, json, os, time, traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from jsonschema import Draft202012Validator
from .common import ROOT, FeedError, iso, now
from . import day
from .history import remember
from .feeds import air, alerts, cyclones, fires, news, quakes, rivers, sea, tides, tirumala, weather, wind

FIRST = [alerts, air, cyclones, fires, quakes, rivers, sea, tirumala, wind, tides, news]
SECOND = [weather]  # reads the result of `air`
SCHEMA = Draft202012Validator(json.loads((ROOT / "schemas/live.schema.json").read_text("utf-8")))
MAX_BYTES = 1_000_000


def when(text: str | None) -> dt.datetime | None:
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00")) if text else None


def one(module, old: dict, force: bool) -> tuple[str, dict | None, dict]:
    name = module.NAME; last = old.get(name); t = time.monotonic()
    good = when(last.get("fetched_at")) if last else None
    if not force and good and now() - good < dt.timedelta(minutes=module.EVERY):
        return name, None, {"status": "kept", "why": "fetched recently"}
    try:
        result = module.run(old)
        errors = [e.message[:120] for e in SCHEMA.iter_errors(result)]
        if errors:
            raise FeedError("does not fit the schema: " + errors[0])
        if len(json.dumps(result, ensure_ascii=False).encode()) > MAX_BYTES:
            raise FeedError("file too large")
        row = {"status": "partly" if result.get("missing") else "ok", "items": len(result["items"])}
        if "found" in result: row["found"] = result["found"]
        if result.get("missing"): row["why"] = "; ".join(result["missing"])[:300]
    except FeedError as e:
        result, row = None, {"status": "failed", "why": str(e)[:300]}
    except Exception as e:  # noqa: BLE001  one broken feed must never stop the others
        traceback.print_exc()
        result, row = None, {"status": "failed", "why": f"error in our program: {type(e).__name__}: {str(e)[:200]}"}
    row["seconds"] = round(time.monotonic() - t, 1)
    return name, result, row


def write(folder: Path, name: str, value: dict) -> None:
    new = folder / f"{name}.new"; new.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), "utf-8"); os.replace(new, folder / f"{name}.json")


def history(folder: Path, old: dict, run: str) -> dict:
    """Row `history` of health.json: a damaged file is named here and stays as it is; the feeds are not touched by it."""
    try:
        added = remember(folder, old, run); errors = added.pop("errors", [])
    except Exception as e:  # noqa: BLE001
        traceback.print_exc(); added, errors = {}, [f"error in our program: {type(e).__name__}: {str(e)[:200]}"]
    return {"status": "failed" if errors else "ok", **({"why": "; ".join(errors)[:300]} if errors else {}), **added, "checked_at": run}


def evening(folder: Path, old: dict, before: dict, problem: str | None) -> dict:
    """The lines of the day (day.py) as a row like that of a feed. `next` = when new lines are expected."""
    t = now(); kept = False
    try:
        result = day.make(folder, old.get(day.NAME), t)
        if result:
            errors = [e.message[:120] for e in SCHEMA.iter_errors(result)]
            if errors: raise FeedError("does not fit the schema: " + errors[0])
            write(folder, day.NAME, result); old[day.NAME] = result
            row = {"status": "partly", "why": f"history: {problem}"[:300]} if problem else {"status": "ok"}
        else:  # not the time for it: a failure stays visible until lines were made again
            kept = True; row = {"status": before.get("status", "ok"), **({"why": before["why"]} if "why" in before else {}), "kept": True}
    except FeedError as e:
        row = {"status": "failed", "why": str(e)[:300]}
    except Exception as e:  # noqa: BLE001
        traceback.print_exc(); row = {"status": "failed", "why": f"error in our program: {type(e).__name__}: {str(e)[:200]}"}
    file = old.get(day.NAME)
    row |= {"items": len(file["items"]) if file else 0, "checked_at": iso(t), "last_good": file["fetched_at"] if file else None, "valid_until": file["valid_until"] if file else None,
            "every": day.EVERY, "next": day.next_time(t)}
    row["failed_in_a_row"] = before.get("failed_in_a_row", 0) + (not kept) if row["status"] == "failed" else 0
    return row


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("folder", type=Path); ap.add_argument("--only", default=""); ap.add_argument("--force", action="store_true")
    a = ap.parse_args(); a.folder.mkdir(parents=True, exist_ok=True); old = {}
    for f in a.folder.glob("*.json"):
        try:
            old[f.stem] = json.loads(f.read_text("utf-8"))
        except ValueError:
            pass
    health = old.pop("health", {}); rows = health.get("feeds", {}); only = set(filter(None, a.only.split(",")))
    for group in (FIRST, SECOND):
        with ThreadPoolExecutor(6) as pool:
            for name, result, row in pool.map(lambda m: one(m, old, a.force), [m for m in group if not only or m.NAME in only]):
                before = rows.get(name, {})
                if result:
                    old[name] = result
                    write(a.folder, name, result)
                kept = row["status"] == "kept"
                if kept:
                    row = {**before, "status": before.get("status", "ok"), "kept": True}
                file = old.get(name)
                row |= {"checked_at": iso(now()), "last_good": file["fetched_at"] if file else None, "valid_until": file["valid_until"] if file else None}
                row["failed_in_a_row"] = before.get("failed_in_a_row", 0) + (not kept) if row["status"] == "failed" else 0
                rows[name] = row; print(f"{name:10}", {k: v for k, v in row.items() if k not in ("checked_at", "valid_until")}, flush=True)
    for m in FIRST + SECOND:  # minutes between two good fetches, 0 = at every run; also for feeds that were not asked for this time
        if m.NAME in rows: rows[m.NAME]["every"] = m.EVERY
    good = [n for n, r in rows.items() if r["status"] != "failed" and n != day.NAME]
    runs = ([iso(now())] + health.get("runs", []))[:96]
    memory = history(a.folder, old, runs[0]); print("history   ", memory, flush=True)
    if not only or day.NAME in only:
        rows[day.NAME] = evening(a.folder, old, rows.get(day.NAME, {}), memory.get("why")); print(f"{day.NAME:10}", rows[day.NAME], flush=True)
    # What started the last runs: shows whether the timer works by itself.
    started = ([{"at": runs[0], "by": os.environ.get("STARTED_BY") or "hand"}] + health.get("started", []))[:96]
    health = {"run_at": runs[0], "runs": runs, "started": started, "history": memory, "feeds": dict(sorted(rows.items()))}
    write(a.folder, "health", health)
    return 0 if good else 1  # the workflow turns red only when nothing worked


if __name__ == "__main__":
    raise SystemExit(main())
