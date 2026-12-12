"""CPU batch runner. Each child handles fixed graphs or deterministic replicate shards."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from gate.design import SPECS, snap_download


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=('download','topology','pilot','primary','bump'))
    p.add_argument('--snap',type=Path,default=Path('data/facebook_combined.txt.gz'))
    p.add_argument('--out',type=Path,default=Path('build'))
    p.add_argument('--plan',type=Path,default=Path('primary_plan.json'))
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--pilot-reps',type=int,default=200)
    p.add_argument('--bump-reps',type=int,default=3000)
    p.add_argument('--shard-size',type=int,default=250)
    p.add_argument('--only',type=int,nargs='+')
    a=p.parse_args()
    snap_download(a.snap)
    if a.phase=='download':
        return
    plan=json.loads(a.plan.read_text()) if a.phase=='primary' else {}
    selected=[s for s in SPECS if (a.only is None or s.id in a.only) and (
        a.phase=='topology' or (s.family=='linked')==(a.phase=='bump'))]
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
    tasks=[]
    for spec in selected:
        n={'topology':1,'pilot':a.pilot_reps,'bump':a.bump_reps}.get(a.phase)
        if n is None:
            n=plan['graphs'][spec.name]['R']
        extra=plan.get('graphs',{}).get(spec.name,{}).get('additional_quadratic_M',[])
        # The 200-draw pilot is one shard per graph. Primary is sharded for load balance.
        step=a.shard_size if a.phase in ('primary','bump') else n
        for first in range(0,n,step):
            tasks.append((spec,first,min(first+step,n),extra))

    def run(t):
        spec,first,last,extra=t
        cmd=[sys.executable,'-m','gate.simulate','--snap',str(a.snap),'--phase',a.phase,
             '--graph',str(spec.id),'--out',str(a.out/a.phase),'--first',str(first),'--last',str(last)]
        if extra:
            cmd+=['--extra',*map(str,extra)]
        subprocess.run(cmd,env=env,check=True)

    start=time.perf_counter()
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        list(pool.map(run,tasks))
    print(f'Completed {len(tasks)} {a.phase} tasks in {time.perf_counter()-start:.2f}s ({a.workers} workers).',flush=True)


if __name__=='__main__':
    main()
