"""Memory of the live job. Rows are only added, never removed.
history/alerts-YYYY-MM.json   official warnings that were in force: id, event, title, units, from, until, level, url (month of `from`, Indian time)
history/daily-YYYY-MM.json    {"fires": {date: {district: heat points of that Indian day}}, "rivers": {date: {site: m3/s, model}}}
A day grows while it runs: the largest count of the day stays."""
from __future__ import annotations
import datetime as dt, json
from pathlib import Path
from .common import IST, iso, now


def load(path: Path, empty: dict) -> dict:
    if not path.exists():
        return empty
    return json.loads(path.read_text("utf-8"))  # a damaged file must stop the job, not be replaced by an empty one


def save(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True), "utf-8")


def local(time: str) -> str:
    return dt.datetime.fromisoformat(time.replace("Z", "+00:00")).astimezone(IST).date().isoformat()


def remember(folder: Path, feeds: dict) -> dict:
    """`folder` is the folder of the live files; `feeds` the feeds that were fetched in this run."""
    base = folder / "history"; added = {"alerts": 0, "days": 0}
    alerts = (feeds.get("alerts") or {})
    months: dict[str, dict] = {}
    for a in alerts.get("items", []) + alerts.get("ended", []):
        month = local(a["from"])[:7]
        file = months.setdefault(month, load(base / f"alerts-{month}.json", {"month": month, "source": "src:sachet", "items": []}))
        row = {k: a[k] for k in ("id", "event", "title", "units", "from", "until", "level", "url") if a.get(k) is not None}
        have = next((i for i in file["items"] if i["id"] == a["id"]), None)
        if have is None:
            file["items"].append(row); added["alerts"] += 1
        else:
            have.update(row)  # an ended warning knows less than a running one: nothing is taken away
    for month, file in months.items():
        file["items"].sort(key=lambda i: (i["from"], i["id"])); save(base / f"alerts-{month}.json", file)

    daily: dict[str, dict] = {}

    def day(date: str) -> dict:
        return daily.setdefault(date[:7], load(base / f"daily-{date[:7]}.json", {"month": date[:7], "sources": {"fires": "src:firms", "rivers": "src:open-meteo"}, "fires": {}, "rivers": {}}))

    if feeds.get("fires") and not feeds["fires"].get("missing"):
        counts: dict[str, dict[str, int]] = {}
        for f in feeds["fires"]["items"]:
            if f["units"]: d = counts.setdefault(local(f["time"]), {}); d[f["units"][0]] = d.get(f["units"][0], 0) + 1
        for date, units in counts.items():
            row = day(date)["fires"].setdefault(date, {})
            for unit, n in units.items(): row[unit] = max(n, row.get(unit, 0))
    for r in (feeds.get("rivers") or {}).get("items", []):
        day(r["time"])["rivers"].setdefault(r["time"], {})[r["id"]] = r["flow"]
    for month, file in daily.items():
        file["updated"] = iso(now()); save(base / f"daily-{month}.json", file); added["days"] += len(file["fires"])
    return added
