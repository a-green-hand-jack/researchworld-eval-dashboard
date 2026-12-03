"""Where does the forecast optimism come from? (idea-repo#5 item 3)
Forecast of error(k) for the greedyAcomp set: (naive) fitted (Lam, psi); (fm) finite-M corrected; and the same with psi replaced by a history-only
leave-one-model-out calibrated residual variance psi_cv (5-fold over history models: fit FA at the fold's rank on the training models; for each held-out
history model and benchmark j predict x_j from all OTHER benchmarks; psi_cv_j = mean squared residual - posterior term l_j' P_{-j} l_j, floored at psi_j).
Synthetic (known truth): also hybrids (Lam_hat, psi_true) and (Lam_true, psi_hat) to split the gap into noise- and loading-error parts.
python3 -I exp/e_psi_calib.py real A1 | real A2 | synth  -> results/psi_calib/*.csv"""
import sys, os, glob, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
import fa as FA, bselect as SEL, theory as TH
from settings import mteb_setting, llm_setting

KS = [1, 2, 3, 5, 8, 12, 20]
os.makedirs('results/psi_calib', exist_ok=True)


def psi_cv(Xs, r, nfold=5, seed=0):
    """history-only out-of-sample unique variance (dense Xs, standardised)."""
    M, N = Xs.shape; ones = np.ones_like(Xs, bool)
    perm = np.random.default_rng(seed).permutation(M); folds = np.array_split(perm, nfold)
    se = np.zeros(N); cnt = 0; post = np.zeros(N)
    for f in folds:
        tr = np.setdiff1d(np.arange(M), f)
        p = FA.fit_fa(Xs[tr], ones[tr], r, seed=seed)
        Lam, psi, mu = p['Lam'], p['psi'], p['mu']
        for j in range(N):
            S = np.delete(np.arange(N), j)
            G, P = FA.gain_matrix(Lam, psi, S)
            z = (Xs[np.ix_(f, S)] - mu[S]) @ G.T
            e = Xs[f, j] - (mu[j] + z @ Lam[j])
            se[j] += (e ** 2).sum(); post[j] += len(f) * float(Lam[j] @ P @ Lam[j])
        cnt += len(f)
    return np.maximum(se / cnt - post / cnt, 0.01)


def gaps(meas, fc):
    return (np.sqrt(fc) - np.sqrt(meas)) / np.sqrt(meas)


if sys.argv[1] == 'real':
    name = sys.argv[2]; d = f'results/{name}'
    s = mteb_setting(name) if name in ('A1', 'A2') else llm_setting(name)
    X, obs = s['X'], s['obs']; M0, N0 = X.shape
    h1 = pd.read_csv(f'{d}/h1.csv'); rows = []
    for (rep, fold), g in h1.groupby(['rep', 'fold']):
        z = np.load(f'{d}/fit_rep{rep}_fold{fold}.npz'); Lam, psi, cols, te = z['Lam'], z['psi'], z['cols'], z['te']
        tr = np.setdiff1d(np.arange(M0), te); Xh = X[np.ix_(tr, cols)]
        m = Xh.mean(0); sd = Xh.std(0, ddof=1); Xs = (Xh - m) / sd
        pc = psi_cv(Xs, Lam.shape[1], seed=rep * 10 + fold); par = dict(Lam=Lam, psi=psi)
        order = SEL.greedy_design(par, np.arange(len(psi)), max(KS), 'A_comp')
        for k in KS:
            if k not in set(g.k): continue
            S = order[:k]; meas = float(g[g.k == k].measured.iloc[0]); M = int(g.M.iloc[0])
            rows.append(dict(matrix=name, rep=rep, fold=fold, k=k, M=M, measured=meas,
                             naive=TH.bayes_error(Lam, psi, S), naive_psicv=TH.bayes_error(Lam, pc, S),
                             fm=TH.forecast_finite_m(Lam, psi, M, S), fm_psicv=TH.forecast_finite_m(Lam, pc, M, S),
                             psi_mean=float(psi.mean()), psicv_mean=float(pc.mean())))
    R = pd.DataFrame(rows); R.to_csv(f'results/psi_calib/real_{name}.csv', index=False)
    P = R.groupby('k')[['measured', 'naive', 'naive_psicv', 'fm', 'fm_psicv', 'psi_mean', 'psicv_mean']].mean()
    out = pd.DataFrame({c: gaps(P.measured, P[c]) for c in ('naive', 'naive_psicv', 'fm', 'fm_psicv')}); out['psi_mean'] = P.psi_mean; out['psicv_mean'] = P.psicv_mean
    print(name, 'signed relative RMSE gap (forecast - measured)/measured, pooled over reps/folds'); print(out.round(3).to_string())
else:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from e1_synth import make_truth, sample
    rows = []
    for kind in ('one', 'block', 'power'):
        for h in (0.3, 0.6, 0.85):
            for M in (30, 60, 125, 500):
                for rep in range(10):
                    rng = np.random.default_rng([77, rep, M, int(h * 100), sum(map(ord, kind))])
                    L, psi_t = make_truth(kind, h, rng); N = len(psi_t)
                    Xh = sample(L, psi_t, M, rng); Xt = sample(L, psi_t, 1500, rng)
                    mu = Xh.mean(0); sd = Xh.std(0, ddof=1); Xs = (Xh - mu) / sd; Xts = (Xt - mu) / sd
                    ones = np.ones_like(Xs, bool)
                    r, _ = FA.cv_select_rank(Xs, ones, [0, 1, 2, 3, 4, 6, 8, 12], seed=rep); par = FA.fit_fa(Xs, ones, r, seed=rep)
                    Lt, pt = L / sd[:, None], psi_t / sd ** 2
                    pc = psi_cv(Xs, r, seed=rep) if r > 0 else par['psi']
                    order = SEL.greedy_design(par, range(N), max(KS), 'A_comp') if r > 0 else np.arange(max(KS))
                    for k in KS:
                        S = order[:k]; T = np.setdiff1d(np.arange(N), S)
                        pred = FA.predict_fa(par, S, Xts[:, S]); meas = float(((pred[:, T] - Xts[:, T]) ** 2).mean())
                        rows.append(dict(kind=kind, h=h, M=M, rep=rep, k=k, r=r, r_true=L.shape[1], measured=meas,
                                         naive=TH.bayes_error(par['Lam'], par['psi'], S) if r > 0 else float(par['psi'][T].mean()),
                                         naive_psicv=TH.bayes_error(par['Lam'], pc, S) if r > 0 else float(pc[T].mean()),
                                         hyb_psi_true=TH.bayes_error(par['Lam'], pt, S) if r > 0 else float(pt[T].mean()),
                                         hyb_lam_true=TH.bayes_error(Lt, par['psi'], S),
                                         oracle=TH.bayes_error(Lt, pt, S),
                                         fm=TH.forecast_finite_m(par['Lam'], par['psi'], M, S), fm_psicv=TH.forecast_finite_m(par['Lam'], pc, M, S),
                                         psi_ratio=float(par['psi'].mean() / pt.mean()), psicv_ratio=float(pc.mean() / pt.mean())))
        print(kind, len(rows), flush=True)
    R = pd.DataFrame(rows); R.to_csv('results/psi_calib/synth.csv', index=False)
    G = R.groupby(['M', 'k'])[['measured', 'naive', 'naive_psicv', 'hyb_psi_true', 'hyb_lam_true', 'oracle', 'fm', 'fm_psicv', 'psi_ratio', 'psicv_ratio']].mean()
    out = pd.DataFrame({c: gaps(G.measured, G[c]) for c in ('naive', 'naive_psicv', 'hyb_psi_true', 'hyb_lam_true', 'oracle', 'fm', 'fm_psicv')})
    out['psi_ratio'] = G.psi_ratio; out['psicv_ratio'] = G.psicv_ratio
    pd.set_option('display.width', 220); print(out.round(3).to_string())
