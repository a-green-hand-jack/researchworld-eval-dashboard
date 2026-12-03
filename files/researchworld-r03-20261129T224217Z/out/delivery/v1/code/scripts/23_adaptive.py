"""H3 diagnostic: does an adaptive benchmark-selection policy beat the fixed greedy set?  (idea-repo method_and_theory.md 3b, H3)
In the Gaussian factor model the posterior error does not depend on the observed values, so adaptivity cannot help there; a gain on real data
points to non-Gaussian / cluster structure.  Policy (history-only information, per test model): after observing the scores x_S of the benchmarks chosen so far,
take the K history models nearest to the test model on S (standardised Euclidean) and pick the unobserved candidate j with the largest local
variance explained over all unobserved benchmarks, sum_t cov_K(j,t)^2 / var_K(j)  (a local, value-dependent analogue of the A-optimal gain).
The first benchmark is the greedy-A first pick (nothing observed yet).  Inference is the same factor posterior for the fixed and the adaptive set,
so the contrast is selection only; the fixed target set T0 (25% of the benchmarks, never selectable) is the one of scripts/10_run_dense.py.
python scripts/23_adaptive.py --data mteb_A|oll --reps 0:5 --out DIR [--K 20,40] [--ks 2,5,12,20]
"""
import os, sys, argparse, time, zlib
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
from multiprocessing import Pool
import data as dd, methods as mt
from fa import FA, greedy_fa
from experiment import metrics_block, RANKS

ap = argparse.ArgumentParser()
ap.add_argument('--data', default='mteb_A'); ap.add_argument('--reps', default='0:5'); ap.add_argument('--out', required=True)
ap.add_argument('--K', default='20,40'); ap.add_argument('--ks', default='2,5,12,20'); ap.add_argument('--procs', type=int, default=2)
ap.add_argument('--max_models', type=int, default=0)
args = ap.parse_args()
os.makedirs(args.out, exist_ok=True)
D = dd.load_mteb('A') if args.data == 'mteb_A' else dd.load_oll()
if args.max_models and len(D['models']) > args.max_models:
    keep = np.sort(np.random.default_rng(7).choice(len(D['models']), args.max_models, replace=False))
    for k in ('X', 'date', 'org'): D[k] = np.asarray(D[k])[keep]
    D['models'] = [D['models'][i] for i in keep]
KS = [int(x) for x in args.ks.split(',')]; KNN = [int(x) for x in args.K.split(',')]
a, b = map(int, args.reps.split(':'))


def adaptive_set(Xh, x, k, cand, first, K):
    """Adaptive kNN-variance policy for one test row x (standardised); returns the ordered list of k selected benchmarks."""
    S = [int(first)]
    N = Xh.shape[1]
    while len(S) < k:
        d = ((Xh[:, S] - x[S]) ** 2).mean(1)
        nb = Xh[np.argsort(d)[:K]]
        nb = nb - nb.mean(0)
        C = nb.T @ nb / max(K - 1, 1)                           # local covariance (N, N)
        un = np.ones(N, bool); un[S] = False
        num = (C[:, un] ** 2).sum(1)                              # sum over unobserved t of cov(j,t)^2
        gain = num / (np.diag(C) + 1e-6)
        gain[~np.isin(np.arange(N), cand)] = -np.inf; gain[S] = -np.inf
        S.append(int(np.argmax(gain)))
    return S


def work(job):
    sid, itr, ite = job
    fn = os.path.join(args.out, f'{sid}.parquet')
    if os.path.exists(fn): return sid, 'skip'
    t0 = time.time()
    rng = np.random.default_rng(zlib.crc32(sid.encode()))
    X = D['X']; N = X.shape[1]
    Xh_raw = X[itr]; mu, sd = Xh_raw.mean(0), Xh_raw.std(0) + 1e-9
    Xh, Xt = (Xh_raw - mu) / sd, (X[ite] - mu) / sd
    q75 = np.quantile(Xh, 0.75, axis=0)
    T0 = np.sort(rng.choice(N, int(round(0.25 * N)), replace=False)); cand = np.setdiff1d(np.arange(N), T0)
    r, _ = mt.choose_rank_fa(Xh, [q for q in RANKS if q < min(Xh.shape) // 2], seed=int(rng.integers(1 << 30)))
    fa = FA(r).fit(Xh)
    order = greedy_fa(fa.Lam, fa.psi, max(KS), cand, W=None, criterion='A')
    rows = []
    # fixed greedy set
    for k in KS:
        S = order[:k]
        P = fa.predict_many(Xt[:, S], S)[0]
        m = metrics_block(P, Xt, Xh, T0, sd, q75, None)
        rows.append(pd.DataFrame(dict(m, model=ite, selector='greedyA_fixed', inference='fa', k=k)))
    # adaptive sets (one per test model)
    for K in KNN:
        sets = [adaptive_set(Xh, Xt[i], max(KS), cand, order[0], K) for i in range(len(ite))]
        ov = {}
        for k in KS:
            P = np.zeros_like(Xt)
            for i, Sx in enumerate(sets):
                P[i] = fa.predict_many(Xt[i:i + 1][:, Sx[:k]], Sx[:k])[0][0]
            m = metrics_block(P, Xt, Xh, T0, sd, q75, None)
            df = pd.DataFrame(dict(m, model=ite, selector=f'adaptiveKNN{K}', inference='fa', k=k))
            df['overlap_with_fixed'] = [len(set(Sx[:k]) & set(order[:k])) / k for Sx in sets]
            rows.append(df)
    out = pd.concat(rows, ignore_index=True); out['split'] = sid; out['rank'] = r
    out.to_parquet(fn)
    return sid, round(time.time() - t0, 1)


if __name__ == '__main__':
    J = []
    for rep in range(a, b):
        J += list(dd.make_splits('random', D, rep))
    print('splits', len(J), flush=True)
    with Pool(args.procs) as p:
        for r in p.imap_unordered(work, J): print(r, flush=True)
