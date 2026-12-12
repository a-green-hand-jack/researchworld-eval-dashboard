"""H10 stability on the sparse setting B: mean pairwise Jaccard of the selected sets across history resamples, plain vs bagged greedy A.
Selection on B is per test model (candidates = its observed tasks outside its random 25% target set), so the Jaccard is computed per
test model over --nres history subsamples (80%, without replacement), then averaged over the models and the splits.
python scripts/46_r5_stab_sparse.py --reps 100:102 --out FILE.json [--nres 6 --nbag 15 --nmodels 30]
Factor rank: the likelihood rank of the full history (same procedure as scripts/41_r5_sparse.py); fold 0 of each random split.
"""
import os, sys, argparse, json, zlib, time
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np
import data as dd, sparse as sp, r5, r5_sparse as rs
from fa import FA

ap = argparse.ArgumentParser(); ap.add_argument('--reps', default='100:102'); ap.add_argument('--out', required=True)
ap.add_argument('--nres', type=int, default=6); ap.add_argument('--nbag', type=int, default=15); ap.add_argument('--nmodels', type=int, default=30)
args = ap.parse_args()
D = dd.load_mteb('B'); X = D['X']
a, b = map(int, args.reps.split(':'))
res = []
for rep in range(a, b):
    sid, itr, ite = next(iter(dd.make_splits('random', D, rep)))
    t0 = time.time()
    rng = np.random.default_rng(zlib.crc32(('stabB' + sid).encode()))
    Xh_raw, Xt_raw = X[itr], X[ite]
    mu, sd = np.nanmean(Xh_raw, 0), np.nanstd(Xh_raw, 0) + 1e-9
    col_ok = (~np.isnan(Xh_raw)).sum(0) >= 15
    Xh, Xt = (Xh_raw - mu) / sd, (Xt_raw - mu) / sd
    r, _ = sp.choose_rank_sparse(Xh, sp.RANKS_B, seed=int(rng.integers(1 << 30)))
    models = []
    for ii in np.random.default_rng(rep).permutation(len(ite)):
        obs = ~np.isnan(Xt[ii]); O = np.where(obs & col_ok)[0]
        if len(O) < 40: continue
        T, cand = rs.draw_targets(O, np.random.default_rng(zlib.crc32(f'{sid}-t{ii}'.encode())))
        models.append((T, cand))
        if len(models) == args.nmodels: break
    sets = {5: {'plain': [[] for _ in models], 'bag': [[] for _ in models]}, 12: {'plain': [[] for _ in models], 'bag': [[] for _ in models]}}
    for _ in range(args.nres):
        sub = np.sort(rng.choice(len(itr), int(0.8 * len(itr)), replace=False))
        f = FA(r, iters=150).fit(Xh[sub])
        Lb, pb = r5.bootstrap_fits(Xh[sub], r, args.nbag, rng, iters=100)
        for j, (T, cand) in enumerate(models):
            op = r5.greedy_A_multi(f.Lam, f.psi, 12, cand); ob = r5.greedy_A_multi(Lb, pb, 12, cand)
            for k in (5, 12): sets[k]['plain'][j].append(op[:k]); sets[k]['bag'][j].append(ob[:k])
    for k in (5, 12):
        jp = np.mean([r5.jaccard_mean(s) for s in sets[k]['plain']]); jb = np.mean([r5.jaccard_mean(s) for s in sets[k]['bag']])
        res.append(dict(split=sid, k=k, rank=r, n_models=len(models), nres=args.nres, nbag=args.nbag, jaccard_plain=float(jp), jaccard_bagged=float(jb), seconds=round(time.time() - t0)))
        print(res[-1], flush=True)
    json.dump(res, open(args.out, 'w'))
