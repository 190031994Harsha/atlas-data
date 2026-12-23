"""Headlines about Andhra Pradesh: headline, link, publisher's address and time from the GDELT index. No text, no pictures.
Placed on the map only when the headline itself names one of our places. Headlines that touch the no-label rules are left out."""
from __future__ import annotations
import datetime as dt, html, re, urllib.parse
from ..common import FeedError, feed, fetch_json, iso, now, unit_named, units
from ..no_label import name_ok
from ..places import PLACES

NAME = "news"
EVERY = 55
WORDS = ['"andhra pradesh"', "vijayawada", "visakhapatnam", "tirupati", "amaravati", "kurnool", "guntur", "nellore", "rajahmundry", "kakinada"]
OTHER = {"visakhapatnam": ["vizag", "vishakhapatnam", "వైజాగ్", "విశాఖ"], "rajamahendravaram": ["rajahmundry", "రాజమండ్రి"], "anantapur": ["ananthapuramu", "ananthapur"], "anakapalli": ["anakapalle"],
         "machilipatnam": ["masulipatnam"], "nellore": ["nellore"], "narasaraopeta": ["narasaraopet"], "markapuram": ["markapur"], "araku": ["araku"], "tirumala": ["ttd"]}
ABOUT = re.compile(r"andhra|ఆంధ్ర|\bA\.?P\.? (?:government|govt|cm|cabinet|assembly|high court|police|minister)\b", re.I)


def patterns() -> list:
    out = []
    for p in PLACES:
        names = [p[1], *OTHER.get(p[0], [])]
        latin = "|".join(re.escape(n) for n in names if n.isascii()); indian = "|".join(re.escape(n) for n in [p[2], *names] if not n.isascii())
        out.append((p, re.compile(rf"\b(?:{latin})\b|{indian}", re.I)))
    return out


def run(old: dict) -> dict:
    query = urllib.parse.quote(f"({' OR '.join(WORDS)}) (sourcelang:english OR sourcelang:telugu)")
    data = fetch_json(f"https://api.gdeltproject.org/api/v2/doc/doc?query={query}&mode=artlist&maxrecords=150&format=json&timespan=24h&sort=datedesc", timeout=40, pause=6)
    if not data.get("articles"):  # there is always something in 24 hours: an empty list means the index did not answer properly
        raise FeedError("gdelt: empty answer")
    looks = patterns(); seen: set[str] = set(); items = []; left_out = 0
    for a in data["articles"]:
        title = re.sub(r"\s+", " ", html.unescape(a.get("title", ""))).strip(); title = re.sub(r"\s+([,.:;!?])", r"\1", title)
        language = {"English": "en", "Telugu": "te"}.get(a.get("language", "")); url = a.get("url", "")
        if not language or len(title) < 20 or not url.startswith("http"):
            continue
        key = re.sub(r"\W+", "", title.lower())[:60]
        if key in seen:
            continue
        seen.add(key)
        hits = [p for p, look in looks if look.search(title)]
        if not hits and not ABOUT.search(title):
            continue
        if not name_ok(title):
            left_out += 1; continue
        time = dt.datetime.strptime(a["seendate"], "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)
        entry = {"id": f"n:{len(items)}:{a['seendate']}", "title": {language: title[:220]}, "time": iso(time), "level": 1, "units": [], "site": a.get("domain", ""), "lang": language, "url": url}
        if hits:
            p = hits[0]; unit = unit_named(p[5]); entry |= {"at": [p[3], p[4]], "place": p[0], "units": [unit] if unit else []}
        items.append(entry)
    return feed(NAME, "src:gdelt", "Headlines found by the GDELT Project (gdeltproject.org); the texts belong to the publishers", items[:60], 6,
                url="https://www.gdeltproject.org/", found=len(data["articles"]), left_out=left_out)
