"""Fetch a list of addresses for the builder, hosts side by side: python pipelines/live/probe.py LIST.json OUT_FOLDER
LIST.json: {"name": "address", ...}. Respects the same limits as the live job."""
import gzip, json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pipelines.live.common import fetch  # noqa: E402

urls = json.loads(Path(sys.argv[1]).read_text("utf-8"))
out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)


def one(pair):
    name, url = pair; t = time.time()
    try:
        body = fetch(url, limit=12_000_000, timeout=20, tries=1)
        if body[:2] == b"\x1f\x8b": body = gzip.decompress(body)
        (out / name).write_bytes(body); return name, "ok", len(body), round(time.time() - t, 1)
    except Exception as e:  # noqa: BLE001
        return name, "FAIL", str(e)[:160], round(time.time() - t, 1)


with ThreadPoolExecutor(12) as pool:
    for row in pool.map(one, urls.items()): print(*row, flush=True)
