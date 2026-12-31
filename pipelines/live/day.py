"""What happened today in Andhra Pradesh: at most five lines, made by rules from the record in history/daily-*.json. No language model, no judgement.

After 19:00 Indian time every run writes the lines of the day anew. They hold until 12:00 of the next day. If no run came after 19:00, the first run
before noon of the next day makes them late (`late: true`). Between those times nothing is made.
Order: warning in force; warnings of the day; cyclone, notices for the sea; rain or heat; earthquake inside the state; Tirumala; heat points.
A line stands only if there is something to say: nothing fills up to five. Lines name the date, because they are still read the next morning."""
from __future__ import annotations
import datetime as dt
from pathlib import Path
from .common import FeedError, IST, feed, iso, now, units
from .feeds.alerts import EVENTS
from .history import load_month, local, moment
from .no_label import name_ok
from .places import PLACES

NAME = "day"
EVERY = 1440
EVENING, NOON = 19, 12  # hours, Indian time
MOST = 5
GAP = dt.timedelta(hours=3)
RAINY = 2.5  # mm: a "rainy day" of the India Meteorological Department
WAVES = 2.5  # m, as in the feed `sea`
NEAR = 1000  # km: farther cyclones are named only from level 2
CREDIT = {"src:sachet": "NDMA SACHET", "src:incois": "INCOIS, Ministry of Earth Sciences", "src:jtwc": "Joint Typhoon Warning Center", "src:gdacs": "GDACS",
          "src:open-meteo": "Open-Meteo.com (CC BY 4.0), model", "src:usgs-quakes": "United States Geological Survey", "src:ttd": "Tirumala Tirupati Devasthanams",
          "src:firms": "NASA FIRMS"}
MONTHS = [("January", "జనవరి"), ("February", "ఫిబ్రవరి"), ("March", "మార్చి"), ("April", "ఏప్రిల్"), ("May", "మే"), ("June", "జూన్"), ("July", "జూలై"),
          ("August", "ఆగస్టు"), ("September", "సెప్టెంబర్"), ("October", "అక్టోబర్"), ("November", "నవంబర్"), ("December", "డిసెంబర్")]


# ---------- words ----------
def on(date: str) -> tuple[str, str]:
    d = dt.date.fromisoformat(date); en, te = MONTHS[d.month - 1]
    return f"{d.day} {en}", f"{te} {d.day}"


def clock(time: str, date: str) -> tuple[str, str]:
    """Indian time, with the day only if it is another one than `date`."""
    hour = moment(time).astimezone(IST).strftime("%H:%M")
    if local(time) == date: return hour, hour
    en, te = on(local(time)); return f"{hour} on {en}", f"{te}, {hour}"


def in_te(name: str) -> str:
    """'in <place>': విజయనగరంలో, కర్నూలులో."""
    return name + ("\u200c" if name.endswith("్") else "") + "లో"


def joined(parts: list[str]) -> str:
    return " and ".join(filter(None, [", ".join(parts[:-1]), parts[-1]]))


def few(names: list[dict], most: int = 4) -> tuple[str, str]:
    en, te = [n["en"] for n in names], [n.get("te", n["en"]) for n in names]; more = len(names) - most
    if more > 0:
        return f"{', '.join(en[:most])} and {more} more", f"{', '.join(te[:most])}, మరో {more}"
    return joined(en), ", ".join(te)


def districts(ids) -> list[dict]:
    names = {unit: name for unit, name, *_ in units().rows}
    return sorted((names[u] for u in set(ids) if u in names), key=lambda n: n["en"])


def entry(kind: str, en: str, te: str, source: str, time: str, level: int = 1, **more) -> dict:
    return {"id": f"day:{kind}", "kind": kind, "text": {"en": en, "te": te}, "source": source, "time": time, "level": level, **more}


# ---------- were the warnings read? ----------
def reading(reads: list[str], before: str | None, date: str, end: dt.datetime) -> list[tuple[str, str]] | None:
    """None = read over the whole day without a gap longer than 3 hours. Otherwise the stretches in which they were read, first and last reading of each.
    `before` is the last reading of the day before: a gap that began before midnight counts in full."""
    if not reads:
        return []
    edge = moment(before) if before else dt.datetime.combine(dt.date.fromisoformat(date), dt.time(), IST); parts = [[reads[0], reads[0]]]
    for a, b in zip(reads, reads[1:]):
        if moment(b) - moment(a) > GAP: parts.append([b, b])
        else: parts[-1][1] = b
    if len(parts) == 1 and moment(reads[0]) - edge <= GAP and end - moment(reads[-1]) <= GAP:
        return None
    return [tuple(p) for p in parts]


def hours(parts: list[tuple[str, str]], date: str) -> tuple[str, str]:
    t = [(clock(a, date)[0], clock(b, date)[0]) for a, b in parts]
    if len(t) == 1 and t[0][0] == t[0][1]: return f"only once, at {t[0][0]}", f"{t[0][0]}కి ఒక్కసారి మాత్రమే"
    if len(t) > 3: return f"only between {t[0][0]} and {t[-1][1]}, with gaps of more than 3 hours", f"{t[0][0]}, {t[-1][1]} మధ్య మాత్రమే, 3 గంటలకు మించిన విరామాలతో"
    return ("only " + joined([f"at {a}" if a == b else f"from {a} to {b}" for a, b in t]),
            ", ".join(f"{a}కి" if a == b else f"{a} నుంచి {b} వరకు" for a, b in t) + " మాత్రమే")


# ---------- the lines ----------
def kind(w: dict) -> tuple[str, str]:
    event = w.get("event") or w["title"]["en"].split(":")[0]
    return event if name_ok(event) else "Other", EVENTS.get(event.lower(), event if name_ok(event) else "ఇతర హెచ్చరిక")


def in_force(r: dict, date: str, t: dt.datetime) -> dict | None:
    """Warnings that run at this moment, or, if there is none, those that are about to begin."""
    at = iso(t); rows = sorted(r.get("warnings", {}).values(), key=lambda w: (-w["level"], w["until"]))
    running = [w for w in rows if w["from"] <= at < w["until"]]; soon = [w for w in rows if w["from"] > at]; show = running or soon
    if not show:
        return None
    w = show[0]; title = w["title"]; end = clock(w["until"], date); start = clock(w["from"], date); here = clock(at, date); n = len(show) - 1
    if len(title["en"]) > 110 or "te" not in title or not (name_ok(title["en"]) and name_ok(title["te"])):  # long lists of mandals: the districts are enough
        event = kind(w); names = few(districts(w.get("units", [])) or [{"en": "Andhra Pradesh", "te": "ఆంధ్రప్రదేశ్"}]); title = {"en": f"{event[0]}: {names[0]}", "te": f"{event[1]}: {names[1]}"}
    if running:
        en, te = f"In force at {here[0]}: {title['en']}, until {end[0]}.", f"{here[1]}కి అమల్లో ఉన్న అధికారిక హెచ్చరిక: {title['te']}, {end[1]} వరకు."
        if n: en += f" {n} more in force."; te += f" మరో {n} కూడా అమల్లో {'ఉంది' if n == 1 else 'ఉన్నాయి'}."
        if soon: en += f" {len(soon)} more to begin later."; te += f" తర్వాత మొదలయ్యేవి: {len(soon)}."
    else:
        en, te = f"Official warning that begins at {start[0]}: {title['en']}, until {end[0]}.", f"{start[1]}కి మొదలయ్యే అధికారిక హెచ్చరిక: {title['te']}, {end[1]} వరకు."
        if n: en += f" {n} more to begin."; te += f" మొదలయ్యేవి మరో {n}."
    return entry("in_force" if running else "soon", en, te, "src:sachet", at, w["level"], until=max(x["until"] for x in show), **{"from": min(x["from"] for x in show)})


def warnings(r: dict, date: str, parts: list | None, t: dt.datetime) -> dict:
    reads = r.get("read", []); rows = list(r.get("warnings", {}).values()); en, te = on(date); last = reads[-1] if reads else None
    only = hours(parts, date) if parts else None
    if not rows:
        if last is None:
            return entry("warnings", f"The official warnings could not be read on {en}.", f"{te}న అధికారిక హెచ్చరికలను చూడలేకపోయాం.", "src:sachet", iso(t), gap=True)
        if only:
            return entry("warnings", f"We saw no official warning on {en}, but we could read the warnings {only[0]}.",
                         f"{te}న అధికారిక హెచ్చరికలేవీ కనిపించలేదు; అయితే వాటిని {only[1]} చూడగలిగాం.", "src:sachet", last, gap=True)
        until = clock(last, date)[0]
        return entry("warnings", f"The official warning service SACHET showed no warning for Andhra Pradesh on {en}, up to {until}.",
                     f"{te}న {until} వరకు అధికారిక హెచ్చరికల సేవ SACHETలో ఆంధ్రప్రదేశ్‌కు హెచ్చరికలేవీ లేవు.", "src:sachet", last)
    count: dict[tuple, int] = {}
    for w in rows: count[kind(w)] = count.get(kind(w), 0) + 1
    order = sorted(count.items(), key=lambda c: (-c[1], c[0])); n = len(rows); where = districts(u for w in rows for u in w.get("units", [])); names = few(where) if where else None
    until = clock(last, date)[0] if last else ""
    text_en = f"{n} official warning{'s' * (n != 1)} on {en}{', up to ' + until if last else ''}: {', '.join(f'{k[0].lower()} {c}' for k, c in order)}"
    text_te = f"{te}న{' ' + until + ' వరకు' if last else ''} {n} అధికారిక హెచ్చరిక{'లు' * (n != 1)}: {', '.join(f'{k[1]} {c}' for k, c in order)}"
    if names: text_en += f"; district{'s' * (len(where) != 1)}: {names[0]}"; text_te += f"; {'జిల్లాలు' if len(where) != 1 else 'జిల్లా'}: {names[1]}"
    text_en += "."; text_te += "."
    if only: text_en += f" We could read them {only[0]}; there may have been more."; text_te += f" వాటిని {only[1]} చూడగలిగాం; మరికొన్ని ఉండి ఉండవచ్చు."
    elif not last: text_en += " The full list could not be read on that day; there may have been more."; text_te += " ఆ రోజు పూర్తి జాబితాను చూడలేకపోయాం; మరికొన్ని ఉండి ఉండవచ్చు."
    return entry("warnings", text_en, text_te, "src:sachet", last or iso(t), max(w["level"] for w in rows), count=n, **({} if parts is None else {"gap": True}))


def cyclone(r: dict, date: str) -> dict | None:
    rows = [c for c in r.get("cyclones", {}).values() if (c["km"] <= NEAR or c["level"] >= 2) and name_ok(c["title"]["en"])]
    if not rows:
        return None
    c = min(rows, key=lambda c: (-c["level"], c["km"])); far = f"{round(c['km'], -1):,}"; at = clock(c["time"], date); by = "GDACS" if c["by"] == "src:gdacs" else "JTWC"
    return entry("cyclone", f"{c['title']['en']}. Centre about {far} km from {c['near']['en']} at {at[0]} ({by}). Official warnings: IMD.",
                 f"{c['title'].get('te', c['title']['en'])}. {at[1]}కి తుఫాను కేంద్రం {c['near']['te']} నుంచి సుమారు {far} కి.మీ. దూరంలో ఉంది ({by}). అధికారిక హెచ్చరికలు: IMD.", c["by"], c["time"], c["level"])


def sea(r: dict, date: str) -> dict | None:
    rows = list(r.get("notices", {}).values())
    if rows:
        groups: dict[str, list] = {}; en, te = [], []
        for n in rows: groups.setdefault(n["title"]["en"].split(": coast of ")[0], []).append(n)
        for word, ns in groups.items():
            coast = {n["title"]["en"].split(": coast of ")[-1]: n["title"]["te"].split(" తీరం: ")[0] for n in ns}; names = few([{"en": k, "te": v} for k, v in coast.items()])
            ends = [n["until"] for n in ns if n.get("until")]; stop = clock(max(ends), date) if ends else None; what = ns[0]["title"]["te"].split(" తీరం: ")[-1]
            en.append(f"{word if not en else word.lower()} for the coast of {names[0]}" + (f", until {stop[0]}" if stop else ""))
            te.append(f"{names[1]} {'తీరంలో' if len(coast) == 1 else 'తీరాల్లో'} {what}" + (f", {stop[1]} వరకు" if stop else ""))
        return entry("sea", f"{'; '.join(en)} (INCOIS).", f"{'; '.join(te)} (INCOIS).", "src:incois", max(n.get("seen") or n["time"] for n in rows), max(n["level"] for n in rows))
    w = r.get("waves")
    if not w or w["height"] < WAVES:
        return None
    at = clock(w["time"], date)[0]
    return entry("sea", f"Highest waves we read on {on(date)[0]}: {w['height']} m {w['title']['en'].removeprefix('Sea ')} at {at} (model).",
                 f"{on(date)[1]}న చూసిన వాటిలో అత్యధిక అలల ఎత్తు: {at}కి {in_te(w['title']['te'])} {w['height']} మీ. (మోడల్ అంచనా).", "src:open-meteo", w["time"], w["level"])


def weather(r: dict, date: str) -> dict | None:
    """One line: rain, or the highest and lowest temperature. Only if the model was read at 16:00 or later: before that much of the day is still a forecast."""
    def fresh(row: dict | None) -> bool:
        return bool(row) and moment(row["time"]).astimezone(IST).hour >= 16

    rain, high, low = r.get("rain"), r.get("high"), r.get("low"); en, te = on(date); names = {f"w:{p[0]}": {"en": p[1], "te": p[2]} for p in PLACES}
    heat = (3 if high["t"] >= 47 else 2 if high["t"] >= 45 else 1) if fresh(high) else 0
    if fresh(rain):
        pid, mm = max(rain["places"].items(), key=lambda p: p[1]); wet = 3 if mm >= 115.6 else 2 if mm >= 64.5 else 1
        if mm >= RAINY and pid in names and wet >= heat:
            at = clock(rain["time"], date)[0]; n = len(rain["places"])
            return entry("rain", f"Most rain on {en} among {n} places of the atlas: {mm} mm in {names[pid]['en']} (model, as of {at}).",
                         f"{te}న అట్లాస్‌లోని {n} ప్రాంతాల్లో అత్యధిక వర్షం {in_te(names[pid]['te'])}: {mm} మి.మీ. (మోడల్ అంచనా, {at} సమయానికి).", "src:open-meteo", rain["time"], wet)
    if not heat:
        return None
    at = clock(high["time"], date)[0]; n = high["places"]; cool = low if fresh(low) else None
    return entry("heat", f"Highest temperature on {en} among {n} places of the atlas: {high['t']} °C in {high['title']['en']}" + (f"; lowest: {cool['t']} °C in {cool['title']['en']}" if cool else "") + f" (model, as of {at}).",
                 f"{te}న అట్లాస్‌లోని {n} ప్రాంతాల్లో అత్యధిక ఉష్ణోగ్రత {in_te(high['title']['te'])} {high['t']} °C" + (f"; అత్యల్పం {in_te(cool['title']['te'])} {cool['t']} °C" if cool else "") + f" (మోడల్ అంచనా, {at} సమయానికి).",
                 "src:open-meteo", high["time"], heat)


def quake(r: dict, date: str) -> dict | None:
    rows = [q for q in r.get("quakes", {}).values() if q.get("units")]
    if not rows:
        return None
    q = max(rows, key=lambda q: q["mag"]); at = clock(q["time"], date)[0]; n = len(rows) - 1; en, te = on(date)
    return entry("quake", f"Earthquake of magnitude {q['mag']} on {en} at {at}, {q['text']['en']} (USGS)." + (f" {n} more on that day." if n else ""),
                 f"{te}న {at}కి {q['text']['te']} {q['mag']} తీవ్రతతో భూకంపం (USGS)." + (f" ఆ రోజు మరో {n} {'భూకంపం' if n == 1 else 'భూకంపాలు'}." if n else ""), "src:usgs-quakes", q["time"], q["level"])


def tirumala(r: dict, date: str) -> dict | None:
    t = r.get("tirumala")
    if not t:
        return None
    day = on(t["day"]); posted = on(date); span = "–".join(map(str, t["wait_h"])) if t.get("wait_h") else None
    return entry("tirumala", f"Tirumala: {t['pilgrims']:,} pilgrims on {day[0]}" + (f"; waiting time without a time slot about {span} hours" if span else "") + f" (temple notice of {posted[0]}).",
                 f"తిరుమల: {day[1]}న {t['pilgrims']:,} మంది భక్తులు" + (f"; టోకెన్ లేని సర్వదర్శనానికి సుమారు {span} గంటలు" if span else "") + f" (టీటీడీ, {posted[1]} ప్రకటన).", "src:ttd", t["time"], t.get("level", 1))


def heat_points(r: dict, counts: dict, date: str) -> dict | None:
    n = sum(counts.values())
    if not n or not r.get("heat"):
        return None
    top = max(counts, key=lambda u: counts[u]); name = districts([top]); read = r["heat"]["time"]; at = clock(read, date); en, te = on(date); k = len(counts)
    most = (f", most in {name[0]['en']} ({counts[top]})", f"; ఎక్కువగా {name[0]['te']} జిల్లాలో ({counts[top]})") if name and k > 1 else ("", "")
    return entry("heat_points", f"{n} heat point{'s' * (n != 1)} seen by satellite on {en} in {k} district{'s' * (k != 1)}{most[0]} (read at {at[0]}). Not every one is a fire.",
                 f"{te}న {k} {'జిల్లాల్లో' if k != 1 else 'జిల్లాలో'} ఉపగ్రహాలకు వేడి కనిపించిన చోట్లు: {n}{most[1]} ({at[1]} వరకు అందిన సమాచారం). వీటిలో అన్నీ మంటలు కాకపోవచ్చు.", "src:firms", read)


def lines(folder: Path, date: str, t: dt.datetime) -> tuple[list[dict], dict]:
    file = load_month(folder, date[:7]); r = file["day"].get(date)
    if not r or not (r.get("runs") or r.get("read")):
        raise FeedError(f"day: nothing was recorded on {date}")
    before = (dt.date.fromisoformat(date) - dt.timedelta(days=1)).isoformat()
    other = (file if before[:7] == date[:7] else load_month(folder, before[:7]))["day"].get(before, {}).get("read", [])
    midnight = dt.datetime.combine(dt.date.fromisoformat(date) + dt.timedelta(days=1), dt.time(), IST)
    parts = reading(r.get("read", []), other[-1] if other else None, date, min(t, midnight))
    found = [in_force(r, date, t), warnings(r, date, parts, t), cyclone(r, date), sea(r, date), weather(r, date), quake(r, date), tirumala(r, date), heat_points(r, file["fires"].get(date, {}), date)]
    return [i for i in found if i and name_ok(i["text"]["en"]) and name_ok(i["text"]["te"])][:MOST], r


def due(t: dt.datetime, last: str | None) -> str | None:
    """The date whose lines are to be made at this moment, or None. `last` is the date of the file that is there."""
    here = t.astimezone(IST)
    if here.hour >= EVENING: return here.date().isoformat()
    yesterday = (here.date() - dt.timedelta(days=1)).isoformat()
    return yesterday if here.hour < NOON and (last or "") < yesterday else None


def make(folder: Path, old: dict | None, t: dt.datetime | None = None) -> dict | None:
    t = t or now(); date = due(t, (old or {}).get("date"))
    if not date:
        return None
    late = date != local(iso(t))
    if late and not load_month(folder, date[:7])["day"].get(date, {}).get("runs"):
        return None  # no run at all on that day: nothing to say about it, and no fault of this run
    items, r = lines(folder, date, t); times = r.get("runs") or r["read"]
    f = feed(NAME, "src:sachet", "Sources: " + "; ".join(CREDIT[s] for s in dict.fromkeys(i["source"] for i in items)), items, 0, date=date, made_at=iso(t),
             read={"from": times[0], "to": times[-1], "runs": len(times)}, **({"late": True} if late else {}))
    f["fetched_at"] = iso(t); f["valid_until"] = iso(dt.datetime.combine(dt.date.fromisoformat(date) + dt.timedelta(days=1), dt.time(NOON), IST))
    return f


def next_time(t: dt.datetime) -> str:
    """When the next new lines are expected: for the app and for whoever watches."""
    here = t.astimezone(IST); evening = here.replace(hour=EVENING, minute=0, second=0, microsecond=0)
    return iso(evening if here < evening else evening + dt.timedelta(days=1))
