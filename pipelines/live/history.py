"""Memory of the live job. Rows are only added, never removed.
history/alerts-YYYY-MM.json   official warnings that were in force: id, event, title, units, from, until, level, url (month of `from`, Indian time)
history/daily-YYYY-MM.json    {"fires": {date: {district: heat points of that Indian day}}, "rivers": {date: {site: m3/s, model}}, "day": {date: record}}
A day grows while it runs: the largest count of the day stays.

The record of a day (Indian time) is what `day.py` makes its lines from:
  runs, read       times of all runs, and of the runs in which every official warning could be read
  now_high/now_low highest and lowest `now.t` that a run saw {t, title, time}
  rain, high, low  model for the whole day, from the last run of that day: {time, places: {place: mm}} and {t, title, time, places}
  warnings         {id: warning issued or in force on that day}; quakes {id: ...} inside the state or near it
  tirumala         daily notice posted on that day; heat {time of the last file} (the counts stand in `fires`)
  waves, notices   highest wave of the model, INCOIS notices that cover the day; air worst index; cyclones {id: last position}"""
from __future__ import annotations
import datetime as dt, json, os, re
from pathlib import Path
from .common import IST, iso, km, now
from .places import PLACES

BROKEN = (ValueError, KeyError, TypeError, AttributeError, IndexError, OSError)


def load(path: Path, empty: dict) -> dict:
    if not path.exists():
        return empty
    try:
        value = json.loads(path.read_text("utf-8"))
    except ValueError as e:
        raise ValueError(f"{path.name} is damaged") from e
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} is damaged")
    return value  # a damaged file is reported and left as it is, never replaced by an empty one


def save(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_suffix(".new")  # first beside it, then in its place: a run that is cut off leaves the old file whole
    new.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True), "utf-8"); os.replace(new, path)


def moment(time: str) -> dt.datetime:
    t = dt.datetime.fromisoformat(time.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=IST)  # a bare date is an Indian day


def local(time: str) -> str:
    return moment(time).astimezone(IST).date().isoformat()


def load_month(folder: Path, month: str) -> dict:
    file = load(folder / f"history/daily-{month}.json", {"month": month, "sources": {"fires": "src:firms", "rivers": "src:open-meteo"}})
    for part in ("fires", "rivers", "day"): file.setdefault(part, {})
    return file


# ---------- parts of the record; each gets the feed and `rec(date)` ----------
def day_warnings(feed: dict, rec) -> None:
    today = local(feed["fetched_at"]); yesterday = (dt.date.fromisoformat(today) - dt.timedelta(days=1)).isoformat()
    if not feed.get("missing"):  # with a warning that could not be opened nobody can say "none"
        r = rec(today); r["read"] = sorted({*r.get("read", []), feed["fetched_at"]})
    for a in feed.get("items", []) + feed.get("ended", []):
        row = {k: a[k] for k in ("event", "title", "units", "from", "until", "level", "time") if a.get(k) is not None}
        end = local(iso(moment(a["until"]) - dt.timedelta(seconds=1)))
        for date in (yesterday, today):
            if local(a["from"]) <= date <= end or (a.get("time") and local(a["time"]) == date):
                rec(date).setdefault("warnings", {}).setdefault(a["id"], {}).update(row)


def day_weather(feed: dict, rec) -> None:
    read = feed["fetched_at"]; date = local(read); items = feed["items"]
    if not items:
        return
    r = rec(date)
    for i in items:
        t = i["now"].get("t")
        if t is None or local(i["time"]) != date: continue
        row = {"t": t, "title": i["title"], "time": i["time"]}
        if "now_high" not in r or t > r["now_high"]["t"]: r["now_high"] = row
        if "now_low" not in r or t < r["now_low"]["t"]: r["now_low"] = row
    if r.get("rain", {}).get("time", "") > read:
        return
    days = [(i, next((d for d in i.get("days", []) if d["date"] == date), None)) for i in items]
    rain = {i["id"]: d["rain"] for i, d in days if d and d.get("rain") is not None}
    if rain: r["rain"] = {"time": read, "places": {**r.get("rain", {}).get("places", {}), **rain}}
    for key, field, best in (("high", "max", max), ("low", "min", min)):
        have = [(d[field], i["title"]) for i, d in days if d and d.get(field) is not None]
        if have:
            t, title = best(have, key=lambda h: h[0]); r[key] = {"t": t, "title": title, "time": read, "places": len(have)}


def day_quakes(feed: dict, rec) -> None:
    for q in feed["items"]:
        if q.get("units") or q.get("ap"):  # `units` is filled only inside the state
            rec(local(q["time"])).setdefault("quakes", {}).setdefault(q["id"], {}).update({k: q[k] for k in ("mag", "text", "time", "level", "units", "ap") if q.get(k) is not None})


def day_tirumala(feed: dict, rec) -> None:
    for i in feed["items"]:
        rec(local(i["time"]))["tirumala"] = {k: i[k] for k in ("day", "pilgrims", "wait_h", "time", "level") if i.get(k) is not None}


def span(text: str) -> tuple[str, str] | None:
    """'during  17:30 hours on 30-12-2026 to 23:30 hours on 01-01-2027' in a notice of INCOIS."""
    m = re.search(r"(\d\d:\d\d) hours on (\d\d-\d\d-\d{4}) to (\d\d:\d\d) hours on (\d\d-\d\d-\d{4})", text)
    try:
        return tuple(iso(dt.datetime.strptime(f"{d} {t}", "%d-%m-%Y %H:%M").replace(tzinfo=IST)) for t, d in ((m[1], m[2]), (m[3], m[4]))) if m else None
    except ValueError:
        return None


def day_sea(feed: dict, rec) -> None:
    date = local(feed["fetched_at"]); r = rec(date)
    for i in feed["items"]:
        if i.get("kind") == "alert":
            during = span((i.get("text") or {}).get("en", ""))
            if local(i["time"]) != date and not (during and local(during[0]) <= date <= local(during[1])): continue
            r.setdefault("notices", {}).setdefault(i["id"], {}).update({"title": i["title"], "time": i["time"], "level": i["level"], "seen": feed["fetched_at"],
                                                                        **({"from": during[0], "until": during[1]} if during else {})})
        elif i.get("height") is not None and local(i["time"]) == date and i["height"] > r.get("waves", {}).get("height", -1):
            r["waves"] = {"height": i["height"], "title": i["title"], "time": i["time"], "level": i["level"]}


def day_air(feed: dict, rec) -> None:
    for i in feed["items"]:
        r = rec(local(i["time"]))
        if i.get("index") is not None and i["index"] > r.get("air", {}).get("index", -1):
            r["air"] = {"index": i["index"], "title": i["title"], "time": i["time"], "model": bool(i.get("model"))}


def day_cyclones(feed: dict, rec) -> None:
    date = local(feed["fetched_at"])
    for i in feed["items"]:
        if moment(feed["fetched_at"]) - moment(i["time"]) > dt.timedelta(hours=36): continue  # only what is there now, no look back
        distance, place = min((km(*i["at"], p[3], p[4]), p) for p in PLACES)
        rec(date).setdefault("cyclones", {}).setdefault(i["id"], {}).update({"title": i["title"], "time": i["time"], "level": i["level"], "km": round(distance),
                                                                              "near": {"en": place[1], "te": place[2]}, "by": i.get("by", feed["source"])})


RECORD = {"alerts": day_warnings, "weather": day_weather, "quakes": day_quakes, "tirumala": day_tirumala, "sea": day_sea, "air": day_air, "cyclones": day_cyclones}


# ---------- all together ----------
def remember(folder: Path, feeds: dict, run: str | None = None) -> dict:
    """`folder` is the folder of the live files, `feeds` the last good feeds, `run` the time of this run. What fails stands in `errors`; the rest is kept."""
    base = folder / "history"; added: dict = {"alerts": 0, "days": 0}; errors: list[str] = []

    def failed(what: str, e: Exception) -> None:
        text = f"{what}: {e if type(e) is ValueError else type(e).__name__ + ': ' + str(e)}"[:140]
        if text not in errors: errors.append(text)

    alerts = (feeds.get("alerts") or {})
    months: dict[str, dict | None] = {}
    for a in alerts.get("items", []) + alerts.get("ended", []):
        try:
            month = local(a["from"])[:7]
            if month not in months:
                months[month] = None  # stays None if the file is damaged: it is not touched
                months[month] = load(base / f"alerts-{month}.json", {"month": month, "source": "src:sachet", "items": []})
            file = months[month]
            if file is None: continue
            row = {k: a[k] for k in ("id", "event", "title", "units", "from", "until", "level", "url") if a.get(k) is not None}
            have = next((i for i in file["items"] if i["id"] == a["id"]), None)
            if have is None:
                file["items"].append(row); added["alerts"] += 1
            else:
                have.update(row)  # an ended warning knows less than a running one: nothing is taken away
        except BROKEN as e:
            failed("warnings", e)
    for month, file in months.items():
        if file is not None:
            try:
                file["items"].sort(key=lambda i: (i["from"], i["id"])); save(base / f"alerts-{month}.json", file)
            except BROKEN as e:
                failed("warnings", e)

    daily: dict[str, dict | None] = {}

    def month_of(date: str) -> dict:
        month = date[:7]
        if month not in daily:
            daily[month] = None; daily[month] = load_month(folder, month)
        if daily[month] is None:
            raise ValueError(f"daily-{month}.json is damaged")
        return daily[month]

    def rec(date: str) -> dict:
        return month_of(date)["day"].setdefault(date, {})

    def runs() -> None:
        if run: r = rec(local(run)); r["runs"] = sorted({*r.get("runs", []), run})

    def heat() -> None:
        fires = feeds.get("fires")
        if not fires or fires.get("missing"): return
        counts: dict[str, dict[str, int]] = {}
        for f in fires["items"]:
            if f["units"]: d = counts.setdefault(local(f["time"]), {}); d[f["units"][0]] = d.get(f["units"][0], 0) + 1
        for date, units in counts.items():
            row = month_of(date)["fires"].setdefault(date, {})
            for unit, n in units.items(): row[unit] = max(n, row.get(unit, 0))
            if fires.get("fetched_at"): r = rec(date); r["heat"] = {"time": max(fires["fetched_at"], r.get("heat", {}).get("time", ""))}

    def rivers() -> None:
        for r in (feeds.get("rivers") or {}).get("items", []):
            month_of(r["time"])["rivers"].setdefault(r["time"], {})[r["id"]] = r["flow"]

    def part(name: str):
        return lambda: RECORD[name](feeds[name], rec) if (feeds.get(name) or {}).get("fetched_at") else None

    for name, step in [("runs", runs), ("fires", heat), ("rivers", rivers), *((n, part(n)) for n in RECORD)]:
        try:
            step()
        except BROKEN as e:
            failed(name, e)
    for month, file in daily.items():
        if file is not None:
            try:
                file["updated"] = iso(now()); save(base / f"daily-{month}.json", file); added["days"] += len(file["fires"])
            except BROKEN as e:
                failed("daily", e)
    if errors: added["errors"] = errors
    return added
