"""Refuses every line and mark that runs into, or along the edge of, an area that may not be shown (rules/no_label.yaml).

    python -m pipelines.projects.lines_guard work/raw.osm.pbf KEY.pem hand/answer.cms

Runs only in a job of GitHub (`spare-2.yml` of the branch), because the areas come from the raw extract and stay in memory. The answer is encrypted for the
machine that asked: which project was refused is written nowhere in the open, neither in the log nor on the branch. lines.py then leaves the project out with
the same plain words as others ("course not drawn").
"""
import json, subprocess, sys
from pathlib import Path
import shapely
from shapely.geometry import shape
from pipelines.common.osm_filter import cut_areas

ROOT = Path(__file__).resolve().parents[2]


def refused(areas, features) -> list[str]:
    """Ids whose geometry touches an area. The areas carry a rim of 25 m or more already."""
    return sorted({i for i, g in features if len(areas.tree.query(g, predicate="intersects"))})


def main(raw: str, key: str, target: str) -> None:
    lines = json.loads((ROOT / "out/projects/lines.geojson").read_text("utf-8"))["features"]
    marks = json.loads((ROOT / "pipelines/projects/data/line_marks.json").read_text("utf-8"))
    features = [(f["properties"]["id"], shape(f["geometry"])) for f in lines] + [(k, shapely.Point(v["at"])) for k, v in marks.items() if v.get("at")]
    areas = cut_areas(raw)
    if not len(areas): raise SystemExit("no areas in the extract: the test says nothing")
    answer = json.dumps({"looked_at": len(features), "refused": refused(areas, features)}).encode()
    answer += b" " * (20_000 - len(answer))      # the length tells nothing either
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["openssl", "cms", "-encrypt", "-binary", "-aes256", "-outform", "DER", "-out", target, key], input=answer, check=True)
    print("looked at", len(features), "geometries; the answer is encrypted")


if __name__ == "__main__":
    main(*sys.argv[1:4])
