"""Synthetic check of the error(k) law with known spectrum, noise and missingness.
usage: python -m src.synthetic OUT_DIR [--reps R]
For each spectrum (clean r equal factors; dominant + geometric tail) and noise level sigma^2:
 (a) known parameters: simulated error of the posterior-mean predictor for random S vs exact P_S average vs closed form
     sigma^2 (1 + d(k)/k) and the integer-rank form sigma^2 (1 + r/k); flat-prior OLS blow-up near k = r+1;
 (b) estimated parameters: FA fit on a sparse history (rank = true r or CV-chosen), predicted curve from the fit vs
     realised error on fresh rows, k*_eps predicted vs realised."""
import sys, os, json, argparse
import numpy as np, pandas as pd
from . import fa

KS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32, 40, 48, 64, 80, 100, 128, 160]


def spectrum(kind, r, s2):
    if kind == 'clean':
        g = np.full(r, (1 - s2) / r)
    else:  # dominant + geometric tail, total signal variance 1 - s2
        g = 0.5 ** np.arange(r) ; g = g / g.sum() * (1 - s2)
    return g


def gen_W(N, g, rng):
    return rng.standard_normal((N, len(g))) * np.sqrt(g)


def exact_E(W, psi, T, Cp, k, rng, n_draw=200):
    r = W.shape[1]; WT = W[T]; wbar = WT.mean(0)
    e, ea = [], []
    for _ in range(n_draw):
        S = rng.choice(Cp, k, replace=False)
        P = np.linalg.inv(np.eye(r) + (W[S] / psi[S, None]).T @ W[S])
        e.append(np.einsum('jr,rs,js->j', WT, P, WT).mean()); ea.append(wbar @ P @ wbar)
    return np.mean(e), np.mean(ea)


def d_of_k(g, s2, k):
    return (k * g / (s2 + k * g)).sum()


def kstar(ks, E, F, eps):
    for k, e in zip(ks, E):
        if e <= (1 + eps) * F: return k
    return np.nan


def sim_true(W, psi, T, Cp, k, n_new, rng, ols=False):
    """Simulated error of the posterior mean (true params) or of flat-prior OLS on S, random S per new row."""
    N, r = W.shape; nT = len(T); err, errA = 0.0, 0.0
    for _ in range(n_new):
        S = rng.choice(Cp, k, replace=False)
        u = rng.standard_normal(r); z = W @ u + np.sqrt(psi) * rng.standard_normal(N)
        if ols:
            uh = np.linalg.pinv(W[S] / np.sqrt(psi[S, None])) @ (z[S] / np.sqrt(psi[S]))
        else:
            A = np.eye(r) + (W[S] / psi[S, None]).T @ W[S]
            uh = np.linalg.solve(A, (W[S] / psi[S, None]).T @ z[S])
        e = W[T] @ uh - z[T]
        err += (e ** 2).mean(); errA += e.mean() ** 2
    return err / n_new, errA / n_new


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--reps', type=int, default=5)
    ap.add_argument('--n-new', type=int, default=600); a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    N, nT, M = 200, 40, 400
    recs = []; kst = []
    cfgs = [('clean', 2, 0.2), ('clean', 4, 0.2), ('clean', 8, 0.2), ('clean', 4, 0.5), ('clean', 1, 0.3), ('tail', 8, 0.2), ('tail', 16, 0.2), ('tail', 16, 0.5), ('tail', 16, 0.05)]
    for kind, r, s2 in cfgs:
        g = spectrum(kind, r, s2)
        for rep in range(a.reps):
            rng = np.random.default_rng(100 * rep + r)
            W = gen_W(N, g, rng); psi = np.full(N, s2)
            T = np.sort(rng.choice(N, nT, replace=False)); Cp = np.setdiff1d(np.arange(N), T)
            # history with missing cells (30% MCAR)
            U = rng.standard_normal((M, r)); Zfull = U @ W.T + np.sqrt(psi) * rng.standard_normal((M, N))
            mask = (rng.random((M, N)) > 0.3).astype(float)
            Zh = Zfull * mask
            Wcl = None
            rank_cv = r
            Wf, psif = fa.fit_fa(Zh, mask, r, n_iter=300, psi_min=1e-3, lam=1e-3)
            F = psi[T].mean(); Fagg = psi[T].sum() / nT ** 2
            Ef, Efa = [], []
            for k in KS:
                se, sea = exact_E(W, psi, T, Cp, k, rng)
                sim, simA = sim_true(W, psi, T, Cp, k, a.n_new, rng)
                ols, olsA = sim_true(W, psi, T, Cp, k, a.n_new, rng, ols=True) if k >= 1 else (np.nan, np.nan)
                # estimated-parameter: predictions from fitted model on fresh rows, truth from true model
                ef, efa = exact_E(Wf, psif, T, Cp, k, rng)  # predicted by the fitted model (history only)
                realised = 0.0; realA = 0.0
                for _ in range(a.n_new // 2):
                    S = rng.choice(Cp, k, replace=False)
                    u = rng.standard_normal(r); z = W @ u + np.sqrt(psi) * rng.standard_normal(N)
                    mu, _ = fa.predict_fa(Wf, psif, S, T, z[S][None])
                    e = mu[0] - z[T]; realised += (e ** 2).mean(); realA += e.mean() ** 2
                realised /= a.n_new // 2; realA /= a.n_new // 2
                dk = d_of_k(g, s2, k)
                gf = (Wf ** 2).mean(0); dkf = (k * gf / (psif.mean() + k * gf)).sum()
                recs.append(dict(kind=kind, r=r, s2=s2, rep=rep, k=k, F=F, Fagg=Fagg, sim=sim, simagg=simA, exact=F + (se - 0) if False else se + F,
                                 exactagg=sea + Fagg, closed=F * (1 + dk / k) if True else np.nan, closed_int=F * (1 + r / k),
                                 closedagg=Fagg + (np.mean(W[T], 0) ** 2 + g / nT).__mul__(s2 / (s2 + k * g)).sum(),
                                 closed_fit=psif[T].mean() * (1 + dkf / k), ols=ols, olsagg=olsA, pred_fit=ef + F, predagg_fit=efa + Fagg, real_fit=realised, realagg_fit=realA,
                                 floor_fit=psif[T].mean()))
    R = pd.DataFrame(recs); R.to_parquet(os.path.join(a.out, 'synthetic_law.parquet'))
    # k* table
    rows = []
    for (kind, r, s2, rep), d in R.groupby(['kind', 'r', 's2', 'rep']):
        d = d.sort_values('k')
        for eps in (0.05, 0.1, 0.2):
            rows.append(dict(kind=kind, r=r, s2=s2, rep=rep, eps=eps, k_sim=kstar(d.k, d.sim, d.F.iloc[0], eps), k_exact=kstar(d.k, d.exact, d.F.iloc[0], eps),
                             k_closed=kstar(d.k, d.closed, d.F.iloc[0], eps), k_closed_fit=kstar(d.k, d.closed_fit, d.F.iloc[0], eps), k_int=kstar(d.k, d.closed_int, d.F.iloc[0], eps),
                             k_pred_fit=kstar(d.k, d.pred_fit, d.F.iloc[0], eps), k_real_fit=kstar(d.k, d.real_fit, d.F.iloc[0], eps)))
    pd.DataFrame(rows).to_parquet(os.path.join(a.out, 'synthetic_kstar.parquet'))
    print(R.groupby(['kind', 'r', 's2', 'k'])[['sim', 'exact', 'closed', 'closed_int', 'ols', 'pred_fit', 'real_fit']].mean().round(3).head(40))


if __name__ == '__main__':
    main()
