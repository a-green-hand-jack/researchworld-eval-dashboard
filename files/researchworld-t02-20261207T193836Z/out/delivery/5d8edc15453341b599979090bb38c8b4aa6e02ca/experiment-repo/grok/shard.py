"""Run an explicit block list in a resource job, erroring if any worker fails."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path


def _worker(plan, panel, out, blocks):
    return subprocess.run([sys.executable,'-u','-m','grok.worker','--plan',str(plan),
        '--panel',panel,'--out',str(out),'--blocks',*map(str,blocks)],check=False).returncode


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan',type=Path,required=True);p.add_argument('--panel',required=True)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--workers',type=int,required=True)
    p.add_argument('--blocks',nargs='+',type=int,required=True)
    a=p.parse_args()
    if not 1<=a.workers<=len(os.sched_getaffinity(0)):
        p.error('workers must fit current CPU affinity')
    if len(set(a.blocks))!=len(a.blocks):
        p.error('duplicate block assignment')
    jobs=[]
    with ThreadPoolExecutor(a.workers) as pool:
        for work in [a.blocks[j::a.workers] for j in range(a.workers)]:
            if work:
                jobs.append(pool.submit(_worker,a.plan,a.panel,a.out,work))
        failed=[f.result() for f in as_completed(jobs) if f.result()!=0]
    if failed:
        raise SystemExit(f'worker failure disposition: {failed}; validate committed keys, retry missing only')


if __name__=='__main__':
    main()
