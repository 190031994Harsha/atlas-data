"""Overture places in the box of the state. python -m pipelines.places.overture OUT.parquet"""
import sys
import pyarrow.compute as pc, pyarrow.dataset as ds, pyarrow.fs as fs, pyarrow.parquet as pq
RELEASE = "2026-12-16.0"
d = ds.dataset(f"overturemaps-us-west-2/release/{RELEASE}/theme=places/type=place/", filesystem=fs.S3FileSystem(anonymous=True, region="us-west-2"))
x, y = pc.field("bbox", "xmin"), pc.field("bbox", "ymin")
t = d.to_table(columns=["id", "names", "basic_category", "confidence", "geometry", "operating_status"], filter=(x > 76.7) & (x < 84.85) & (y > 12.6) & (y < 19.2))
pq.write_table(t, sys.argv[1]); print(t.num_rows, "places in the box")
