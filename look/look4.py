import subprocess, sys, tarfile, io
from pathlib import Path
out = Path(sys.argv[1])
subprocess.run('git fetch -q --depth 1 origin live && git archive FETCH_HEAD live | tar -x -C ' + str(out), shell=True, check=True)
r = subprocess.run([sys.executable, '-m', 'pipelines.live.run', str(out / 'live'), '--force'], capture_output=True, text=True, timeout=400)
(out / 'log.txt').write_text(r.stdout + r.stderr)
