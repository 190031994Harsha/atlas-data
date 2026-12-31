"""Headlines about Andhra Pradesh: headline, link, site and time from the GDELT index. No text, no pictures.
Source: the files GDELT writes every 15 minutes (English and translated). They are plain files without a limit per address; the search service of
GDELT answered "too many requests" to GitHub machines most of the time. Each run reads only what is new and keeps the last 24 hours.
Left out: headlines that touch the no-label rules, and crime, accidents and deaths, because such headlines often name private persons; also party politics.
Placed on the map only when the headline itself names one of our places."""
from __future__ import annotations
import csv, datetime as dt, html, io, re, sys, zipfile
from ..common import FeedError, feed, fetch, iso, now, unit_named
from ..no_label import name_ok
from ..places import PLACES

NAME = "news"
EVERY = 0
BASE = "http://data.gdeltproject.org/gdeltv2/"  # this server has no certificate for its own name
QUARTER = dt.timedelta(minutes=15)
MOST_FILES = 8  # two hours; older gaps are not filled
OTHER = {"visakhapatnam": ["vizag", "vishakhapatnam", "వైజాగ్", "విశాఖ"], "rajamahendravaram": ["rajahmundry", "రాజమండ్రి"], "anantapur": ["ananthapuramu", "ananthapur"], "anakapalli": ["anakapalle"],
         "machilipatnam": ["masulipatnam"], "narasaraopeta": ["narasaraopet"], "markapuram": ["markapur"], "araku": ["araku"], "tirumala": ["ttd"]}
ABOUT = re.compile(r"andhra|ఆంధ్ర|ఏపీ|\bA\.?P\.? (?:government|govt|cm|cabinet|assembly|high court|police|minister)\b", re.I)
PRIVATE = re.compile(r"\b(?:murder\w*|kill\w*|dead|death\w*|die[sd]?|dying|suicide\w*|rap(?:e|es|ed|ist)|molest\w*|assault\w*|harass\w*|abuse\w*|arrest\w*|accused|held for|nabbed|booked|jailed|remand\w*|"
                     r"kidnap\w*|abduct\w*|missing|body|bodies|corpse|stab\w*|hacked to|strangl\w*|drown\w*|electrocut\w*|accidents?|crash\w*|mishap|injur\w*|gang\w*|dowry|elope\w*|affair|divorce\w*|"
                     r"lover|wife|husband|minor girl|woman|girl|boy|obituary|passes away|condol\w*|cheat\w*|fraud\w*|smuggl\w*|ganja|theft|thief|robber\w*|scam\w*|porn\w*|sex\w*|horoscope|astrology|crimes?|drugs?|narcotics?|controvers\w*)\b"
                     r"|హత్య|మృతి|మరణ|ఆత్మహత్య|అత్యాచార|అరెస్ట|ప్రమాద|కిడ్నాప్|దాడి|నిందితు|మహిళ|యువతి|బాలిక|భార్య|భర్త|ప్రేమ|గంజాయి|చోరీ|రాశిఫల|జాతక", re.I)
# The atlas carries no party politics: names of parties and words of attack.
PARTY = re.compile(r"\b(?:tdp|ysrcp?|ycp|bjp|congress|jana ?sena|jsp|cpi|cpm|nda|india bloc|jagan|slams?|flays?|blasts?|lashes|hits out|ridicules?|alleges?|allegations?|dares?)\b"
                   r"|టీడీపీ|తెదేపా|వైసీపీ|వైకాపా|వైఎస్సార్‌?సీపీ|బీజేపీ|భాజపా|కాంగ్రెస్|జనసేన|సీపీఐ|సీపీఎం|కూటమి|జగన్|ఫైర్|విమర్శ|ధ్వజ|ఆరోప|ధీమా|డబుల్\u200c?\s*ఇంజి?న్|ట్రిపుల్\u200c?\s*ఇంజి?న్|double[- ]engine|triple[- ]engine", re.I)
# Telugu headlines that are only a sentence of a politician: "...: minister so-and-so"
SAID = re.compile(r"[:：]\s*(?:సీఎం|ముఖ్యమంత్రి|మంత్రి|మాజీ|ఎమ్మెల్యే|ఎంపీ|ఎమ్మెల్సీ|డిప్యూటీ|చంద్రబాబు|పవన్|లోకేశ్|లోకేష్)[^:]{0,40}$")


def looks() -> list:
    out = []
    for p in PLACES:
        names = [p[1], *OTHER.get(p[0], [])]
        latin = "|".join(re.escape(n) for n in names if n.isascii()); indian = "|".join(re.escape(n) for n in [p[2], *names] if not n.isascii())
        out.append((p, re.compile(rf"\b(?:{latin})\b|{indian}", re.I)))
    return out


LOOKS = looks()
DWARAKA = re.compile(r"\bdwaraka[- ]tirumala\b|ద్వారకా?\s*తిరుమల", re.I)


# Names of newspapers inside a headline are no place: "... Andhra Prabha Top Story" under news of the whole world.
PAPERS = re.compile(r"[\s|–—-]*\b(?:andhra (?:prabha|jyothy|jyothi|bhoomi|patrika)|andhrajyothy|ఆంధ్ర\s?(?:ప్రభ|జ్యోతి|భూమి|పత్రిక))\b(?:\s+(?:top|crime|special|exclusive|web|breaking|latest)?\s*(?:story|stories|news))?", re.I)
SECTION = re.compile(r"\bcrime (?:story|stories|news)\b", re.I)


def clean(title: str) -> str:
    title = re.sub(r"\s+", " ", html.unescape(html.unescape(title))).strip()
    title = re.sub(r"\s+([,.:;!?])", r"\1", title).split(" | ")[0].strip(" *")
    # "Headline | Name of the site", "Headline - The Name": the site is shown separately
    return re.sub(r"\s+[|–—-]\s+[^|–—]{2,40}$", "", title) if len(title) > 50 else title


def entry(row: list[str], telugu: bool) -> dict | None:
    """One line of a GKG file: 1 date, 3 site, 4 address, 25 language of a translated text, 26 extras with the page title."""
    if len(row) < 27 or not row[4].startswith("http"):
        return None
    if telugu and "srclc:tel" not in row[25]:
        return None
    m = re.search(r"<PAGE_TITLE>(.*?)</PAGE_TITLE>", row[26])
    if not m:
        return None
    title = clean(PAPERS.sub("", html.unescape(m[1])))
    if SECTION.search(m[1]):
        return None
    if not 20 <= len(title) <= 170 or bool(re.search(r"[\u0c00-\u0c7f]", title)) != telugu:
        return None
    named = DWARAKA.sub("", title)  # another temple town, in Eluru district
    hit = next((p for p, look in LOOKS if look.search(named)), None)
    if not hit and not ABOUT.search(title) and not DWARAKA.search(title) and (telugu or not re.search(r"andhra-?pradesh", row[4], re.I)):
        return None
    if PRIVATE.search(title) or PARTY.search(title) or (telugu and SAID.search(title)) or not name_ok(title) or not name_ok(re.sub(r"[-_/]", " ", row[4])):
        return None
    time = dt.datetime.strptime(row[1], "%Y%m%d%H%M%S").replace(tzinfo=dt.timezone.utc); lang = "te" if telugu else "en"
    item = {"title": {lang: title}, "time": iso(time), "level": 1, "units": [], "site": row[3], "lang": lang, "url": row[4]}
    if hit:
        unit = unit_named(hit[5]); item |= {"at": [hit[3], hit[4]], "place": hit[0], "units": [unit] if unit else []}
    return item


def read(stamp: str, telugu: bool) -> tuple[int, list[dict]]:
    name = f"{stamp}.{'translation.' if telugu else ''}gkg.csv.zip"
    with zipfile.ZipFile(io.BytesIO(fetch(BASE + name, limit=60_000_000, timeout=60, tries=1))) as z:
        member = z.infolist()[0]
        if member.file_size > 400_000_000:
            raise FeedError("gdelt: file larger than expected")
        csv.field_size_limit(sys.maxsize); count, found = 0, []
        with z.open(member) as f:
            for row in csv.reader(io.TextIOWrapper(f, "utf-8", "replace"), delimiter="\t", quoting=csv.QUOTE_NONE):
                count += 1; e = entry(row, telugu)
                if e: found.append(e)
    return count, found


def newest(name: str) -> dt.datetime:
    m = re.search(r"/(\d{14})\.", fetch(BASE + name).decode("ascii", "replace"))
    if not m:
        raise FeedError("gdelt: no file list")
    return dt.datetime.strptime(m[1], "%Y%m%d%H%M%S").replace(tzinfo=dt.timezone.utc)


def run(old: dict) -> dict:
    before = old.get(NAME) or {}; done = dict(before.get("read") or {}); seen, new, missing = 0, [], []
    for telugu, listing in ((False, "lastupdate.txt"), (True, "lastupdate-translation.txt")):
        key = "te" if telugu else "en"
        try:
            last = newest(listing)
        except FeedError as e:
            missing.append(str(e)); continue
        since = dt.datetime.fromisoformat(done[key].replace("Z", "+00:00")) if key in done else last - MOST_FILES * QUARTER
        t = max(since, last - MOST_FILES * QUARTER) + QUARTER
        good = since
        while t <= last:
            try:
                count, found = read(t.strftime("%Y%m%d%H%M%S"), telugu); seen += count; new += found; good = t
            except (FeedError, zipfile.BadZipFile) as e:
                if "404" not in str(e): missing.append(f"{t:%H:%M}: {str(e)[:60]}")
            t += QUARTER
        done[key] = iso(good)  # the newest file is sometimes announced before it is there: it is asked for again next time
    if len(missing) == 2 and not done:
        raise FeedError("; ".join(missing))
    limit = iso(now() - dt.timedelta(hours=24)); keys: set[str] = set(); items = []
    for i in sorted(new + before.get("items", []), key=lambda i: i["time"], reverse=True):
        key = re.sub(r"\W+", "", next(iter(i["title"].values())).lower())[:60]
        if i["time"] < limit or key in keys or i["url"] in keys or PARTY.search(text := next(iter(i["title"].values()))) or SAID.search(text) or PAPERS.search(text) or PRIVATE.search(text):
            continue
        keys |= {key, i["url"]}; items.append(i | {"id": f"n:{i['time'][:16]}:{abs(hash_of(i['url'])):x}"})
    return feed(NAME, "src:gdelt", "Headlines found by the GDELT Project (gdeltproject.org); the texts belong to the publishers", items[:80], 6,
                url="https://www.gdeltproject.org/", read=done, found=seen, **({"missing": missing} if missing else {}))


def hash_of(text: str) -> int:
    import zlib
    return zlib.crc32(text.encode())
