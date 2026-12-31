"""Tropical cyclones of the North Indian Ocean: JTWC warnings (track, wind) and GDACS. IMD is the official voice for India, so every item links to it."""
from __future__ import annotations
import datetime as dt, html, math, re
import xml.etree.ElementTree as ET
from ..common import FeedError, feed, fetch, iso, km, now
from ..places import PLACES

NAME = "cyclones"
EVERY = 0
IMD = "https://rsmcnewdelhi.imd.gov.in/"
BOX = (45.0, 0.0, 100.0, 30.0)  # Bay of Bengal and Arabian Sea
# Average JTWC track error by lead time is not given in the warning; radii of the cone in nautical miles, our own round values.
CONE = {0: 0, 12: 30, 24: 50, 36: 70, 48: 95, 60: 120, 72: 145, 96: 195, 120: 250}


def degrees(text: str) -> float:
    value = int(text[:-1]) / 10
    return -value if text[-1] in "SW" else value


def words(knots: int) -> tuple[str, str]:
    """Classes of the India Meteorological Department (three-minute wind); JTWC gives one-minute wind, so this is only a rough word."""
    if knots >= 120: return "super cyclonic storm", "సూపర్ తుఫాను"
    if knots >= 90: return "extremely severe cyclonic storm", "అత్యంత తీవ్ర తుఫాను"
    if knots >= 64: return "very severe cyclonic storm", "అతి తీవ్ర తుఫాను"
    if knots >= 48: return "severe cyclonic storm", "తీవ్ర తుఫాను"
    if knots >= 34: return "cyclonic storm", "తుఫాను"
    return "depression", "వాయుగుండం"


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


def cone(track: list) -> dict | None:
    """Outline around the forecast track: circles that grow with time, joined side by side."""
    if len(track) < 2:
        return None
    left, right = [], []
    for n, p in enumerate(track):
        a, b = track[max(0, n - 1)]["at"], track[min(len(track) - 1, n + 1)]["at"]; k = math.cos(math.radians(p["at"][1]))
        dx, dy = (b[0] - a[0]) * k, b[1] - a[1]; size = math.hypot(dx, dy) or 1; r = CONE.get(p["h"], 2.0 * p["h"]) / 60
        left.append([round(p["at"][0] - dy / size * r / k, 3), round(p["at"][1] + dx / size * r, 3)])
        right.append([round(p["at"][0] + dy / size * r / k, 3), round(p["at"][1] - dx / size * r, 3)])
    turn = math.atan2(right[-1][1] - track[-1]["at"][1], right[-1][0] - track[-1]["at"][0]); x, y = track[-1]["at"]; k = math.cos(math.radians(y))
    r = CONE.get(track[-1]["h"], 2.0 * track[-1]["h"]) / 60
    cap = [[round(x + math.cos(turn + math.pi * i / 10) * r / k, 3), round(y + math.sin(turn + math.pi * i / 10) * r, 3)] for i in range(1, 10)]
    ring = right + cap + left[::-1]
    return {"type": "Polygon", "coordinates": [ring + [ring[0]]]}


def item(storm: dict, url: str) -> dict:
    t = storm["track"]; nearest = min(((km(*p["at"], q[3], q[4]), p, q) for p in t for q in PLACES), key=lambda v: v[0])
    distance, point, place = nearest; strongest = max(p["kmh"] for p in t); en, te = words(t[0]["knots"])
    lvl = 3 if distance < 250 and point["knots"] >= 34 else 2 if distance < 600 else 1
    text_en = (f"Wind about {t[0]['kmh']} km/h now, up to {strongest} km/h in the forecast. Closest to the towns of Andhra Pradesh: about {round(distance, -1):.0f} km from {place[1]}.")
    text_te = f"ఇప్పుడు గాలి వేగం గంటకు సుమారు {t[0]['kmh']} కి.మీ., ముందస్తు అంచనా ప్రకారం గరిష్ఠంగా గంటకు {strongest} కి.మీ. తుఫాను దారికి ఆంధ్రప్రదేశ్ పట్టణాల్లో అన్నిటికంటే దగ్గరైనది {place[2]}: సుమారు {round(distance, -1):.0f} కి.మీ."
    return {"id": f"tc:{storm['id']}:{storm['start'].year}", "title": {"en": f"{storm['name']}: {en}", "te": f"{storm['name']}: {te}"}, "text": {"en": text_en, "te": text_te},
            "time": iso(storm["start"]), "level": lvl, "at": t[0]["at"], "units": [], "track": t, "past": storm["past"], "cone": cone(t), "nearest_km": round(distance),
            "nearest_time": point["time"], "url": url, "official": IMD}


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
    root = ET.fromstring(fetch("https://www.gdacs.org/xml/rss.xml", timeout=30)); g = "{http://www.gdacs.org}"; geo = "{http://www.w3.org/2003/01/geo/wgs84_pos#}"; out = []
    for i in root.iter("item"):
        if (i.findtext(g + "eventtype") or "") != "TC" or (i.findtext(g + "iscurrent") or "").lower() != "true":
            continue
        y, x = float(i.findtext(f".//{geo}lat")), float(i.findtext(f".//{geo}long"))
        if not (BOX[0] <= x <= BOX[2] and BOX[1] <= y <= BOX[3]):
            continue
        name = re.sub(r"-\d+$", "", i.findtext(g + "eventname") or "").title(); color = i.findtext(g + "alertlevel") or "Green"
        d, place = min((km(x, y, q[3], q[4]), q) for q in PLACES)
        out.append({"id": f"gdacs:{i.findtext(g + 'eventid')}", "title": {"en": f"{name}: tropical cyclone", "te": f"{name}: తుఫాను"},
                    "text": {"en": f"GDACS level {color.lower()}. Last position about {round(d, -1):.0f} km from {place[1]}."},
                    "time": iso(dt.datetime.strptime(i.findtext(g + "todate"), "%a, %d %b %Y %H:%M:%S GMT").replace(tzinfo=dt.timezone.utc)),
                    "level": 2 if color != "Green" and d < 800 else 1, "at": [x, y], "units": [], "name": name, "by": "src:gdacs",
                    "url": f"https://www.gdacs.org/report.aspx?eventtype=TC&eventid={i.findtext(g + 'eventid')}", "official": IMD})
    return out


def run(old: dict) -> dict:
    items, missing = [], []
    try:
        items, _ = jtwc()
    except (FeedError, ET.ParseError) as e:
        missing.append(str(e))
    names = {i["title"]["en"].split(":")[0].lower() for i in items}
    try:
        items += [i for i in gdacs() if i["name"].lower() not in names]
    except (FeedError, ET.ParseError, ValueError, TypeError) as e:
        missing.append(f"gdacs: {str(e)[:100]}")
    if len(missing) == 2 or (missing and not items):  # "no cyclone" is only said when both sources were read
        raise FeedError("; ".join(missing))
    return feed(NAME, "src:jtwc", "Joint Typhoon Warning Center; GDACS. Official warnings for India: IMD", items, 9, url=IMD, **({"missing": missing} if missing else {}))
