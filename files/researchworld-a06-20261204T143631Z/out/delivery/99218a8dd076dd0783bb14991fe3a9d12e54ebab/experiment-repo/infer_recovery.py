#!/usr/bin/env python3
"""Run one shard's frozen missing-batch pieces on disjoint CPU lanes.

Call inside a tracked compute job (not as a background process in the agent
sandbox). CPU affinity only narrows each worker to a CPU already assigned to
this job. With fewer assigned CPUs, run the same partitions in waves.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('assets',type=Path)
    p.add_argument('plan',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('shard',type=int)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    plan=json.loads(a.plan.read_text())
    parts=[r for r in plan['remaining'] if r['shard']==a.shard]
    assert parts and plan['n']==3500
    lanes=sorted(os.sched_getaffinity(0))
    infer=str(Path(__file__).with_name('infer.py').resolve())
    env={**os.environ,'OMP_NUM_THREADS':'1','OMP_WAIT_POLICY':'PASSIVE','GOMP_SPINCOUNT':'0',
         'LD_LIBRARY_PATH':str((a.assets/'libgomp/usr/lib/x86_64-linux-gnu').resolve())
             +(os.pathsep+os.environ['LD_LIBRARY_PATH'] if os.environ.get('LD_LIBRARY_PATH') else '')}
    env.pop('OMP_PLACES',None)
    env.pop('OMP_PROC_BIND',None)
    for start in range(0,len(parts),len(lanes)):
        running=[]
        try:
            for lane,row in zip(lanes,parts[start:start+len(lanes)]):
                target=a.out/row['output']
                mode='a' if target.exists() else 'w'
                cmd=['taskset','-c',str(lane),sys.executable,'-u',infer,str(a.assets),str(target),
                     '--threads','1','--slots',str(plan['slots']),'--shards',str(plan['shards']),
                     '--shard',str(a.shard),'--batch-ids',','.join(map(str,row['batch_ids']))]
                if target.exists():
                    cmd.append('--resume')
                with target.with_suffix('.decode.log').open(mode) as log:
                    running.append((target,subprocess.Popen(cmd,stdout=log,stderr=log,env=env)))
                print(f'launched {target.name} rows={row["rows"]} cpu={lane}',flush=True)
            errors=[t for t,proc in running if proc.wait()!=0]
            if errors:
                raise RuntimeError(f'inference worker failures: {errors}')
        finally:
            for _,proc in running:
                if proc.poll() is None:
                    proc.terminate()
    print(f'shard {a.shard} recovered {sum(r["rows"] for r in parts)} rows',flush=True)


if __name__=='__main__':
    main()
