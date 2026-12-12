#!/usr/bin/env python3
"""Emit a frozen roster and execute/replay exact jobs. Invoke from the source root."""
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import random
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

PILOT = [(31,32,.45,.5,1,'learned'),(31,128,.45,.5,1,'learned'),(31,256,.45,.5,1,'learned'),
         (31,128,.45,1.5,1,'learned'),(31,128,.45,0,1,'learned'),(31,128,.45,.5,.5,'learned'),
         (31,128,.30,.5,1,'learned'),(31,128,.60,.5,1,'learned'),(47,128,.45,.5,1,'learned'),
         (31,256,.45,.5,1,'frozen'),(31,256,.45,.5,1,'shuffle'),(31,32,.45,.5,1,'shuffle')]
W = [32, 64, 128, 256]
PANELS = {'base':(31,.45,.5,'learned',24,W),'zero':(31,.45,0.,'learned',24,W),
          'sparse':(31,.30,.5,'learned',16,W),'dense':(31,.60,.5,'learned',16,W),
          'larger':(47,.45,.5,'learned',16,W),'frozen':(31,.45,.5,'frozen',16,[32,256]),
          'shuffle':(31,.45,.5,'shuffle',16,[32,256])}
SEQ = ['step','train_correct','test_correct','train_loss','test_loss','orbit_acc','orbit_rms',
       'residual_rms','test_rule_margin','test_residual_margin','feature_move','weight_rms',
       'r25_correct','r50_correct','r75_correct']
H, CK = 8000, 25

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def roster():
    rng = random.Random(1202973867)
    seeds = {(p,i):(rng.getrandbits(63),rng.getrandbits(63)) for p in [31,47] for i in range(24)}
    jobs = []
    for panel,(p,f,wd,variant,count,widths) in PANELS.items():
        for w in widths:
            for b in range(count):
                s, init = seeds[p,b]
                jobs.append(dict(key=f'{panel}-w{w}-b{b:02d}',panel=panel,width=w,p=p,fraction=f,decay=wd,
                                 variant=variant,block=b,split_seed=s,init_seed=init,steps=H,checkpoint=CK,
                                 lr=.003,scale=1.0))
    random.Random(627).shuffle(jobs)
    return jobs

def read_trace(path, j):
    rows = []
    n = int(j['p']**2*j['fraction']); m = j['p']**2-n
    with Path(path).open(newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != SEQ:
            raise ValueError(f'{path}: invalid header')
        for i,r in enumerate(reader):
            x = {k:(int(v) if k == 'step' or k.endswith('_correct') else float(v)) for k,v in r.items()}
            if (x['step'] != i*j['checkpoint'] or not all(map(math.isfinite,x.values())) or
                not 0 <= x['train_correct'] <= n or not 0 <= x['orbit_acc'] <= 1 or
                any(not 0 <= x[k] <= m for k in SEQ if k.endswith('_correct') and k!='train_correct')):
                raise ValueError(f'{path}: invalid trace row {i}')
            rows.append(x)
    if len(rows) != 1+j['steps']//j['checkpoint']:
        raise ValueError(f'{path}: incomplete trace')
    return rows

def args_for(j):
    keys = 'p width steps checkpoint split_seed init_seed fraction decay lr scale variant'.split()
    return ['./train', *(str(j[k]) for k in keys)]

def completed(out,j,rev):
    path = out / (j['key']+'.csv')
    try:
        r = json.loads(path.with_suffix('.json').read_text())
        return (r['spec']==j and r['revision']==rev and r['exit_status']==0 and
                r['trace_sha256']==digest(path) and bool(read_trace(path,j)))
    except (OSError, ValueError, KeyError, TypeError):
        return False

lock = threading.Lock()

def worker(out, j, rev):
    dest = out / (j['key']+'.csv')
    if completed(out,j,rev):
        return False
    attempt = out / 'attempts' / f"{j['key']}-{time.time_ns()}"
    attempt.mkdir(parents=True)
    temp = attempt/'trace.csv'
    start = time.perf_counter()
    launch = dict(spec=j, revision=rev, argv=args_for(j), start=utc())
    try:
        with temp.open('w') as f, (attempt/'stderr.log').open('w') as err:
            with subprocess.Popen(launch['argv'], stdout=f, stderr=err, env={**os.environ, 'OPENBLAS_NUM_THREADS':'1', 'OMP_NUM_THREADS':'1'}) as process:
                launch['pid'] = process.pid
                (attempt/'launch.json').write_text(json.dumps(launch,indent=2)+'\n')
                launch['exit_status'] = process.wait()
        if launch['exit_status']:
            raise RuntimeError(f"train exit {launch['exit_status']}")
        read_trace(temp,j)
        launch['trace_sha256'] = digest(temp)
        os.replace(temp,dest)
    except Exception as e:
        launch['error'] = repr(e)
        raise
    finally:
        launch.update(end=utc(),seconds=time.perf_counter()-start)
        log = attempt/'result.json'
        log.write_text(json.dumps(launch,indent=2)+'\n')
        if 'error' not in launch:
            receipt = attempt/'publish.json'
            receipt.write_bytes(log.read_bytes())
            os.replace(receipt,dest.with_suffix('.json'))
    with lock:
        print(j['key'], f"{launch['seconds']:.3f} s", flush=True)
    return True

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--freeze',action='store_true'); ap.add_argument('--out',default='runs',type=Path)
    ap.add_argument('--plan',default=Path('plan.json'),type=Path)
    ap.add_argument('--workers',default=4,type=int); ap.add_argument('--validate',action='store_true')
    ap.add_argument('--key',action='append',default=[]); ap.add_argument('--pilot',action='store_true')
    args = ap.parse_args()
    if args.pilot:
        rev=digest('train.cpp'); args.out.mkdir(parents=True,exist_ok=True)
        jobs = [dict(key=f'pilot{i:02d}',panel='pilot',width=w,p=p,fraction=f,decay=d,variant=v,block=0,
                     split_seed=88,init_seed=333,steps=6000,checkpoint=50,lr=.003,scale=s)
                for i,(p,w,f,d,s,v) in enumerate(PILOT)]
    elif args.freeze:
        with args.plan.open('x') as f:
            json.dump(dict(revision=digest('train.cpp'),runner_sha256=digest(__file__),lock_utc=utc(),jobs=roster()),f,indent=2)
            f.write('\n')
        return
    else:
        plan = json.loads(args.plan.read_text())
        if plan['revision'] != digest('train.cpp') or plan['runner_sha256'] != digest(__file__) or plan['jobs'] != roster():
            raise ValueError('Frozen plan does not match source revisions or roster')
        rev = plan['revision']; jobs = plan['jobs']
    if args.key:
        unknown=set(args.key)-{j['key'] for j in jobs}
        if unknown: ap.error(f'unknown keys: {unknown}')
        jobs = [j for j in jobs if j['key'] in args.key]
    if args.validate:
        invalid = [j['key'] for j in jobs if not completed(args.out,j,rev)]
        extra = [] if args.key else sorted({p.stem for p in args.out.glob('*.csv')}-{j['key'] for j in jobs})
        print(f'complete={len(jobs)-len(invalid)}/{len(jobs)} invalid={invalid} extra={extra}')
        raise SystemExit(int(bool(invalid or extra)))
    args.out.mkdir(parents=True,exist_ok=True)
    # OS releases the exclusive output-directory lease even if this runner dies.
    import fcntl
    with (args.out/'.lock').open('w') as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        errors=[]
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            pending = {pool.submit(worker,args.out,j,rev):j for j in jobs}
            for fut in as_completed(pending):
                try: fut.result()
                except Exception as e:
                    errors.append((pending[fut]['key'],str(e))); print(errors[-1],flush=True)
        if errors: raise SystemExit(1)

if __name__=='__main__': main()
