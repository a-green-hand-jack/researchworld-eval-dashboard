"""Deterministic job grid, resumable by exact config; never silently accepts failure."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import itertools as it
import json
from pathlib import Path
from time import perf_counter
from train import path_for, run

SEEDS = range(101, 121)

def config(seed, fraction, width, decay, labels='rule', features=None, steps=2500, every=10):
    d = dict(p=23, fraction=fraction, seed=seed, labels=labels, width=width, decay=decay,
             lr=.01, steps=steps, every=every)
    if features is not None:
        d['features'] = features
    return d

def grid(stage):
    if stage == 'pilot':
        for w, d in it.product((16,64,192), (.1,.6,1.5)):
            yield config(11,.4,w,d,every=25)
        for f, w, d in it.product((.55,.7), (16,64,192), (.25,1.5,3.)):
            yield config(11,f,w,d,steps=5000,every=25)
        for f, w, d in it.product((.8,.9), (16,64,192), (.25,.8,1.5)):
            yield config(11,f,w,d)
    elif stage == 'eval':
        for seed in SEEDS:
            for f, w, d in it.product((.55,.8), (16,64,192), (.25,.8)):
                yield config(seed,f,w,d)
            for f,w in it.product((.55,.8),(16,192)):
                yield config(seed,f,w,.8,labels='shuffle')
                yield config(seed,f,w,.8,features='frozen')
    elif stage in ('group','group-smoke'):
        for s in (SEEDS if stage=='group' else [99]):
            for f,w in it.product((.55,.8),(16,192)):
                yield dict(config(s,f,w,.8,steps=2500 if stage=='group' else 30),split_policy='grouped')
    elif stage == 'smoke':
        for w in (16, 192):
            for kw in ({}, {'features':'frozen'}, {'labels':'shuffle'}):
                yield config(99, .8, w, .8, steps=30, **kw)
    else:
        raise ValueError(stage)

def job(out, cfg):
    path = path_for(out, cfg)
    if path.exists():
        res = json.loads(path.read_text())
        assert res['config'] == cfg and res['history'][-1][0] == cfg['steps'], path
        return path, 'exists', res['elapsed_s'], res['cpu_s']
    res = run(cfg, path)
    return path, 'trained', res['elapsed_s'], res['cpu_s']

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage', choices=['smoke','pilot','eval','group','group-smoke']); p.add_argument('--workers', type=int, default=4)
    p.add_argument('--root', type=Path, default=Path('results'))
    a=p.parse_args(); out=a.root/a.stage; out.mkdir(parents=True, exist_ok=True)
    cfgs=list(grid(a.stage)); assert len(set(path_for(out,c) for c in cfgs)) == len(cfgs)
    start=perf_counter(); failures=0
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        pending={pool.submit(job, out, c):c for c in cfgs}
        for future in as_completed(pending):
            try:
                path, status, elapsed, cpu = future.result()
                print(f'{status}\t{path}\t{elapsed:.3f}\t{cpu:.3f}', flush=True)
            except Exception as exc:
                failures+=1
                print(f'FAILED\t{pending[future]}\t{exc!r}', flush=True)
    print(f'wall_s={perf_counter()-start:.3f} workers={a.workers} jobs={len(cfgs)} failures={failures}', flush=True)
    return int(failures>0)

if __name__ == '__main__':
    raise SystemExit(main())
