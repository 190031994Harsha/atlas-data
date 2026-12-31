"""Waves along the coast (Open-Meteo marine model) and swell or high-wave alerts of INCOIS for Andhra Pradesh."""
from __future__ import annotations
import datetime as dt, gzip, json
from ..common import FeedError, IST, feed, fetch, fetch_json, iso, now, unit_named
from ..history import span

NAME = "sea"
EVERY = 55
# Points in open water, about 10 to 15 km from the shore. id, English, Telugu, lon, lat, district
POINTS = [
    ("baruva", "off Baruva", "బారువ తీరం", 84.70, 18.80, "Srikakulam"), ("kalingapatnam", "off Kalingapatnam", "కళింగపట్నం తీరం", 84.25, 18.27, "Srikakulam"),
    ("bheemili", "off Bheemunipatnam", "భీమునిపట్నం తీరం", 83.57, 17.84, "Visakhapatnam"), ("visakhapatnam", "off Visakhapatnam", "విశాఖపట్నం తీరం", 83.42, 17.62, "Visakhapatnam"),
    ("kakinada", "off Kakinada", "కాకినాడ తీరం", 82.45, 16.98, "Kakinada"), ("antarvedi", "off Antarvedi", "అంతర్వేది తీరం", 81.78, 16.20, "Dr. B.R. Ambedkar Konaseema"),
    ("machilipatnam", "off Machilipatnam", "మచిలీపట్నం తీరం", 81.32, 16.07, "Krishna"), ("suryalanka", "off Suryalanka", "సూర్యలంక తీరం", 80.60, 15.72, "Bapatla"),
    ("kothapatnam", "off Kothapatnam", "కొత్తపట్నం తీరం", 80.28, 15.42, "Prakasam"), ("mypadu", "off Mypadu", "మైపాడు తీరం", 80.30, 14.50, "Sri Potti Sriramulu Nellore"),
]
# INCOIS still uses the coast of the 13 old districts: place of the pin and the districts of today that share this coast.
COAST = {
    "SRIKAKULAM": ("Srikakulam", "శ్రీకాకుళం", 84.25, 18.27, ["Srikakulam"]), "VIZIANAGARAM": ("Vizianagaram", "విజయనగరం", 83.67, 17.96, ["Vizianagaram"]),
    "VISAKHAPATNAM": ("Visakhapatnam", "విశాఖపట్నం", 83.42, 17.62, ["Visakhapatnam", "Anakapalli"]),
    "EAST GODAVARI": ("East Godavari", "తూర్పు గోదావరి", 82.45, 16.75, ["Kakinada", "Dr. B.R. Ambedkar Konaseema"]),
    "WEST GODAVARI": ("West Godavari", "పశ్చిమ గోదావరి", 81.60, 16.25, ["West Godavari"]), "KRISHNA": ("Krishna", "కృష్ణా", 81.32, 16.07, ["Krishna"]),
    "GUNTUR": ("Guntur", "గుంటూరు", 80.75, 15.72, ["Bapatla"]), "PRAKASAM": ("Prakasam", "ప్రకాశం", 80.28, 15.42, ["Prakasam", "Bapatla"]),
    "NELLORE": ("Nellore", "నెల్లూరు", 80.30, 14.50, ["Sri Potti Sriramulu Nellore", "Tirupati"]),
}
KINDS = {"SWELL SURGE": ("Swell surge", "ఉప్పొంగే అలలు (స్వెల్ సర్జ్)"), "HIGH WAVE": ("High waves", "ఎత్తైన అలలు")}


def waves() -> list:
    lat = ",".join(str(p[4]) for p in POINTS); lon = ",".join(str(p[3]) for p in POINTS)
    data = fetch_json(f"https://marine-api.open-meteo.com/v1/marine?latitude={lat}&longitude={lon}"
                      "&current=wave_height,wave_period,wave_direction,swell_wave_height,sea_surface_temperature&hourly=wave_height&forecast_hours=48")
    if not isinstance(data, list) or len(data) != len(POINTS):
        raise FeedError("sea: wrong number of places in the answer")
    out = []
    for (pid, en, te, x, y, district), d in zip(POINTS, data):
        c = d["current"]; ahead = [v for v in d["hourly"]["wave_height"] if v is not None]
        if c["wave_height"] is None or not ahead:
            continue
        top = max(ahead); unit = unit_named(district)
        out.append({"id": f"sea:{pid}", "title": {"en": f"Sea {en}", "te": te}, "time": iso(dt.datetime.fromisoformat(c["time"]).replace(tzinfo=dt.timezone.utc)),
                    "level": 3 if top >= 4 else 2 if top >= 2.5 else 1, "at": [x, y], "units": [unit] if unit else [], "kind": "model",
                    "height": c["wave_height"], "period": c["wave_period"], "from": c["wave_direction"], "swell": c["swell_wave_height"],
                    "water": c["sea_surface_temperature"], "top48": top, "url": "https://open-meteo.com/en/docs/marine-weather-api"})
    return out


def alerts() -> list:
    raw = fetch("https://sarat.incois.gov.in/incoismobileappdata/rest/incois/hwassalatestdata", timeout=30)
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    try:
        data = json.loads(raw); rows = json.loads(data["HWAJson"]) + json.loads(data["SSAJson"])
    except (KeyError, ValueError) as e:
        raise FeedError("incois: unexpected answer") from e
    out = []
    for r in rows:
        if r.get("STATE", "").strip().upper() != "ANDHRA PRADESH":
            continue
        coast = next((v for k, v in COAST.items() if k in r["District"].upper()), None)
        kind = next((v for k, v in KINDS.items() if k in r["Alert"].upper()), None)
        color = r.get("Color", "").strip().lower()
        if not coast or not kind or color in ("green", "") or "NO THREAT" in r["Alert"].upper():
            continue
        time = dt.datetime.strptime(r["Issue Date"], "%d-%m-%Y").replace(tzinfo=IST)
        if dt.datetime.now(IST) - time > dt.timedelta(days=3):
            continue
        during = span(r["Message"])
        if during and during[1] <= iso(now()):  # INCOIS leaves notices on the list after their end
            continue
        en, te, x, y, districts = coast; watch = "WATCH" in r["Alert"].upper()
        out.append({"id": f"incois:{en.lower().replace(' ', '-')}:{'swell' if kind is KINDS['SWELL SURGE'] else 'high'}:{time.date()}", "title": {"en": f"{kind[0]} {'watch' if watch else 'alert'}: coast of {en}", "te": f"{te} తీరం: {kind[1]} {'ముందస్తు సూచన' if watch else 'హెచ్చరిక'}"},
                    "text": {"en": r["Message"].strip()}, "time": time.date().isoformat(), "level": {"red": 3, "orange": 2}.get(color, 1), "at": [x, y],
                    "units": [u for u in map(unit_named, districts) if u], "kind": "alert", "color": color, "by": "src:incois", **({"until": during[1]} if during else {}),
                    "url": "https://incois.gov.in/site/services/hwassa.jsp"})
    return out


def run(old: dict) -> dict:
    items, missing = [], []
    for part in (alerts, waves):
        try:
            items += part()
        except FeedError as e:
            missing.append(str(e))
    if not any(i["kind"] == "model" for i in items):
        raise FeedError("; ".join(missing) or "sea: no values")
    return feed(NAME, "src:open-meteo", "Waves: Open-Meteo.com (CC BY 4.0), model. Alerts: INCOIS, Ministry of Earth Sciences", items, 4,
                **({"missing": missing} if missing else {}))
