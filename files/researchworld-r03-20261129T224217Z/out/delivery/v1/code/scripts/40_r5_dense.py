"""Round 5 on a fully observed matrix (MTEB A, OLL v1): stacked inference (H6), calibrated forecast / stopping (H7, H1'),
bagged greedy (H10).  Fresh splits: random reps >= 100 (seed 1000+rep), family reps >= 1000 (seed 2000+rep = 3000+).

python scripts/40_r5_dense.py --data mteb_A|oll --split random|family --reps 100:104 --out DIR [--max_models 1500]

Per split: DIR/<id>.parquet (per test model: selector, inference, k, mse_std over the fixed target set T0),
DIR/<id>.cal.parquet (per k: stack weights, closed-form / calibrated / conformal forecasts), DIR/<id>.info.json
(rank, bagged and plain selected sets, Jaccard stability across history resamples).  Resume-safe.
T0 = 25% of the benchmarks drawn as in scripts/10_run_dense.py (rng seeded by crc32 of the split id); never selectable.
"""
import os, sys, argparse, json, time, zlib
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1'); os.environ.setdefault('MKL_NUM_THREADS', '1')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
from multiprocessing import Pool
import data as dd, methods as mt, r5
from fa import FA, greedy_fa

ap = argparse.ArgumentParser()
ap.add_argument('--data', default='mteb_A'); ap.add_argument('--split', default='random'); ap.add_argument('--reps', default='100:101')
ap.add_argument('--out', required=True); ap.add_argument('--procs', type=int, default=2)
ap.add_argument('--max_models', type=int, default=0)
ap.add_argument('--nbag', type=int, default=30); ap.add_argument('--nres', type=int, default=8, help='history resamples for the stability of selected sets (0 = skip)')
ap.add_argument('--ks', default='1,2,3,4,5,6,8,10,12,16,20,25,30,40')
args = ap.parse_args()
os.makedirs(args.out, exist_ok=True)
D = dd.load_mteb('A') if args.data == 'mteb_A' else dd.load_oll()
if args.max_models and len(D['models']) > args.max_models:
    keep = np.sort(np.random.default_rng(7).choice(len(D['models']), args.max_models, replace=False))
    for k in ('X', 'date', 'org', 'models'):
        D[k] = np.asarray(D[k])[keep] if k != 'models' else [D['models'][i] for i in keep]
a, b = map(int, args.reps.split(':'))
KS = [int(x) for x in args.ks.split(',')]


def jobs():
    for rep in range(a, b):
        for sid, itr, ite in dd.make_splits(args.split, D, rep):
            yield sid, itr, ite


def rows_for(sel, inf, k, P, Yt, ite, sid):
    e = ((P - Yt) ** 2).mean(1)
    return pd.DataFrame(dict(model=np.asarray(ite), selector=sel, inference=inf, k=k, mse_std=e, split=sid))


def work(job):
    sid, itr, ite = job
    fn = os.path.join(args.out, f'{sid}.parquet')
    if os.path.exists(fn): return sid, 'skip'
    t0 = time.time()
    rng = np.random.default_rng(zlib.crc32(sid.encode()))
    X = D['X']; N = X.shape[1]
    T0 = np.sort(rng.choice(N, int(round(0.25 * N)), replace=False))
    cand = np.setdiff1d(np.arange(N), T0)
    ks = [k for k in KS if k <= len(cand)]
    kmax = max(ks)
    Xh_raw, Xt_raw = X[itr], X[ite]
    mu, sd = Xh_raw.mean(0), Xh_raw.std(0) + 1e-9
    Xh, Xt = (Xh_raw - mu) / sd, (Xt_raw - mu) / sd
    Yt = Xt[:, T0]
    # history-only model fit and rank (same procedure as the first results)
    r, ll = mt.choose_rank_fa(Xh, [q for q in (1, 2, 3, 4, 5, 6, 8, 10, 12, 16) if q < min(Xh.shape) // 2], seed=int(rng.integers(1 << 30)))
    fa = FA(r).fit(Xh)
    order = r5.greedy_A_multi(fa.Lam, fa.psi, kmax, cand)
    # bagged greedy: gains averaged over nbag bootstrap refits of the history
    brng = np.random.default_rng(zlib.crc32(('bag' + sid).encode()))
    Lb, pb = r5.bootstrap_fits(Xh, r, args.nbag, brng)
    order_bag = r5.greedy_A_multi(Lb, pb, kmax, cand)
    # pseudo-new-model runs on the history -> stack weights and calibration
    pseudo = r5.crossfit(Xh, T0, cand, r, ks, seed=int(rng.integers(1 << 30)))
    w = {k: r5.stack_weights(pseudo[k]) for k in ks}
    plug = {k: fa.expected_sq_error(order[:k], T0) / len(T0) for k in ks}
    cal = r5.calibrate(pseudo, ks, plug, w, seed=int(rng.integers(1 << 30)))
    # best single member by pseudo-run MSE (select-by-CV baseline), equal-weight average
    best_member = {k: min(r5.MEMBERS, key=lambda m: ((pseudo[k]['P'][m] - pseudo[k]['Y']) ** 2).mean()) for k in ks}
    out = []
    for sel, ordr in (('greedyA', order), ('bagged', order_bag)):
        for k in ks:
            S = ordr[:k]
            P = r5.members_predict(Xh, Xt, S, fa)
            P = {m: v[:, T0] for m, v in P.items()}
            for m in r5.MEMBERS: out.append(rows_for(sel, m, k, P[m], Yt, ite, sid))
            if sel == 'greedyA':
                out.append(rows_for(sel, 'stack', k, sum(w[k][i] * P[m] for i, m in enumerate(r5.MEMBERS)), Yt, ite, sid))
                out.append(rows_for(sel, 'avg3', k, sum(P[m] for m in r5.MEMBERS) / 3, Yt, ite, sid))
                out.append(rows_for(sel, 'bestcv', k, P[best_member[k]], Yt, ite, sid))
    # reference rows: k = 0 (history mean) and the floor (all candidate benchmarks observed; fa / ridge / forest)
    out.append(rows_for('none', 'mean', 0, np.zeros_like(Yt), Yt, ite, sid))
    Pf = r5.members_predict(Xh, Xt, list(cand), fa, names=('fa', 'ridge'))
    for m in ('fa', 'ridge'): out.append(rows_for('all', m, len(cand), Pf[m][:, T0], Yt, ite, sid))
    out.append(rows_for('all', 'forest', len(cand), mt.build_inferer('forest', Xh, list(cand)).predict(Xt[:, cand])[:, T0], Yt, ite, sid))
    df = pd.concat(out, ignore_index=True)
    df.to_parquet(fn)
    cal['split'] = sid; cal['rank'] = r
    cal.to_parquet(os.path.join(args.out, f'{sid}.cal.parquet'))
    # stability of the selected set across history resamples (80% subsamples), plain vs bagged greedy
    info = dict(split=sid, rank=r, M_hist=len(itr), n_test=len(ite), order=[int(x) for x in order[:12]], order_bag=[int(x) for x in order_bag[:12]],
                jaccard_plain_bag=float(len(set(order[:12]) & set(order_bag[:12])) / len(set(order[:12]) | set(order_bag[:12]))))
    if args.nres:
        srng = np.random.default_rng(zlib.crc32(('stab' + sid).encode()))
        sets_p = {5: [], 12: []}; sets_b = {5: [], 12: []}
        for _ in range(args.nres):
            sub = np.sort(srng.choice(len(itr), int(0.8 * len(itr)), replace=False))
            f = FA(r).fit(Xh[sub])
            op = r5.greedy_A_multi(f.Lam, f.psi, 12, cand)
            Lq, pq = r5.bootstrap_fits(Xh[sub], r, args.nbag, srng)
            ob = r5.greedy_A_multi(Lq, pq, 12, cand)
            for k in (5, 12): sets_p[k].append(op[:k]); sets_b[k].append(ob[:k])
        for k in (5, 12):
            info[f'jaccard_plain_k{k}'] = r5.jaccard_mean(sets_p[k]); info[f'jaccard_bagged_k{k}'] = r5.jaccard_mean(sets_b[k])
        info['nres'] = args.nres
    json.dump(info, open(os.path.join(args.out, f'{sid}.info.json'), 'w'))
    return sid, round(time.time() - t0, 1)


if __name__ == '__main__':
    J = list(jobs()); print('splits', len(J), flush=True)
    with Pool(args.procs) as p:
        for r_ in p.imap_unordered(work, J): print(r_, flush=True)
