"""Fitted factor structure per outer fold: unique-variance floor and shared-variance shares (C1), at the rank the main grid used (meta['r_ll']).
usage: fa_floor.py DATA SCHEME OUTER  -> /hutian/data/results/fa_<data>_<scheme>_<outer>.json  (collected by analyse_main.py into results/structure.csv)
Same training set, standardisation and FA fit (rank, 150 EM iterations, floor 1e-3) as `exp.Outer.fa_full`; no test rows are touched."""
import sys, os, json, pickle
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from data import *
from lib import FA, col_stats
from run_main import split, OUTDIR

data, scheme, outer = sys.argv[1], sys.argv[2], int(sys.argv[3])
D = load_mteb() if data == 'mteb' else load_ollb()
train, _ = split(D, scheme, outer); X = D['X'][train]
mu, sd = col_stats(X); Z = (X - mu) / sd
meta = pickle.load(open(f'{OUTDIR}/{data}_{scheme}_{outer}.pkl', 'rb'))['meta']
tf = target_folds(D['cat']); r = meta['r_ll']
fa = FA(r, iters=150).fit(Z)
shared = (fa.B ** 2).sum(1); share = shared / (shared + fa.D)
out = dict(data=data, scheme=scheme, outer=outer, r=r, n_train=len(train),
           unique_floor_rmse=float(np.mean([np.sqrt(fa.D[T]).mean() for T in tf])),         # mean over target folds g, targets t of sqrt(D_t) (standardised units)
           unique_floor_by_tfold=[float(np.sqrt(fa.D[T]).mean()) for T in tf],
           shared_share_mean=float(share.mean()), shared_share_median=float(np.median(share)),
           shared_share_by_cat={c: float(share[D['cat'] == c].mean()) for c in sorted(set(D['cat']))},
           top_factor_var_share=float(np.sort((fa.B ** 2).sum(0))[::-1][0] / (shared.sum() + fa.D.sum())),
           heldout_ll_by_rank={int(k): float(v) for k, v in meta['ll'].items()}, n_iter=int(fa.n_iter))
json.dump(out, open(f'{OUTDIR}/fa_{data}_{scheme}_{outer}.json', 'w')); print(json.dumps(out))
