"""Schedule disjoint deterministic shards of the frozen study; report any child failure."""
import argparse
import concurrent.futures
from pathlib import Path
import subprocess
import sys

from .run import load_config


def cells(panel,spec):
    return [(b,f) for b in spec['benchmarks'][panel] for f in spec['folds'][panel]]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--panels',nargs='+',required=True)
    p.add_argument('--jobs',type=int,default=1)
    p.add_argument('--shards',type=int,default=1)
    p.add_argument('--shard',type=int,default=0)
    a = p.parse_args()
    if min(a.shards,a.jobs)<1 or not (0<=a.shard<a.shards):
        raise ValueError('invalid dispatch layout')
    work = []
    for panel in a.panels:
        spec,_ = load_config(panel)
        work += [(panel,bench,f) for bench,f in cells(panel,spec)]
    here = work[a.shard::a.shards]
    if not here:
        raise ValueError('empty shard')
    def run(x):
        panel,bench,f=x
        cmd=[sys.executable,'-u','-m','sparse_eval.run','--data',str(a.data),'worker','--out',str(a.out),'--panel',panel,'--bench',bench,'--fold',str(f)]
        return subprocess.run(cmd,check=False).returncode,x
    failed=[]
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        for code,key in pool.map(run,here):
            if code!=0:
                failed.append((code,key))
    print(f'{len(here)-len(failed)}/{len(here)} completed; failures={failed}',flush=True)
    sys.exit(bool(failed))


if __name__=='__main__':
    main()
