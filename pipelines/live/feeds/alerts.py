"""Official warnings of the state disaster authority: SACHET (NDMA), Common Alerting Protocol, Andhra Pradesh.
`items` holds only warnings in force or about to begin. `ended` lists the last ones that are over (title, time, place), never shown as current."""
from __future__ import annotations
import datetime as dt, re
import xml.etree.ElementTree as ET
from ..common import FeedError, feed, fetch, iso, mandal_named, now, units

NAME = "alerts"
EVERY = 0
BASE = "https://sachet.ndma.gov.in/cap_public_website/"
CAP = "{urn:oasis:names:tc:emergency:cap:1.2}"
SEVERITY = {"extreme": 3, "severe": 2, "moderate": 1, "minor": 1, "unknown": 1}
EVENTS = {"lightning": "పిడుగులు", "thunderstorm": "ఉరుములతో కూడిన వర్షం", "heavy rain": "భారీ వర్షం", "very heavy rain": "అతి భారీ వర్షం", "rain": "వర్షం", "flood": "వరద",
          "cyclone": "తుఫాను", "heat wave": "వడగాల్పులు", "heatwave": "వడగాల్పులు", "high waves": "ఎత్తైన అలలు", "strong wind": "బలమైన గాలులు", "fog": "పొగమంచు",
          "tsunami": "సునామీ", "hailstorm": "వడగళ్ల వాన", "hail": "వడగళ్ల వాన", "cold wave": "చలిగాలులు", "flash flood": "ఆకస్మిక వరద", "storm surge": "ఉప్పెన", "gusty winds": "ఈదురు గాలులు",
          "landslide": "కొండచరియలు విరిగిపడటం", "earthquake": "భూకంపం", "drought": "కరవు"}
MAX_NEW = 25  # files opened in one run


def child(node, name: str) -> str:
    return (node.findtext(CAP + name) or "").strip()


def shapes(identifier: str) -> list:
    """Outer rings of the warning area, longitude first, thinned to 3 decimals."""
    try:
        text = fetch(f"{BASE}FetchPolygonXMLFile?identifier={identifier}", limit=8_000_000).decode("utf-8", "replace")
    except FeedError:
        return []
    rings = []
    for body in re.findall(r"<(?:\w+:)?polygon>([^<]+)<", text):
        ring = []
        for pair in body.split():
            a, _, b = pair.partition(",")
            try:
                point = [round(float(b), 3), round(float(a), 3)]  # CAP writes latitude first
            except ValueError:
                continue
            if not ring or ring[-1] != point:
                ring.append(point)
        if len(ring) >= 4 and all(76 < x < 86 and 12 < y < 20 for x, y in ring):
            ring = simplify(ring)
            if ring not in rings:  # the file repeats every area once per language
                rings.append(ring)
    return rings


def simplify(ring: list, tolerance: float = 0.004) -> list:
    """Douglas-Peucker without recursion."""
    keep = {0, len(ring) - 1}; stack = [(0, len(ring) - 1)]
    if ring[0] == ring[-1] and len(ring) > 8:  # a closed ring needs a second fixed point
        half = max(range(len(ring)), key=lambda n: (ring[n][0] - ring[0][0]) ** 2 + (ring[n][1] - ring[0][1]) ** 2)
        keep.add(half); stack = [(0, half), (half, len(ring) - 1)]
    while stack:
        a, b = stack.pop(); (x1, y1), (x2, y2) = ring[a], ring[b]
        length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 or 1e-9; far, at = 0.0, None
        for n in range(a + 1, b):
            x, y = ring[n]; d = abs((x2 - x1) * (y1 - y) - (x1 - x) * (y2 - y1)) / length
            if d > far: far, at = d, n
        if at is not None and far > tolerance:
            keep.add(at); stack += [(a, at), (at, b)]
    return [ring[n] for n in sorted(keep)]


def middle(ring: list) -> list:
    area = x = y = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        c = x1 * y2 - x2 * y1; area += c; x += (x1 + x2) * c; y += (y1 + y2) * c
    if abs(area) < 1e-9:
        return ring[0]
    return [round(x / (3 * area), 3), round(y / (3 * area), 3)]


def tidy(area: str) -> str:
    """'ndl-pamulapadu, nlr-rapur mandals' -> 'Pamulapadu, Rapur mandals': the short district codes are not explained by the source."""
    return re.sub(r"\s+", " ", re.sub(r"\b[a-z]{2,4}-([a-z])", lambda m: m[1].upper(), area)).strip(" ,.")


def telugu_title(entry: dict, centres: list) -> str | None:
    """Event and place in Telugu from our own unit names: the mandals if every one of them is known, otherwise the districts."""
    event = EVENTS.get(entry["event"].lower())
    if not event:
        return None
    names = [n.strip() for n in re.split(r",|;", re.sub(r"\b(?:mandals?|districts?)\b\.?", "", entry["area"], flags=re.I)) if n.strip()]
    found = [mandal_named(n, centres) for n in names]
    if found and all(found):
        return f"{event}: {', '.join(u['name']['te'] for u in found)} {'మండలాలు' if len(found) > 1 else 'మండలం'}"
    districts = [names["te"] for unit, names, *_ in units().rows if unit in entry.get("units", []) and names.get("te")]
    return f"{event}: {', '.join(districts)} {'జిల్లాలు' if len(districts) > 1 else 'జిల్లా'}" if districts else event


def read(identifier: str) -> dict | None:
    root = ET.fromstring(fetch(f"{BASE}FetchXMLFile?identifier={identifier}", limit=2_000_000))
    if child(root, "status") != "Actual" or child(root, "msgType") == "Cancel":
        return None
    infos = root.findall(CAP + "info")
    en = next((i for i in infos if child(i, "language").lower().startswith("en")), None); te = next((i for i in infos if child(i, "language").lower() in ("tl", "te", "te-in")), None)
    main = en if en is not None else infos[0] if infos else None
    if main is None:
        return None
    event = child(main, "event"); area = "; ".join(tidy(child(a, "areaDesc")) for a in main.findall(CAP + "area"))
    title = {"en": f"{event}: {area}" if area else event}
    if event.lower() in EVENTS: title["te"] = EVENTS[event.lower()]
    text = {}
    if en is not None: text["en"] = re.sub(r"\s+([.,])", r"\1", tidy(child(en, "headline") or child(en, "description")))
    if te is not None: text["te"] = child(te, "headline") or child(te, "description")
    start, end = (dt.datetime.fromisoformat(child(main, k)) for k in ("effective", "expires"))
    return {"id": f"sachet:{identifier}", "title": title, "text": text, "time": iso(dt.datetime.fromisoformat(child(root, "sent"))), "from": iso(start), "until": iso(end),
            "level": SEVERITY.get(child(main, "severity").lower(), 1), "event": event, "severity": child(main, "severity"), "certainty": child(main, "certainty"),
            "area": area, "by": child(root, "sender"), "url": f"{BASE}FetchXMLFile?identifier={identifier}"}


def run(old: dict) -> dict:
    page = fetch(f"{BASE}rss/rss_andhra.xml").decode("utf-8", "replace")
    if "CAP" not in page or "Andhra" not in page:
        raise FeedError("sachet: unexpected page")
    ids = list(dict.fromkeys(re.findall(r"identifier=(\d+)", page)))
    before = old.get("alerts") or {}
    known = {i["id"]: i for i in before.get("items", []) + before.get("ended", []) if "event" in i}
    items, ended, failed = [], [], []
    for identifier in ids[:MAX_NEW]:
        entry = known.get(f"sachet:{identifier}")
        if not entry:
            try:
                entry = read(identifier)
            except (FeedError, ET.ParseError, ValueError) as e:
                failed.append(f"{identifier}: {str(e)[:80]}"); continue
        if not entry:
            continue
        over = dt.datetime.fromisoformat(entry["until"].replace("Z", "+00:00")) <= now()
        if f"sachet:{identifier}" not in known or (not over and not entry.get("shape")):  # an area that could not be read is asked for again
            rings = shapes(identifier); centres = [middle(r) for r in rings]
            entry["shape"] = {"type": "MultiPolygon", "coordinates": [[r] for r in rings]} if rings else None
            if centres: entry["at"] = max(zip(rings, centres), key=lambda p: len(p[0]))[1]
            entry["units"] = sorted({u for c in centres for u in [units().at(*c)] if u})
            te = telugu_title(entry, centres)
            if te: entry["title"]["te"] = te
        if over:
            ended.append({k: entry[k] for k in ("id", "title", "event", "units", "time", "from", "until", "level", "url") if k in entry}); continue
        items.append(entry)
    if failed and not items and not ended:
        raise FeedError("sachet: no warning could be read; " + failed[0])
    items.sort(key=lambda i: (-i["level"], i["until"]))
    return feed(NAME, "src:sachet", "NDMA SACHET, State Disaster Management Authority of Andhra Pradesh", items, 2, ended=ended[:10],
                url="https://sachet.ndma.gov.in/", **({"missing": failed} if failed else {}))
