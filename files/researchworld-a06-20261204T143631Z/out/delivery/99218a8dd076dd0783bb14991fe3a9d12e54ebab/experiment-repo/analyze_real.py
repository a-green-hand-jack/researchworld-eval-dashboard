#!/usr/bin/env python3
"""Run all locked real analyses on a validated, complete answer matrix."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import resource
import time

from threadpoolctl import threadpool_limits

from replay import (HALF_SEEDS, PRIMARY_SEED, REAL, load_frame, real_grid, run_primary)


def one(predictions,out,task,shard):
    start=time.monotonic()
    u=resource.getrusage(resource.RUSAGE_SELF)
    frame,ids,subjects=load_frame(predictions)
    if frame.shape!=(14,250,32):
        raise ValueError(f'locked frame shape is 14x250x32, not {frame.shape}')
    with threadpool_limits(limits=1):
        if task=='primary':
            run_primary(frame,ids,REAL,out,PRIMARY_SEED,20000,8,(224,896,1792),4,shard,bbc_limit=2048)
        elif task=='grid':
            real_grid(frame,ids,REAL,out,4096)
        else:
            sub=frame[:,:125] if task=='half_a' else frame[:,125:]
            run_primary(sub,ids,f'{REAL}_{task}',out,HALF_SEEDS[task],8192,8,(224,896,1792))
    u1=resource.getrusage(resource.RUSAGE_SELF)
    return dict(task=task,shard=shard,subjects=subjects,wall_seconds=time.monotonic()-start,
                cpu_seconds=(u1.ru_utime+u1.ru_stime)-(u.ru_utime+u.ru_stime))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('predictions',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--workers',type=int,default=min(7,len(os.sched_getaffinity(0))))
    a=p.parse_args()
    tasks=[('primary',j) for j in range(4)]+[('grid',0),('half_a',0),('half_b',0)]
    started=time.monotonic()
    with ProcessPoolExecutor(a.workers) as pool:
        jobs=[pool.submit(one,a.predictions,a.out,t,j) for t,j in tasks]
        logs=[job.result() for job in jobs]
    d=dict(schedule=logs,wall_seconds=time.monotonic()-started,cpu_seconds=sum(x['cpu_seconds'] for x in logs))
    (a.out/'analysis_runs.json').write_text(json.dumps(d,indent=2)+'\n')
    print(f"All locked real replays completed in {d['wall_seconds']:.1f}s, {d['cpu_seconds']:.1f} CPU seconds",flush=True)


if __name__=='__main__':
    main()
