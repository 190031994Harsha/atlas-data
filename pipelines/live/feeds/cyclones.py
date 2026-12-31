"""Tropical cyclones of the North Indian Ocean: warnings of JTWC (track, wind) and what GDACS publishes from them (positions, cone, wind areas).
IMD is the official voice for India, so every item links to it. We draw no cone of our own: either GDACS has published one or `cone` is null."""
from __future__ import annotations
import datetime as dt, html, re
import xml.etree.ElementTree as ET
from ..common import IST, FeedError, feed, fetch, fetch_json, iso, km, now, to_te
from ..places import PLACES

NAME = "cyclones"
EVERY = 0
IMD = "https://rsmcnewdelhi.imd.gov.in/"
BOX = (45.0, 0.0, 100.0, 30.0)  # Bay of Bengal and Arabian Sea
GDACS = "https://www.gdacs.org"
MONTHS_TE = "జనవరి ఫిబ్రవరి మార్చి ఏప్రిల్ మే జూన్ జూలై ఆగస్టు సెప్టెంబర్ అక్టోబర్ నవంబర్ డిసెంబర్".split()
AREAS = {"Poly_Green": 60, "Poly_Orange": 90, "Poly_Red": 120}  # km/h, as GDACS labels them


def degrees(text: str) -> float:
    value = int(text[:-1]) / 10
    return -value if text[-1] in "SW" else value


def words(knots: int | None) -> tuple[str, str]:
    """No class of IMD: those are made from a three-minute wind, and only IMD gives them. JTWC measures over one minute."""
    return ("cyclone", "తుఫాను") if knots is None or knots >= 34 else ("depression", "వాయుగుండం")


def parse_tcw(text: str) -> dict:
    head = re.search(r"^(\d{10})\s+(\d{2}[A-Z])\s+(\S+)\s+(\d{3})", text, re.M)
    if not head:
        raise FeedError("jtwc: warning file has an unknown form")
    start = dt.datetime.strptime(head[1], "%Y%m%d%H").replace(tzinfo=dt.timezone.utc); track = []
    for m in re.finditer(r"^T(\d{3})\s+(\d+[NS])\s+(\d+[EW])\s+(\d{3})([^\n]*)", text, re.M):
        gale = re.search(r"R034\s+((?:\d{3}\s+[NS][EW]\s+QD\s*)+)", m[5]); radii = [int(v) for v in re.findall(r"(\d{3})\s+[NS][EW]", gale[1])] if gale else []
        track.append({"h": int(m[1]), "time": iso(start + dt.timedelta(hours=int(m[1]))), "at": [degrees(m[3]), degrees(m[2])],
                      "kmh": round(int(m[4]) * 1.852), "knots": int(m[4]), "gale_km": [round(r * 1.852) for r in radii] or None})
    past = {}
    for m in re.finditer(r"^\d{2}(\d{8})\s*(\d+[NS])\s*(\d+[EW])\s+(\d+)", text, re.M):
        t = dt.datetime.strptime("20" + m[1], "%Y%m%d%H").replace(tzinfo=dt.timezone.utc)
        past[iso(t)] = {"time": iso(t), "at": [degrees(m[3]), degrees(m[2])], "kmh": round(int(m[4]) * 1.852)}
    if not track:
        raise FeedError("jtwc: warning file without positions")
    return {"id": head[2], "name": head[3].title(), "number": int(head[4]), "start": start, "track": track, "past": [past[k] for k in sorted(past)]}


# ---------- what GDACS publishes ----------
def _time(text: str) -> dt.datetime:
    return dt.datetime.fromisoformat(text).replace(tzinfo=dt.timezone.utc)


def _centre(ring: list) -> list:
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    return [round((min(xs) + max(xs)) / 2, 2), round((min(ys) + max(ys)) / 2, 2)]


def simple(ring: list, off: float = 0.03) -> list:
    """Fewer corners (Douglas-Peucker), two decimals (about 1 km)."""
    def thin(line: list) -> list:
        if len(line) < 3:
            return line
        (x1, y1), (x2, y2) = line[0][:2], line[-1][:2]; dx, dy = x2 - x1, y2 - y1; size = (dx * dx + dy * dy) ** 0.5
        far, at = max(((abs(dy * (p[0] - x1) - dx * (p[1] - y1)) / size if size else ((p[0] - x1) ** 2 + (p[1] - y1) ** 2) ** 0.5), n) for n, p in enumerate(line[1:-1], 1))
        return [line[0], line[-1]] if far <= off else thin(line[: at + 1])[:-1] + thin(line[at:])
    half = max(range(len(ring)), key=lambda n: (ring[n][0] - ring[0][0]) ** 2 + (ring[n][1] - ring[0][1]) ** 2)
    out = []
    for p in thin(ring[: half + 1])[:-1] + thin(ring[half:]):
        q = [round(p[0], 2), round(p[1], 2)]
        if not out or out[-1] != q:
            out.append(q)
    return out


def parse_geometry(data: dict) -> dict:
    """One episode of GDACS: the last known position, all positions with their times, cone and wind areas.
    The file does not say when it was issued. The earliest date of its shapes is the time of the last known position; everything after it is forecast."""
    shapes = [(f.get("properties") or {}, f.get("geometry") or {}) for f in data.get("features") or []]
    dates = [_time(p["polygondate"]) for p, _ in shapes if p.get("polygondate") and (p.get("Class") in AREAS or p.get("Class") == "Poly_Cones")]
    if not dates:
        raise FeedError("gdacs: geometry without dates")
    known = min(dates); points, areas, cone, strong = {}, [], None, False
    for p, g in shapes:
        kind = p.get("Class") or ""
        if g.get("type") != "Polygon" or not g.get("coordinates"):
            strong |= kind.startswith("Line_Line") and p.get("polygonlabel") in ("TS", "HU")
            continue
        ring = g["coordinates"][0]
        if kind.startswith("Point_Polygon_Point"):
            m = re.fullmatch(r"(\d\d)/(\d\d) (\d\d):(\d\d) UTC", p.get("polygonlabel") or "")
            if not m:
                raise FeedError("gdacs: position without a time")
            day, month, hour, minute = map(int, m.groups())
            t = min((dt.datetime(y, month, day, hour, minute, tzinfo=dt.timezone.utc) for y in (known.year - 1, known.year, known.year + 1) if (month, day) != (2, 29) or y % 4 == 0), key=lambda v: abs(v - known))
            points[t] = {"time": iso(t), "at": _centre(ring), "known": t <= known}
        elif kind == "Poly_Cones":
            cone = {"type": "Polygon", "coordinates": [simple(ring)]}
        elif kind in AREAS and p.get("polygondate"):  # without a date: all times in one shape
            small = simple(ring)
            if len(small) > 3:  # no wind of this strength: GDACS then draws a dot
                areas.append({"time": iso(_time(p["polygondate"])), "kmh": AREAS[kind], "shape": {"type": "Polygon", "coordinates": [small]}})
    if len(points) < 2 or known not in points:
        raise FeedError("gdacs: geometry without the last known position")
    return {"known_until": iso(known), "points": [points[t] for t in sorted(points)], "cone": cone, "areas": sorted(areas, key=lambda a: (a["time"], a["kmh"])), "storm": strong}


def geometry(event: str, episode: str) -> dict:
    return parse_geometry(fetch_json(f"{GDACS}/gdacsapi/api/polygons/getgeometry?eventtype=TC&eventid={int(event)}&episodeid={int(episode)}", timeout=30))


# Telugu names where the spelling is known; others stay in Latin letters until somebody who reads Telugu writes them.
NAMES_TE = {"Montha": "మొంథా", "Arnab": "అర్ణబ్", "Murasu": "మురసు"}
NEAR, MOST_TOWNS = 100, 6  # km


def passes(track: list) -> list[tuple]:
    """For every larger town of the state: when the centre is nearest to it, on straight lines between the positions, to the hour. (km, time, position, town)"""
    best: dict[str, tuple] = {}
    for a, b in zip(track, track[1:] or track):
        t1, t2 = (_time(p["time"][:-1]) for p in (a, b)); hours = max(1, round((t2 - t1).total_seconds() / 3600))
        for h in range(hours + 1):
            x, y = (a["at"][i] + (b["at"][i] - a["at"][i]) * h / hours for i in (0, 1)); t = t1 + (t2 - t1) * h / hours
            for q in PLACES:
                d = km(x, y, q[3], q[4])
                if q[0] not in best or d < best[q[0]][0]:
                    best[q[0]] = (d, t, [round(x, 2), round(y, 2)], q)
    return list(best.values())


def ends(t: dt.datetime, track: list) -> dict:
    """The nearest moment is the last one of the track: the centre may come closer after it."""
    return {"open": True} if t >= _time(track[-1]["time"][:-1]) else {}


def closest(track: list) -> dict:
    """The town that the centre comes nearest to. Not a landfall."""
    d, t, at, q = min(passes(track), key=lambda v: v[0])
    return {"km": round(d), "time": iso(t), "at": at, "place": {"en": q[1], "te": q[2]}, **ends(t, track)}


def towns(track: list) -> list[dict]:
    """The nearest towns within 100 km of the line of the centre, in the order in which it passes them: the first one matters more than the nearest."""
    near = sorted((v for v in passes(track) if v[0] <= NEAR), key=lambda v: v[0])[:MOST_TOWNS]
    return [{"km": round(d), "time": iso(t), "place": {"en": q[1], "te": q[2]}, **ends(t, track)} for d, t, _, q in sorted(near, key=lambda v: (v[1], v[0]))]


# ---------- one storm for the app ----------
def texts(near: dict, wind: tuple[int, int] | None) -> dict:
    t = dt.datetime.fromisoformat(near["time"].replace("Z", "+00:00")).astimezone(IST); far = max(10, round(near["km"], -1)); place = near["place"]
    ahead = near.get("open")
    en = f"Mean wind about {wind[0]} km/h now, up to {wind[1]} km/h in the forecast (JTWC, one minute; IMD uses three minutes; gusts are stronger). " if wind else ""
    te = f"సగటు గాలి వేగం ఇప్పుడు గంటకు సుమారు {wind[0]} కి.మీ., అంచనాలో గరిష్ఠంగా {wind[1]} కి.మీ. (JTWC: ఒక నిమిషం సగటు; IMD: మూడు నిమిషాల సగటు; ఈదురుగాలుల వేగం ఇంతకంటే ఎక్కువ). " if wind else ""
    if ahead:
        return {"en": en + f"The forecast ends on {t.day} {t:%b}, {t:%H}:00 Indian time; the centre is then about {far} km from {place['en']} and may come closer later. Rain, wind and waves come earlier and reach much further.",
                "te": te + f"అంచనా {MONTHS_TE[t.month - 1]} {t.day}, {t:%H}:00 (భారత సమయం) వరకే ఉంది; అప్పటికి దీని కేంద్రం {place['te']} నుంచి సుమారు {far} కి.మీ. దూరంలో ఉంటుంది, ఆ తర్వాత ఇంకా దగ్గరకు రావచ్చు. వర్షం, గాలి, అలలు అంతకంటే ముందే వస్తాయి; చాలా దూరం వరకు ఉంటాయి."}
    return {"en": en + f"Closest pass of the forecast centre: about {far} km from {place['en']}, {t.day} {t:%b} about {t:%H}:00 Indian time. Rain, wind and waves come earlier and reach much further.",
            "te": te + f"అంచనా ప్రకారం దీని కేంద్రం {to_te(place['te'])} అత్యంత దగ్గరగా వచ్చేది: {MONTHS_TE[t.month - 1]} {t.day} సుమారు {t:%H}:00 గంటలకు (భారత సమయం), సుమారు {far} కి.మీ. దూరంలో. వర్షం, గాలి, అలలు అంతకంటే ముందే వస్తాయి; చాలా దూరం వరకు ఉంటాయి."}


def finish(name: str, track: list, past: list, strong: bool, wind: tuple[int, int] | None, more: dict) -> dict:
    near = closest(track); en, te = words(track[0].get("knots") if wind else None if strong else 0)
    return {"title": {"en": f"{name}: {en}", "te": f"{NAMES_TE.get(name, name)}: {te}"}, "text": texts(near, wind), "time": track[0]["time"], "at": track[0]["at"], "units": [],
            "level": 3 if near["km"] < 250 and strong else 2 if near["km"] < 600 else 1, "track": track, "past": past,
            "nearest": near, "towns": towns(track), "nearest_km": near["km"], "nearest_time": near["time"], "official": IMD, **more}


def item(storm: dict, url: str) -> dict:
    """From the warning of JTWC alone. Cone and wind areas come later, and only from GDACS."""
    t = storm["track"]
    return finish(storm["name"], t, storm["past"], any(p["knots"] >= 34 for p in t), (t[0]["kmh"], max(p["kmh"] for p in t)),
                  {"id": f"tc:{storm['id']}:{storm['start'].year}", "url": url, "by": "src:jtwc", "cone": None, "cone_by": None, "areas": []})


def add_shapes(entry: dict, shape: dict) -> None:
    """Cone and wind areas of GDACS on the track of JTWC, only if both begin at the same known position: an older cone does not fit a newer track."""
    here = next(p for p in shape["points"] if p["time"] == shape["known_until"])
    if shape["known_until"] == entry["time"] and km(*here["at"], *entry["at"]) < 30:
        entry.update(cone=shape["cone"], cone_by="src:gdacs" if shape["cone"] else None, areas=shape["areas"])


def from_shapes(name: str, shape: dict, more: dict) -> dict:
    """Everything from GDACS: positions without wind, because its file gives none."""
    start = _time(shape["known_until"][:-1])
    track = [{"h": round((_time(p["time"][:-1]) - start).total_seconds() / 3600), "time": p["time"], "at": p["at"]} for p in shape["points"] if p["time"] >= shape["known_until"]]
    past = [{"time": p["time"], "at": p["at"]} for p in shape["points"] if p["known"]]
    return finish(name, track, past, shape["storm"], None, more | {"by": "src:gdacs", "cone": shape["cone"], "cone_by": "src:gdacs" if shape["cone"] else None, "areas": shape["areas"]})


def jtwc() -> tuple[list, bool]:
    text = fetch("https://www.metoc.navy.mil/jtwc/rss/jtwc.rss").decode("utf-8", "replace")
    channel = ET.fromstring(text.encode())
    block = next((html.unescape(i.findtext("description") or "") for i in channel.iter("item") if "NIO" in (i.findtext("guid") or "") or "Indian" in (i.findtext("title") or "")), None)
    if block is None:
        raise FeedError("jtwc: part for the North Indian Ocean is missing")
    out = []
    for url in dict.fromkeys(re.findall(r"https?://[^'\"\s>]+?/io\d{4}\.tcw", block)):  # io = North Indian Ocean
        url = "https://" + url.split("://", 1)[1]
        storm = parse_tcw(fetch(url).decode("ascii", "replace"))
        if now() - storm["start"] < dt.timedelta(hours=30):
            out.append(item(storm, "https://www.metoc.navy.mil/jtwc/jtwc.html"))
    return out, True


def gdacs() -> list:
    """The storms that GDACS lists as current: event, episode, name, last position."""
    root = ET.fromstring(fetch(f"{GDACS}/xml/rss.xml", timeout=30)); g = "{http://www.gdacs.org}"; geo = "{http://www.w3.org/2003/01/geo/wgs84_pos#}"; out = []
    for i in root.iter("item"):
        if (i.findtext(g + "eventtype") or "") != "TC" or (i.findtext(g + "iscurrent") or "").lower() != "true":
            continue
        y, x = float(i.findtext(f".//{geo}lat")), float(i.findtext(f".//{geo}long"))
        if not (BOX[0] <= x <= BOX[2] and BOX[1] <= y <= BOX[3]):
            continue
        event, episode = i.findtext(g + "eventid") or "", i.findtext(g + "episodeid") or ""
        if not event.isdigit():
            raise ValueError("event without a number")
        out.append({"event": event, "episode": episode, "name": re.sub(r"-\d+$", "", i.findtext(g + "eventname") or "").title(), "at": [x, y],
                    "time": iso(dt.datetime.strptime(i.findtext(g + "todate"), "%a, %d %b %Y %H:%M:%S GMT").replace(tzinfo=dt.timezone.utc))})
    return out


def shapes_of(e: dict) -> dict:
    if not e["episode"].isdigit():  # the list gives no episode: ask the event itself
        details = fetch_json(f"{GDACS}/gdacsapi/api/events/geteventdata?eventtype=TC&eventid={int(e['event'])}", timeout=30)
        e["episode"] = str((details.get("properties") or {}).get("episodeid") or "")
        if not e["episode"].isdigit():
            raise FeedError("gdacs: event without an episode")
    return geometry(e["event"], e["episode"])


def run(old: dict) -> dict:
    items, missing, lost = [], [], 0
    try:
        items, _ = jtwc()
    except (FeedError, ET.ParseError) as e:
        missing.append(str(e)); lost += 1
    try:
        events = gdacs()
    except (FeedError, ET.ParseError, ValueError, TypeError) as e:
        events = []; missing.append(f"gdacs: {str(e)[:100]}"); lost += 1
    for e in events:
        try:
            shape = shapes_of(e)
        except (FeedError, ValueError, TypeError, KeyError, AttributeError, IndexError) as error:
            shape = None; missing.append(f"gdacs: shapes: {str(error)[:100]}")
        same = next((i for i in items if i["title"]["en"].split(":")[0].lower() == e["name"].lower() or km(*i["at"], *e["at"]) < 150), None)
        if same:
            if shape:
                add_shapes(same, shape)
            continue
        more = {"id": f"gdacs:{e['event']}", "url": f"{GDACS}/report.aspx?eventtype=TC&eventid={e['event']}"}
        if shape:
            items.append(from_shapes(e["name"], shape, more))
        else:  # we know that there is a storm and where, nothing else
            d = min(km(*e["at"], q[3], q[4]) for q in PLACES)
            items.append(more | {"title": {"en": f"{e['name']}: cyclone", "te": f"{e['name']}: తుఫాను"}, "time": e["time"], "at": e["at"], "units": [], "by": "src:gdacs", "level": 2 if d < 800 else 1,
                                 "text": {"en": "Position of GDACS. The forecast track could not be read.", "te": "GDACS ఇచ్చిన స్థానం. అంచనా మార్గం అందలేదు."}, "cone": None, "official": IMD})
    if lost == 2 or (lost and not items):  # "no cyclone" is only said when both sources were read
        raise FeedError("; ".join(missing))
    return feed(NAME, "src:jtwc", "Joint Typhoon Warning Center (track, one-minute wind); GDACS (cone, wind areas). Official warnings for India: IMD", items, 9, url=IMD, **({"missing": missing} if missing else {}))
