"""Which places have free pictures? Lists only titles, positions and licences of Wikimedia Commons: first wide searches (500 titles a request), then around points.
One request at a time; when the server says "too many" we wait as long as it asks. Everything passes the no-label filter. Hands over after every part.
python -m pipelines.landmarks.survey SURVEY.json OUT      SURVEY: {searches: [...], points: [{id, name, at, r}]}"""
import json, os, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from pipelines.common.no_label import NoLabel

rules = NoLabel(); bad = re.compile(r"sailor|soldier|armed forces|defen[cs]e|command\b|missile|warship|garrison|naval|navy", re.I)
job = json.load(open(sys.argv[1])); out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
began = time.time(); count = 0


def api(**q):
    global count
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({"format": "json", "formatversion": 2, **q})
    for k in range(5):
        try:
            count += 1
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bharat-atlas-reader/0.2"}), timeout=60) as r: b = json.loads(r.read())
            time.sleep(1.5); return b
        except urllib.error.HTTPError as e:
            w = e.headers.get("Retry-After") or ""; print("again", e.code, "Retry-After", w, flush=True); time.sleep(int(w) + 1 if w.isdigit() and int(w) < 300 else 30)
        except Exception as e:  # noqa: BLE001
            print("again", type(e).__name__, flush=True); time.sleep(5)
    return {}


def hand(): subprocess.run(["bash", "pipelines/common/handover.sh", str(out), f"try/{os.environ['NAME']}"], check=False, stdout=subprocess.DEVNULL)


wide = {}
for s in job["searches"]:
    r = api(action="query", list="search", srsearch=f"{s} filetype:bitmap", srnamespace=6, srlimit=500, srprop="").get("query", {}).get("search", [])
    names = [x["title"][5:] for x in r if rules.name_ok(x["title"]) and not bad.search(x["title"])]
    wide[s] = names; print(round(time.time() - began), count, s, len(names), flush=True)
(out / "wide.json").write_text(json.dumps(wide, ensure_ascii=False, indent=0), "utf-8"); hand()
near = {}
for n, p in enumerate(job["points"]):
    lon, lat = p["at"]
    r = api(action="query", list="geosearch", gscoord=f"{lat}|{lon}", gsradius=p["r"], gslimit=100, gsnamespace=6).get("query", {}).get("geosearch", [])
    near[p["id"]] = [[x["title"][5:], round(x["lon"], 5), round(x["lat"], 5)] for x in r if rules.name_ok(x["title"]) and not bad.search(x["title"])]
    print(round(time.time() - began), count, p["id"], len(near[p["id"]]), flush=True)
    if n % 25 == 24 or n == len(job["points"]) - 1: (out / "near.json").write_text(json.dumps(near, ensure_ascii=False, indent=0), "utf-8"); hand()
