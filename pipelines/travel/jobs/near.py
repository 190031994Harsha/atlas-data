"""python pipelines/travel/jobs/near.py ADM.osm.pbf OUT.geojson      outline of the state plus about 33 km, rough, for `osmium extract -p`"""
import sys, json
from pathlib import Path
import shapely
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from pipelines.travel.graph import state_area
Path(sys.argv[2]).write_text(json.dumps({"type": "Feature", "properties": {}, "geometry": json.loads(shapely.to_geojson(state_area(Path(sys.argv[1])).buffer(0.3).simplify(0.02)))}))
