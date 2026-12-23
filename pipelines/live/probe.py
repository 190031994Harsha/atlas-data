"""Which feeds answer from this machine? Saves every answer for the builder: python pipelines/live/probe.py OUT_FOLDER"""
import json, sys, time, urllib.error, urllib.request
from pathlib import Path

URLS = {
    "sachet_en": "https://sachet.ndma.gov.in/cap_public_website/rss/rss_andhra.xml",
    "sachet_india": "https://sachet.ndma.gov.in/cap_public_website/rss/rss_india.xml",
    "sachet_robots": "https://sachet.ndma.gov.in/robots.txt",
    "om_weather": "https://api.open-meteo.com/v1/forecast?latitude=16.5,17.7&longitude=80.6,83.3&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,cloud_cover,wind_speed_10m,wind_direction_10m,visibility,is_day&hourly=temperature_2m,precipitation&daily=temperature_2m_max,temperature_2m_min&timezone=Asia%2FKolkata&forecast_days=2",
    "om_air": "https://air-quality-api.open-meteo.com/v1/air-quality?latitude=16.5&longitude=80.6&current=pm2_5,pm10,us_aqi,aerosol_optical_depth",
    "om_flood": "https://flood-api.open-meteo.com/v1/flood?latitude=16.95&longitude=81.75&daily=river_discharge,river_discharge_mean,river_discharge_p75,river_discharge_max&past_days=3&forecast_days=7",
    "om_marine": "https://marine-api.open-meteo.com/v1/marine?latitude=17.6&longitude=83.4&current=wave_height,wave_period,wave_direction,swell_wave_height,sea_surface_temperature",
    "jtwc": "https://www.metoc.navy.mil/jtwc/rss/jtwc.rss",
    "jtwc_kmz_dir": "https://www.metoc.navy.mil/jtwc/products/abpwweb.txt",
    "jtwc_abio": "https://www.metoc.navy.mil/jtwc/products/abioweb.txt",
    "gdacs": "https://www.gdacs.org/xml/rss.xml",
    "gdacs_json": "https://www.gdacs.org/gdacsapi/api/events/geteventlist/MAP?eventtypes=TC",
    "firms_n20": "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/J1_VIIRS_C2_South_Asia_24h.csv",
    "firms_n21": "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-21-viirs-c2/csv/J2_VIIRS_C2_South_Asia_24h.csv",
    "usgs": "https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&minlatitude=5&maxlatitude=38&minlongitude=66&maxlongitude=99&minmagnitude=2.5&orderby=time&limit=100",
    "incois": "https://sarat.incois.gov.in/incoismobileappdata/rest/incois/hwassalatestdata",
    "incois_disc": "https://incois.gov.in/site/disclaimer.jsp",
    "ttd": "https://news.tirumala.org/feed/",
    "ttd_robots": "https://news.tirumala.org/robots.txt",
    "gdelt": "https://api.gdeltproject.org/api/v2/doc/doc?query=%22andhra%20pradesh%22%20sourcecountry:IN&mode=artlist&maxrecords=50&format=json&timespan=24h&sort=datedesc",
    "rainviewer": "https://api.rainviewer.com/public/weather-maps.json",
    "gibs_caps": "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/1.0.0/WMTSCapabilities.xml",
    "poly_ap": "https://download.openstreetmap.fr/polygons/asia/india/andhra_pradesh.poly",
}
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
rows = []
for name, url in URLS.items():
    t = time.time(); row = {"name": name, "url": url}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "bharat-atlas-live/0.1"})
        with urllib.request.urlopen(req, timeout=45) as r:
            body = r.read(12_000_000); row |= {"status": r.status, "type": r.headers.get("Content-Type"), "bytes": len(body)}
        (out / name).write_bytes(body)
    except urllib.error.HTTPError as e:
        row |= {"status": e.code, "error": e.read(300).decode("utf-8", "replace")}
    except Exception as e:  # noqa: BLE001
        row["error"] = f"{type(e).__name__}: {str(e)[:150]}"
    row["seconds"] = round(time.time() - t, 1); rows.append(row)
    print({k: v for k, v in row.items() if k != "url"}, flush=True); time.sleep(1)
(out / "index.json").write_text(json.dumps(rows, indent=1), "utf-8")
