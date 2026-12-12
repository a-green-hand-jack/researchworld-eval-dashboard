"""Setting B (sparse MTEB with the availability constraint).
python scripts/11_run_sparse.py --mode standard|group --split random|family|temporal --reps 0:3 --out DIR [--procs 2 --max_test N]
One parquet per split (resume-safe) plus an info json."""
import os, sys, argparse, json, time, zlib
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1'); os.environ.setdefault('MKL_NUM_THREADS', '1')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
from multiprocessing import Pool
import data as dd
import sparse as sp

ap = argparse.ArgumentParser()
ap.add_argument('--mode', default='standard'); ap.add_argument('--split', default='random')
ap.add_argument('--reps', default='0:1'); ap.add_argument('--out', required=True); ap.add_argument('--procs', type=int, default=2)
ap.add_argument('--draws', type=int, default=3); ap.add_argument('--max_test', type=int, default=0)
ap.add_argument('--sel', default=None); ap.add_argument('--ks', default=None)
args = ap.parse_args()
os.makedirs(args.out, exist_ok=True)
D = dd.load_mteb('B')
a, b = map(int, args.reps.split(':'))
sel = args.sel.split(',') if args.sel else None
ks = [int(x) for x in args.ks.split(',')] if args.ks else None
types = D['types']
gl = [g for g in sorted(set(types)) if (types == g).sum() >= 15] if args.mode == 'group' else None

def jobs():
    for rep in (range(a, b) if args.split != 'temporal' else [0]):
        for sid, itr, ite in dd.make_splits(args.split, D, rep):
            yield sid, itr, ite

def work(job):
    sid, itr, ite = job
    fn = os.path.join(args.out, f'{sid}.parquet')
    if os.path.exists(fn): return sid, 'skip'
    rng = np.random.default_rng(zlib.crc32(sid.encode()))
    t0 = time.time()
    if args.mode == 'standard':
        sl = sel or ['random', 'covered', 'maxvar', 'greedyA', 'greedyA_cost']
    else:
        sl = sel or ['random', 'covered', 'greedyA', 'greedyA_blind']
    out, info = sp.run_split_sparse(D['X'], D['cost'], itr, ite, D['cover'], types, rng, ks=ks, D_random=args.draws,
                                    mode=args.mode, group_list=gl, split_id=sid, sel_list=sl, max_test=args.max_test or None)
    out.to_parquet(fn)
    json.dump(info, open(os.path.join(args.out, f'{sid}.info.json'), 'w'))
    return sid, round(time.time() - t0, 1), len(out)

if __name__ == '__main__':
    J = list(jobs()); print('splits', len(J), flush=True)
    with Pool(args.procs) as p:
        for r in p.imap_unordered(work, J): print(r, flush=True)
