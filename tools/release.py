"""List or fetch files of a GitHub release through the REST interface.

`gh release ...` uses GraphQL, which cloud sessions refuse; `gh api` works there.
  python tools/release.py list OWNER/REPO TAG
  python tools/release.py get  OWNER/REPO TAG NAME [FOLDER]
"""
import json, os, subprocess, sys


def api(path: str, *extra: str) -> bytes:
    return subprocess.run(["gh", "api", *extra, path], check=True, stdout=subprocess.PIPE, timeout=1800).stdout


def main() -> int:
    what, repo, tag = sys.argv[1:4]
    assets = json.loads(api(f"repos/{repo}/releases/tags/{tag}"))["assets"]
    if what == "list":
        for a in assets:
            print(f"{a['size'] / 1e6:10.1f} MB  {a['name']}")
        return 0
    name, folder = sys.argv[4], (sys.argv[5] if len(sys.argv) > 5 else ".")
    hit = next((a for a in assets if a["name"] == name), None)
    if not hit:
        print(f"{name} is not in release {tag}", file=sys.stderr)
        return 1
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name), "wb") as f:
        subprocess.run(["gh", "api", "-H", "Accept: application/octet-stream", f"repos/{repo}/releases/assets/{hit['id']}"],
                       check=True, stdout=f, timeout=1800)
    size = os.path.getsize(os.path.join(folder, name))
    print(name, size, "bytes", "ok" if size == hit["size"] else f"WRONG SIZE, expected {hit['size']}")
    return 0 if size == hit["size"] else 1


if __name__ == "__main__":
    sys.exit(main())
