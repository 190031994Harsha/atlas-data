"""Which source servers answer from this machine? Prints one line per host. Changes nothing."""
# Cloud test, 23 December 2026: this line only starts the workflow "reach".
import concurrent.futures as cf, sys, urllib.error, urllib.request
URLS = """https://download.openstreetmap.fr/extracts/asia/india/andhra_pradesh-latest.osm.pbf
https://download.geofabrik.de/asia/india/southern-zone-latest.osm.pbf
https://tiles.mapterhorn.com/9/369/232.webp
https://build.protomaps.com/
https://github.com/ramSeraph/indian_buildings/releases/tag/GOBI-2023
https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2026/IND/v1/100m/constrained/
https://earth-search.aws.element84.com/v1
https://overturemaps-us-west-2.s3.amazonaws.com/?list-type=2&max-keys=1
https://dataforgood-fb-data.s3.amazonaws.com/?list-type=2&max-keys=1
https://gis.apcrda.org/server/rest/services?f=json
https://des.ap.gov.in/
https://apiic.in/
https://mospi.gov.in/
https://nhai.gov.in/
https://censusindia.gov.in/
https://surveyofindia.gov.in/
https://ejalshakti.gov.in/
https://sachet.ndma.gov.in/cap_public_website/rss/rss_andhra.xml
https://airquality.cpcb.gov.in/caaqms/rss_feed
https://api.data.gov.in/
https://news.tirumala.org/feed/
https://incois.gov.in/
https://firms.modaps.eosdis.nasa.gov/
https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson
https://api.open-meteo.com/v1/forecast?latitude=16.5&longitude=80.6&current=temperature_2m
https://www.gdacs.org/xml/rss.xml
https://www.metoc.navy.mil/jtwc/rss/jtwc.rss
https://api.rainviewer.com/public/weather-maps.json
https://api.gdeltproject.org/api/v2/doc/doc?query=andhra&mode=artlist&maxrecords=1&format=json
https://valhalla1.openstreetmap.de/status""".split()


def look(url: str) -> str:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "bharat-atlas-reach/0.1", "Range": "bytes=0-2000"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return f"ok    {r.status}  {url[:90]}"
    except urllib.error.HTTPError as e:
        return f"http  {e.code}  {url[:90]}"
    except Exception as e:  # noqa: BLE001
        return f"FAIL  {type(e).__name__}: {str(e)[:60]}  {url[:90]}"


with cf.ThreadPoolExecutor(8) as ex:
    lines = list(ex.map(look, URLS))
print("\n".join(lines))
print(sum(l.startswith("ok") for l in lines), "of", len(lines), "answer")
sys.exit(0)
