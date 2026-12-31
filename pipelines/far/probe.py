"""Which vegetation pictures does NASA GIBS offer? Prints layers, grids, times and the colour table."""
import re, sys, urllib.request
UA = {"User-Agent": "atlas-data build (open data)"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90).read()
cap = get("https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/1.0.0/WMTSCapabilities.xml").decode()
for part in cap.split("<Layer>")[1:]:
    name = re.search(r"<ows:Identifier>([^<]+)", part)[1]
    if "NDVI" not in name: continue
    print(name, re.findall(r"<TileMatrixSet>([^<]+)", part), re.findall(r"<Value>([^<]+)", part)[-3:], re.findall(r'colormaps/[^"]+', part)[:1], flush=True)
