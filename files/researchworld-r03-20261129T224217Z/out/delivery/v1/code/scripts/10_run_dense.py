"""Run the cold-start experiment on a fully observed matrix (MTEB setting A, or the OLL-v1 matrix).

python scripts/10_run_dense.py --data mteb_A|oll --mode standard|group --split random|family|temporal --reps 0:10 --out DIR
Writes one parquet per split into DIR (resume-safe: skips existing).  Threads are pinned to 1; --procs processes.
"""
import os, sys, argparse, json, time, zlib
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1'); os.environ.setdefault('MKL_NUM_THREADS', '1')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
from multiprocessing import Pool
import data as dd
import experiment as ex

ap = argparse.ArgumentParser()
ap.add_argument('--data', default='mteb_A'); ap.add_argument('--mode', default='standard')
ap.add_argument('--split', default='random'); ap.add_argument('--reps', default='0:1')
ap.add_argument('--out', required=True); ap.add_argument('--procs', type=int, default=2)
ap.add_argument('--sel', default=None); ap.add_argument('--inf', default=None); ap.add_argument('--ks', default=None)
ap.add_argument('--draws', type=int, default=5); ap.add_argument('--oracle', action='store_true')
ap.add_argument('--max_models', type=int, default=0, help='subsample models (history+test) for big matrices, 0=all')
ap.add_argument('--tag', default='')
ap.add_argument('--psi_floor', type=float, default=0.05); ap.add_argument('--rank', type=int, default=0, help='fixed factor rank instead of the held-out-likelihood choice')
ap.add_argument('--transform', default='none', help='none|ranknormal: per-benchmark rank-normal transform fitted on the history rows')
ap.add_argument('--t_frac', type=float, default=0.25, help='share of the benchmarks in the fixed target set')
ap.add_argument('--hist_m', type=int, default=0, help='subsample the history to this many models (history-size ablation)')
args = ap.parse_args()
os.makedirs(args.out, exist_ok=True)
D = dd.load_mteb('A') if args.data == 'mteb_A' else dd.load_oll()
if args.max_models and len(D['models']) > args.max_models:
    keep = np.sort(np.random.default_rng(7).choice(len(D['models']), args.max_models, replace=False))
    for k in ('X', 'date', 'org', 'models'):
        D[k] = np.asarray(D[k])[keep] if k != 'models' else [D['models'][i] for i in keep]
    if D['cost'].ndim == 2: D['cost'] = D['cost'][keep]
a, b = map(int, args.reps.split(':'))
sel = args.sel.split(',') if args.sel else None
inf = args.inf.split(',') if args.inf else None
ks = [int(x) for x in args.ks.split(',')] if args.ks else None
types = D['types']

def jobs():
    reps = range(a, b) if args.split != 'temporal' else [0]
    for rep in reps:
        for sid, itr, ite in dd.make_splits(args.split, D, rep):
            if args.mode in ('standard', 'complement'):
                yield sid, itr, ite, None
            else:
                for g in sorted(set(types)):
                    if (types == g).sum() >= 8 and (types != g).sum() >= 8:
                        yield f'{sid}_grp-{g}', itr, ite, g

def ranknormal(X, itr):
    """per-benchmark normal-scores transform through the history empirical CDF (mid-rank), applied to every row."""
    from scipy.special import ndtri
    Z = np.empty_like(X, dtype=float); M = len(itr)
    for j in range(X.shape[1]):
        h = np.sort(X[itr, j])
        F = (np.searchsorted(h, X[:, j], 'left') + np.searchsorted(h, X[:, j], 'right')) / (2.0 * M)
        Z[:, j] = ndtri(np.clip(F, 0.5 / M, 1 - 0.5 / M))
    return Z


def work(job):
    sid, itr, ite, g = job
    fn = os.path.join(args.out, f'{sid}.parquet')
    if os.path.exists(fn):
        return sid, 'skip'
    rng = np.random.default_rng(zlib.crc32(sid.encode()))
    t0 = time.time()
    if args.hist_m and args.hist_m < len(itr):
        itr = np.sort(np.random.default_rng(zlib.crc32(('h' + sid).encode())).choice(itr, args.hist_m, replace=False))
    meta = dict(cover=D['cover'])
    kw = {}
    if g is not None:
        T = np.where(types == g)[0]; cand = np.where(types != g)[0]
        kw = dict(T_fixed=T, cand=cand, W_target=True)
        sl = sel or ['random', 'covered', 'central', 'pivqr', 'greedy_ridge', 'greedyA', 'greedyA_blind']
    elif args.mode == 'standard':
        # fixed random target set T0 (25% of the benchmarks), never selected; the same targets for every selector
        N = D['X'].shape[1]
        T0 = np.sort(rng.choice(N, int(round(args.t_frac * N)), replace=False))
        kw = dict(T_fixed=T0, cand=np.setdiff1d(np.arange(N), T0), W_target=False)
        sl = sel or ['random', 'covered', 'maxvar', 'central', 'kmedoids', 'hier', 'pivqr', 'leverage', 'greedy_ridge',
                     'greedyA', 'greedyD', 'greedyA_cost'] + (['oracle'] if args.oracle else [])
    else:
        sl = sel or ['random', 'covered', 'maxvar', 'central', 'kmedoids', 'hier', 'pivqr', 'leverage', 'greedy_ridge',
                     'greedyA', 'greedyD', 'greedyExact', 'greedyA_cost'] + (['oracle'] if args.oracle else [])
    Xuse = D['X']
    if args.transform == 'ranknormal':
        Xuse = ranknormal(D['X'], itr)
    out, info = ex.run_split(Xuse, itr, ite, meta, D['cost'], rng, ks=ks, D_random=args.draws, sel_list=sl, inf_list=inf,
                             split_id=sid, psi_floor=args.psi_floor, rank=(args.rank or None), **kw)
    out['group'] = g if g is not None else ''
    out['mode'] = args.mode
    if args.mode == 'complement':
        fl = ex.floor_split(D['X'], itr, ite)
        fl.to_parquet(os.path.join(args.out, f'{sid}.floor.parquet'))
    out.to_parquet(fn)
    json.dump(info, open(os.path.join(args.out, f'{sid}.info.json'), 'w'))
    return sid, round(time.time() - t0, 1)

if __name__ == '__main__':
    J = list(jobs())
    print('splits', len(J), flush=True)
    with Pool(args.procs) as p:
        for r in p.imap_unordered(work, J):
            print(r, flush=True)
