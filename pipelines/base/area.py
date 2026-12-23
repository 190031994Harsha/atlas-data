"""Area of the base map: Andhra Pradesh plus a rim. python -m pipelines.base.area STATE.osm.pbf OUT.geojson [KM]"""
import json, sys
import osmium, shapely
from shapely import wkb
from shapely.geometry import mapping
from shapely.ops import transform
from pyproj import Transformer

km = float(sys.argv[3]) if len(sys.argv) > 3 else 30
make, state = osmium.geom.WKBFactory(), None
for a in osmium.FileProcessor(sys.argv[1]).with_areas():
    if a.is_area() and a.tags.get("ISO3166-2") == "IN-AP" and a.tags.get("boundary") == "administrative":
        state = wkb.loads(make.create_multipolygon(a), hex=True)
if state is None:
    sys.exit("outline of the state not found")
to = Transformer.from_crs(4326, 32644, always_xy=True).transform
back = Transformer.from_crs(32644, 4326, always_xy=True).transform
rim = transform(back, transform(to, state).buffer(km * 1000).simplify(500))
rim = max(rim.geoms, key=lambda g: g.area) if rim.geom_type == "MultiPolygon" else rim
rim = shapely.Polygon(rim.exterior)
json.dump({"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {}, "geometry": mapping(shapely.set_precision(rim, 1e-4))}]}, open(sys.argv[2], "w"))
print("box", [round(x, 2) for x in rim.bounds], "corners", len(rim.exterior.coords))
