"""Tirumala: pilgrims and waiting time of the last daily notice. Figures and link only, no text of the page."""
from __future__ import annotations
import datetime as dt, html, re
from email.utils import parsedate_to_datetime
from ..common import FeedError, IST, feed, fetch, iso, now, unit_named

NAME = "tirumala"
EVERY = 110


def number(pattern: str, text: str) -> float | None:
    m = re.search(pattern, text, re.I)
    return float(m[1].replace(",", "")) if m else None


def parse(item: str) -> dict | None:
    title = html.unescape(re.search(r"<title>(.*?)</title>", item, re.S)[1])
    m = re.search(r"pilgrims.*?(\d{1,2})[./-](\d{1,2})[./-](\d{4})\s*:?\s*([\d,]{4,})", title, re.I)
    if not m:
        return None
    text = html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", item))))
    text = re.sub(r"\s+", " ", text)
    wait = re.search(r"Darshan Time[^\d]{0,120}?(\d{1,2})(?:\s*(?:-|to)\s*(\d{1,2}))?\s*H", text, re.I)
    return {"day": f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}", "pilgrims": int(m[4].replace(",", "")),
            "tonsures": number(r"Tonsures\s*[:.…]*\s*([\d,]+)", text), "wait_h": [int(g) for g in wait.groups() if g] if wait else None,
            "posted": parsedate_to_datetime(re.search(r"<pubDate>(.*?)</pubDate>", item)[1]), "url": re.search(r"<link>(.*?)</link>", item)[1].strip()}


def run(old: dict) -> dict:
    body = fetch("https://news.tirumala.org/feed/", limit=3_000_000).decode("utf-8", "replace")
    found = [p for p in map(parse, re.findall(r"<item>.*?</item>", body, re.S)) if p]
    if not found:
        # On busy days ten other notices push the daily one out of the feed: keep what we have while it is fresh.
        raise FeedError("tirumala: no daily figure among the newest notices")
    d = max(found, key=lambda p: p["day"])
    age = now() - d["posted"]
    if age > dt.timedelta(hours=40):
        raise FeedError("tirumala: newest daily figure is older than 40 hours")
    hours = d["wait_h"]; span = "–".join(map(str, hours)) if hours else None
    en = f"{d['pilgrims']:,} pilgrims on {int(d['day'][8:])}.{int(d['day'][5:7])}.{d['day'][:4]}" + (f"; waiting time without a time slot about {span} hours" if span else "")
    te = f"{int(d['day'][8:])}.{int(d['day'][5:7])}.{d['day'][:4]}న {d['pilgrims']:,} మంది భక్తులు" + (f"; టోకెన్ లేని సర్వదర్శనానికి వేచి ఉండే సమయం సుమారు {span} గంటలు" if span else "")
    unit = unit_named("Tirupati")
    item = {"id": f"ttd:{d['day']}", "title": {"en": "Tirumala: pilgrims and waiting time", "te": "తిరుమల: భక్తులు, వేచి ఉండే సమయం"}, "text": {"en": en, "te": te},
            "time": iso(d["posted"]), "level": 2 if hours and max(hours) >= 24 else 1, "at": [79.347, 13.683], "units": [unit] if unit else [],
            "day": d["day"], "pilgrims": d["pilgrims"], "wait_h": hours, "url": d["url"]}
    if d["tonsures"]: item["tonsures"] = int(d["tonsures"])
    f = feed(NAME, "src:ttd", "Tirumala Tirupati Devasthanams, daily notice", [item], 0)
    f["valid_until"] = iso(d["posted"] + dt.timedelta(hours=40))  # the notice is daily
    return f
