"""Time one command and report child CPU and peak RSS (Linux)."""
from datetime import datetime, timezone
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

if __name__ == '__main__':
    dest, *cmd = sys.argv[1:]
    start = datetime.now(timezone.utc).isoformat()
    t0 = time.perf_counter()
    code = subprocess.run(cmd).returncode
    use = resource.getrusage(resource.RUSAGE_CHILDREN)
    stats = {'command': cmd, 'returncode': code, 'started_utc': start,
             'wall_seconds': round(time.perf_counter() - t0, 4),
             'cpu_user_seconds': round(use.ru_utime, 4),
             'cpu_system_seconds': round(use.ru_stime, 4), 'max_child_rss_kib': use.ru_maxrss}
    Path(dest).write_text(json.dumps(stats, indent=2) + '\n')
    sys.exit(code)
