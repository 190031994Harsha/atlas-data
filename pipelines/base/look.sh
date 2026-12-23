#!/usr/bin/env bash
# Attributes, middle points and areas of the LGD outlines of the state (no outlines), outlines of the states (Survey of India).
set -uo pipefail
mkdir -p look work; pip install -q geopandas pyarrow shapely pyogrio
R=ramSeraph/indian_admin_boundaries
gh release download subdistricts -R $R -p LGD_Subdistricts.parquet -D work & gh release download states -R $R -p SOI_States.parquet -D work &
gh release download urban -R $R -p SBM_ULBs.parquet -D work & gh release download villages -R $R -p LGD_Villages.parquet -D work & wait
python - <<'P'
import geopandas as gpd, pandas as pd, shapely, json
import pyarrow.dataset as ds
def ap(path, col, val):
    t = ds.dataset(path).to_table(filter=ds.field(col) == val).to_pandas()
    return gpd.GeoDataFrame(t.drop(columns=["geometry", "bbox"]), geometry=shapely.make_valid(shapely.from_wkb(t["geometry"])), crs=4326)
for name, f, col, val in [("sub", "LGD_Subdistricts", "state_lgd", 28), ("vil", "LGD_Villages", "state_lgd", 28), ("ulb", "SBM_ULBs", "stcode", "28")]:
    g = ap(f"work/{f}.parquet", col, val); m = g.to_crs(7755)
    p = g.representative_point()
    t = pd.DataFrame(g.drop(columns="geometry")); t["km2"] = (m.area / 1e6).round(3); t["lon"] = p.x.round(5); t["lat"] = p.y.round(5)
    drop = [c for c in t if c.lower().startswith(("shape", "st_", "objectid", "test", "remark", "stname", "stnm"))]
    t.drop(columns=drop).to_csv(f"look/{name}.csv", index=False)
    u = m.union_all(); print(name, len(g), "sum", round(t.km2.sum(), 1), "union", round(u.area / 1e6, 1), g.total_bounds.round(3))
s = gpd.read_parquet("work/SOI_States.parquet").drop(columns="bbox", errors="ignore")
print(s.crs, s.to_crs(7755).assign(km2=lambda d: d.area / 1e6)[["STATE", "km2"]].to_string())
s["geometry"] = s.geometry.simplify(0.002)
s[["STATE", "State_LGD", "geometry"]].to_file("look/soi_states.geojson", driver="GeoJSON", COORDINATE_PRECISION=4)
P
ls -la look
