"""Run cells (one batch of same-shape models each) from a JSON file; write one .npz per cell.

usage: python src/runner.py cells.json OUTDIR [--only name1,name2] [--skip-existing]
A cell: {"name":..., "p":59, "alpha":0.6, "d":64, "w":128, "param":"std", "op":"add", "labels":"true",
         "steps":20000, "eval_every":20, "center":false, "done_rule":"gen", "w_ref":null,
         "grid": {"seed":[0,1,..], "s":[1.0], "wd":[1.0], "lr":[1e-3], "gamma":[1.0], "norm0":[null]}}
The model specs are the full cross-product of `grid`.  Seeds: `seed` is used for both init and split
unless `split_seed` is listed in the grid.
"""
import sys, os, json, itertools, time, argparse
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grok

DEF = dict(p=59, alpha=0.6, d=64, w=128, param='std', op='add', labels='true', steps=20000, eval_every=20,
           center=False, done_rule='gen', w_ref=None, tau_done=0.99, hold=2)


def expand(grid):
    keys = list(grid)
    return [dict(zip(keys, vals)) for vals in itertools.product(*[grid[k] for k in keys])]


def run_cell(cell, outdir, log=False):
    c = {**DEF, **cell}
    specs = expand(c['grid'])
    t0 = time.time()
    ser, sv, info = grok.run_batch(c['p'], c['alpha'], c['d'], c['w'], specs, c['steps'], c['eval_every'], c['param'],
                                   c['w_ref'], c['op'], c['labels'], c['center'], c['done_rule'], c['tau_done'], c['hold'],
                                   log=log, threads=1)
    meta = {k: v for k, v in c.items() if k != 'grid'}
    meta.update(info=info, specs=specs, torch=__import__('torch').__version__)
    np.savez_compressed(os.path.join(outdir, c['name'] + '.npz'), steps=sv, meta=json.dumps(meta), **ser)
    return time.time() - t0


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cells'); ap.add_argument('outdir')
    ap.add_argument('--only', default=''); ap.add_argument('--skip-existing', action='store_true')
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    cells = json.load(open(a.cells))
    only = set(filter(None, a.only.split(',')))
    for cell in cells:
        if only and cell['name'] not in only:
            continue
        if a.skip_existing and os.path.exists(os.path.join(a.outdir, cell['name'] + '.npz')):
            continue
        dt = run_cell(cell, a.outdir)
        print(f"DONE {cell['name']} {dt:.0f}s", flush=True)
