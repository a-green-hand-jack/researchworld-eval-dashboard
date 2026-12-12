"""Round 5 on the sparse setting B (MTEB 419 x 593, availability constraint): stacked inference (H6), calibrated forecast (H1'),
pattern-conditional factor model (H9), bagged greedy (H10).  Fresh splits: random reps >= 100 (seed 1000+rep).

python scripts/41_r5_sparse.py --split random --reps 100:102 --out DIR [--procs 2 --max_test N --max_pseudo 150 --nbag 30]

Per split: DIR/<id>.parquet (per test model: selector, inference, k, mse_std, forecasts), DIR/<id>.cal.parquet (per k: stack weights,
closed-form / calibrated / conformal forecasts for fa, stack, pcfa), DIR/<id>.info.json.  Resume-safe.
Pseudo-new models: 5-fold cross-fit of the history, at most --max_pseudo held-out history models per split evaluated (random subset);
factor fit, soft-impute completion (lambda of the full fit), pattern-conditional fit are refitted per fold.
"""
import os, sys, argparse, json, time, zlib
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1'); os.environ.setdefault('MKL_NUM_THREADS', '1')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
from multiprocessing import Pool
import data as dd, sparse as sp, r5, r5_sparse as rs
from fa import FA

ap = argparse.ArgumentParser()
ap.add_argument('--split', default='random'); ap.add_argument('--reps', default='100:101'); ap.add_argument('--out', required=True)
ap.add_argument('--procs', type=int, default=2); ap.add_argument('--max_test', type=int, default=0)
ap.add_argument('--max_pseudo', type=int, default=150); ap.add_argument('--nbag', type=int, default=30)
args = ap.parse_args()
os.makedirs(args.out, exist_ok=True)
D = dd.load_mteb('B')
a, b = map(int, args.reps.split(':'))
KS = rs.KS_B
MIN_OBS, MIN_HIST = 40, 15


def jobs():
    for rep in range(a, b):
        for sid, itr, ite in dd.make_splits(args.split, D, rep):
            yield sid, itr, ite


def work(job):
    sid, itr, ite = job
    fn = os.path.join(args.out, f'{sid}.parquet')
    if os.path.exists(fn): return sid, 'skip'
    t0 = time.time()
    rng = np.random.default_rng(zlib.crc32(sid.encode()))
    X = D['X']
    Xh_raw, Xt_raw = X[itr], X[ite]
    mu, sd = np.nanmean(Xh_raw, 0), np.nanstd(Xh_raw, 0) + 1e-9
    col_ok = (~np.isnan(Xh_raw)).sum(0) >= MIN_HIST
    Xh, Xt = (Xh_raw - mu) / sd, (Xt_raw - mu) / sd
    # ---- history-only fits
    r, ll = sp.choose_rank_sparse(Xh, sp.RANKS_B, seed=int(rng.integers(1 << 30)))
    fa = FA(r, iters=150).fit(Xh)
    ms = sp.MaskedSoft(Xh, seed=int(rng.integers(1 << 30)))
    Zc = ms.Zc
    d0 = np.linalg.svd(np.where(~np.isnan(Xh), Xh, 0.0), compute_uv=False)[0]
    lam_frac = ms.lam / d0
    Kc, llK = rs.choose_clusters(Xh, col_ok, r, seed=int(rng.integers(1 << 30)))
    pcf = rs.PCFA(r, Kc, iters=150).fit(Xh, col_ok)
    pc3 = rs.PCFA(r, 3, iters=150).fit(Xh, col_ok)                     # forced K = 3 (exploratory: is the availability structure usable when forced?)
    Lb, pb = r5.bootstrap_fits(Xh, r, args.nbag, np.random.default_rng(zlib.crc32(('bag' + sid).encode())), iters=100)
    print(sid, 'history fits', round(time.time() - t0), 's rank', r, 'clusters', Kc, flush=True)
    # ---- pseudo-new models: 5-fold cross-fit over history models
    M = Xh.shape[0]
    perm = np.random.default_rng(int(rng.integers(1 << 30))).permutation(M)
    parts = np.array_split(perm, 5)
    chosen = set(np.random.default_rng(int(rng.integers(1 << 30))).choice(M, min(args.max_pseudo, M), replace=False).tolist())
    ps = {k: dict(Y=[], P={m: [] for m in rs.STACK}, pc=[], fc_fa=[], fc_pc=[]) for k in KS}
    for f in range(5):
        te = [i for i in parts[f] if i in chosen]; tr = np.concatenate([parts[g] for g in range(5) if g != f])
        if not te: continue
        fa_f = FA(r, iters=150).fit(Xh[tr])
        Zf = sp.MaskedSoft(Xh[tr], lams=(lam_frac,), seed=f).Zc
        pc_f = rs.PCFA(r, Kc, iters=150).fit(Xh[tr], col_ok)
        for i in te:
            xo = Xh[i]; obs = ~np.isnan(xo); O = np.where(obs & col_ok)[0]
            if len(O) < MIN_OBS: continue
            T, cand = rs.draw_targets(O, np.random.default_rng(zlib.crc32(f'{sid}-h{i}'.encode())))
            ks_i = [k for k in KS if k <= len(cand) // 2]
            kmax = max(ks_i)
            order = r5.greedy_A_multi(fa_f.Lam, fa_f.psi, kmax, cand)
            order_pc = r5.greedy_A_multi(pc_f.fa.Lam, pc_f.fa.psi, kmax, cand)
            c = pc_f.assign(obs)
            pr = rs.predict_all(xo, {k: order[:k] for k in ks_i}, T, fa_f, Zf, Xh[tr])
            for k in ks_i:
                S = order_pc[:k]
                m_pc, _ = pc_f.predict(xo[S], S, T, c)
                ps[k]['Y'].append(xo[T]); ps[k]['pc'].append(m_pc)
                ps[k]['fc_pc'].append(pc_f.fa.expected_sq_error(S, T) / len(T)); ps[k]['fc_fa'].append(pr[k]['fc_fa'])
                for m in rs.STACK: ps[k]['P'][m].append(pr[k][m])
                # members at the pseudo-run's own greedy set; the PC-FA run uses its own selection and so has its own entry (Y, pc)
    ks_ok = [k for k in KS if len(ps[k]['Y']) >= 30]
    w, rec, best_member = {}, {}, {}
    for k in ks_ok:
        F = np.stack([np.concatenate(ps[k]['P'][m]) for m in rs.STACK], 1)
        y = np.concatenate(ps[k]['Y'])
        w[k] = r5.simplex_ls(F, y)
        Pm = {m: ps[k]['P'][m] for m in rs.STACK}
        mse = {m: np.array([((p - yy) ** 2).mean() for p, yy in zip(Pm[m], ps[k]['Y'])]) for m in rs.STACK}
        mse['stack'] = np.array([((rs.stack_pred({m: Pm[m][j] for m in rs.STACK}, w[k]) - ps[k]['Y'][j]) ** 2).mean() for j in range(len(ps[k]['Y']))])
        mse_pc = np.array([((p - yy) ** 2).mean() for p, yy in zip(ps[k]['pc'], ps[k]['Y'])])
        fcf = np.array(ps[k]['fc_fa']); fcp = np.array(ps[k]['fc_pc'])
        rec[k] = {'fa': (mse['fa'], fcf), 'stack': (mse['stack'], fcf), 'pcfa': (mse_pc, fcp), 'm_fa': mse['fa'], 'm_ridge': mse['ridge'], 'm_knn': mse['knn']}
        best_member[k] = min(rs.STACK, key=lambda m: mse[m].mean())
    print(sid, 'pseudo runs', round(time.time() - t0), 's', flush=True)
    # ---- test models
    out, kk = [], []
    order_models = list(range(len(ite)))
    if args.max_test and len(order_models) > args.max_test:
        order_models = sorted(rng.choice(order_models, args.max_test, replace=False).tolist())
    for ii in order_models:
        xo = Xt[ii]; obs = ~np.isnan(xo); O = np.where(obs & col_ok)[0]
        if len(O) < MIN_OBS: continue
        T, cand = rs.draw_targets(O, np.random.default_rng(zlib.crc32(f'{sid}-t{ii}'.encode())))
        ks_i = [k for k in ks_ok if k <= len(cand) // 2]
        if not ks_i: continue
        kmax = max(ks_i)
        order = r5.greedy_A_multi(fa.Lam, fa.psi, kmax, cand)
        order_bag = r5.greedy_A_multi(Lb, pb, kmax, cand)
        order_pc = r5.greedy_A_multi(pcf.fa.Lam, pcf.fa.psi, kmax, cand)
        c = pcf.assign(obs)
        order_p3 = r5.greedy_A_multi(pc3.fa.Lam, pc3.fa.psi, kmax, cand); c3 = pc3.assign(obs)
        pr = rs.predict_all(xo, {k: order[:k] for k in ks_i}, T, fa, Zc, Xh)
        prb = {}
        for k in ks_i:
            S = order_bag[:k]
            prb[k] = dict(fa=fa.predict(xo[S], S, T)[0], ridge=sp.ridge_predict(Zc, Xh, S, xo[S], T))
        y = xo[T]
        def row(sel, inf, k, P, **kw):
            out.append(dict(model=int(ite[ii]), selector=sel, inference=inf, k=k, mse_std=float(((P - y) ** 2).mean()), n_obs=len(O), n_targets=len(T), cluster=c, split=sid, **kw))
        row('none', 'mean', 0, np.zeros(len(T)))
        for k in ks_i:
            d = pr[k]
            for m in rs.STACK: row('greedyA', m, k, d[m], fc=d['fc_fa'])
            row('greedyA', 'stack', k, rs.stack_pred(d, w[k]), fc=d['fc_fa'])
            row('greedyA', 'avg3', k, sum(d[m] for m in rs.STACK) / 3)
            row('greedyA', 'bestcv', k, d[best_member[k]])
            S = order[:k]
            row('greedyA', 'pcfa_gs', k, pcf.predict(xo[S], S, T, c)[0])
            for m in ('fa', 'ridge'): row('bagged', m, k, prb[k][m])
            S = order_pc[:k]
            row('pcsel', 'pcfa', k, pcf.predict(xo[S], S, T, c)[0], fc=float(pcf.fa.expected_sq_error(S, T) / len(T)))
            S = order_p3[:k]
            row('pcsel_K3', 'pcfa', k, pc3.predict(xo[S], S, T, c3)[0])
    df = pd.DataFrame(out)
    plug = {k: {'fa': float(df[(df.selector == 'greedyA') & (df.inference == 'fa') & (df.k == k)].fc.mean()),
                'pcfa': float(df[(df.selector == 'pcsel') & (df.k == k)].fc.mean())} for k in ks_ok}
    plug = {k: dict(v, stack=v['fa']) for k, v in plug.items()}
    cal = rs.calibrate_sparse(rec, ks_ok, plug, w, seed=int(rng.integers(1 << 30)))
    cal['split'] = sid; cal['rank'] = r; cal['n_clusters'] = Kc
    df.to_parquet(fn)
    cal.to_parquet(os.path.join(args.out, f'{sid}.cal.parquet'))
    json.dump(dict(split=sid, rank=r, ll=ll, n_clusters=Kc, ll_clusters=llK, M_hist=len(itr), n_test=int(df.model.nunique()), seconds=round(time.time() - t0)),
              open(os.path.join(args.out, f'{sid}.info.json'), 'w'), default=float)
    return sid, round(time.time() - t0, 1), len(df)


if __name__ == '__main__':
    J = list(jobs()); print('splits', len(J), flush=True)
    with Pool(args.procs) as p:
        for r_ in p.imap_unordered(work, J): print(r_, flush=True)
