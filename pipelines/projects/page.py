"""Reads up to 12 public pages through the workflow facts.yml and prints only the matching lines (public throw-away branch try/<name>-facts: matching lines only).

python pipelines/projects/page.py NAME "regex of wanted words" https://a [https://b ...]        about 1 minute. NAME: small letters, digits, hyphens; a new one is made for every run.
Never for orders on land (they can hold names of owners): their hosts are refused here.
"""
import json, re, subprocess, sys, time
from pathlib import Path
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
name, words = f"{sys.argv[1]}-{int(time.time()) % 1000000}", sys.argv[2]
urls = [quote(u, safe="%/:?=&#+,;@!~*'()") for u in sys.argv[3:15] if not re.search(r"goir\.|gazette|bhoomi|meebhoomi|landallot", u, re.I)]
if not urls:
    sys.exit("no address left")
repo = re.sub(r"\.git$", "", "/".join(subprocess.run(["git", "-C", str(ROOT), "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip().replace(":", "/").split("/")[-2:]))
branch = f"try/{name}-facts"


def git(*a):
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, timeout=60)


r = subprocess.run(["gh", "api", "-X", "POST", f"repos/{repo}/actions/workflows/facts.yml/dispatches", "--input", "-"], input=json.dumps({"ref": "main", "inputs": {"name": name, "words": words, "urls": " ".join(urls)}, "return_run_details": True}).encode(), capture_output=True, timeout=60)
if r.returncode:
    sys.exit(r.stderr.decode()[-200:])
run = json.loads(r.stdout or b"{}").get("workflow_run_id")
end = time.time() + 420
while time.time() < end:
    time.sleep(10)
    if git("ls-remote", "--exit-code", "origin", f"refs/heads/{branch}").returncode == 0:
        break
    if run and json.loads(subprocess.run(["gh", "api", f"repos/{repo}/actions/runs/{run}"], capture_output=True, timeout=60).stdout or b"{}").get("conclusion") == "failure":
        sys.exit("the run failed")
else:
    sys.exit("not ready after 7 minutes")
for _ in range(4):  # several helpers fetch at the same time
    if git("fetch", "-q", "--no-write-fetch-head", "origin", f"+refs/heads/{branch}:refs/facts/{name}").returncode == 0:
        break
    time.sleep(3)
got = json.loads(git("show", f"refs/facts/{name}:index.json").stdout or "[]")
for i, x in enumerate(got if isinstance(got, list) else [got]):
    print("==", {k: (str(v)[:160]) for k, v in x.items() if k in ("url", "status", "error", "file", "text", "bytes", "chars")} if isinstance(x, dict) else x)
    print(git("show", f"refs/facts/{name}:{i:02d}.txt").stdout[:9000])
