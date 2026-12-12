"""Item-level predictability of target responses from source-derived features (an upper bound on the variance
reduction any regression-type estimator with these features can reach).  For every (benchmark, split) task and
target model m, regress y_mi on [1, pbar_i, u_i1..u_ik] over ALL N items (OLS; k=4 left-singular directions of the
centred source response matrix, item scores), R2_m = 1 - RSS/TSS.  Then 1-R2 is the asymptotic variance ratio of the
(population-oracle) GREG estimator vs simple random sampling.  Usage: python oracle_r2.py OUT.json"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from bp import *
res = {}
for b in BENCHMARKS:
    Y, names = load_benchmark(b); N = Y.shape[1]
    for s in make_splits(Y, names, b):
        Ys, Yt = Y[s['src']], Y[s['tgt']]
        pb = Ys.mean(0)
        Z = Ys - pb
        U, sv, Vt = np.linalg.svd(Z, full_matrices=False)
        F = np.column_stack([np.ones(N), pb, Vt[:4].T])
        r2 = []
        for y in Yt:
            beta, *_ = np.linalg.lstsq(F, y, rcond=None)
            rss = ((y - F @ beta) ** 2).sum(); tss = ((y - y.mean()) ** 2).sum()
            r2.append(1 - rss / tss)
        res[f"{b}|{s['kind']}|{s['rep']}"] = dict(r2_mean=float(np.mean(r2)), r2_all=[float(x) for x in r2])
json.dump(res, open(sys.argv[1], 'w'))
print('done', len(res))
