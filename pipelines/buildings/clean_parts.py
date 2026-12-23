"""Take names that may not be shown out of finished part files (rules grow): clean_parts.py PART.parquet [...]   prints only a total of files."""
import sys; from pathlib import Path
import pyarrow as pa, pyarrow.parquet as pq
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pipelines.buildings.names import Names
N = Names()
for f in sys.argv[1:]:
    t = pq.read_table(f); n = [v if v and N.ok(v) else None for v in t["n"].to_pylist()]
    pq.write_table(t.set_column(t.schema.get_field_index("n"), "n", pa.array(n, pa.string())), f, compression="zstd")
print("files cleaned:", len(sys.argv) - 1)
