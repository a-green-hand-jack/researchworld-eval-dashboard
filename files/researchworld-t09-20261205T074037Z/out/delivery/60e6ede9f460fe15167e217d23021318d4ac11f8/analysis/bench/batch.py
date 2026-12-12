"""Run the full frozen graph registry, sharded across CPU processes."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stage',required=True,choices=('pilot','confirm','topup'))
    p.add_argument('--counts',type=Path,default=Path('plan/counts.json'))
    p.add_argument('--archive',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--chunk',type=int,default=250)
    a = p.parse_args()
    from .graphs import SPECS
    counts = {s.name:200 for s in SPECS if s.core} if a.stage=='pilot' else json.loads(a.counts.read_text())['confirm_draws']
    cmd = []
    for s in SPECS:
        n = counts.get(s.name)
        if n is None or (a.stage=='topup' and not s.core):
            continue
        common = ['--graph',s.name,'--archive',str(a.archive),'--out',str(a.out)]
        if a.stage == 'topup':
            cmd.append(['bench.topup',*common,'--fit-draws',str(n)])
        else:
            for start in range(0,n,a.chunk):
                cmd.append(['bench.run',*common,'--stage',a.stage,'--draws',str(min(n-start,a.chunk)),'--start',str(start)])
    # Longest shards are first, deterministic task list; results never depend on scheduling order.
    def run(args):
        module,*opts = args
        subprocess.run([sys.executable,'-m',module,*opts],check=True)
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        list(pool.map(run,cmd))


if __name__ == '__main__':
    main()
