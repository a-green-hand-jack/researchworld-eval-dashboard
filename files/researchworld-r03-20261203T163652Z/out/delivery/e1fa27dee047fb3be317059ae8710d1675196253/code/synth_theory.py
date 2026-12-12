"""Synthetic low-rank factor-model matrices: check the theory of the k-curve (Props. 1-3 of the paper; adaptivity, Prop. 2, is checked by synth_adaptive.py).

usage: synth_theory.py OUT_CSV [--trials 20] [--seed 0]
Data model: x = W z + eps, z ~ N(0, I_r), eps_j ~ N(0, psi_j); W has i.i.d. N(0, s_a * psi) entries in factor a
(`snr` = s_a, the per-benchmark SNR of factor a), N benchmarks; `het` scales loadings by a log-normal factor
(heterogeneous benchmark informativeness).
For each configuration (M history rows, r, snr, het) and trial: draw the history, fit FA with the true rank by EM,
and evaluate on 2000 fresh models, for every k, the predictors of a *new* model on the benchmarks outside S:
  random S      : measured MSE vs. closed-form prediction psi_bar + E_S[excess(W, psi, S)]  (true parameters)
                  and vs. the asymptotic formula psi_bar * (1 + sum_a s_a/(1 + k s_a))   (homogeneous case)
  fa_opt S      : S chosen by the Bayesian V-optimal greedy on the *fitted* parameters
  oracle-design : greedy on the *true* parameters (best attainable design)
Everything is in the same units (the scale of x; psi_bar = mean noise variance).
"""
import argparse, os, sys, itertools
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from lib import fa as FA, selectors as SEL

ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("--trials", type=int, default=20); ap.add_argument("--seed", type=int, default=0)
a = ap.parse_args()
rng = np.random.default_rng(a.seed)
N = 40; NTEST = 2000
KS = [1, 2, 3, 4, 6, 8, 12, 16, 24, 32]


def make_world(r, snr, het, rng):
    psi = rng.uniform(0.5, 1.5, N)
    scale = np.exp(het * rng.normal(size=N)) if het > 0 else np.ones(N)
    W = rng.normal(size=(N, r)) * np.sqrt(snr * psi)[:, None] * scale[:, None]
    return W, psi


def draw(W, psi, n, rng):
    return rng.normal(size=(n, W.shape[1])) @ W.T + rng.normal(size=(n, W.shape[0])) * np.sqrt(psi)


def bayes_mse(W, psi, S, mu=None):
    """True-parameter expected MSE per target (averaged over the non-selected targets): psi_bar_T + excess."""
    T = np.setdiff1d(np.arange(N), S)
    return float(psi[T].mean() + SEL.design_value(dict(W=W, psi=psi), S, T))


def measured_mse(fa, S, X):
    T = np.setdiff1d(np.arange(N), S)
    P = FA.predict(fa, S, X[:, S])
    return float(((P - X)[:, T] ** 2).mean())


rows = []
configs = [dict(M=M, r=r, snr=snr, het=het) for M, r, snr, het in itertools.product([30, 60, 120, 500, 2000], [1, 3, 5], [0.3, 1.0], [0.0])]
configs += [dict(M=120, r=r, snr=snr, het=0.7) for r, snr in itertools.product([1, 3, 5], [0.3, 1.0])]
for ci, cfg in enumerate(configs):
    for tr in range(a.trials):
        W, psi = make_world(cfg["r"], cfg["snr"], cfg["het"], rng)
        Xh = draw(W, psi, cfg["M"], rng); Xt = draw(W, psi, NTEST, rng)
        fa = FA.fa_em(Xh - Xh.mean(0), cfg["r"], n_iter=300, psi_floor=1e-3)
        Xt = Xt - Xh.mean(0)
        fa_true = dict(W=W, psi=psi, mu=np.zeros(N))
        S_opt = SEL.greedy_fa_opt(fa, max(KS)); S_true = SEL.greedy_fa_opt(fa_true, max(KS))
        full_true = float(psi.mean())
        s_a = (W ** 2).mean(0) / psi.mean()                         # per-factor SNR realised
        for k in KS:
            rr = [rng.permutation(N)[:k] for _ in range(30)]
            th = np.mean([bayes_mse(W, psi, S) for S in rr])
            asym = float(psi.mean() * (1 + np.sum(s_a / (1 + k * s_a))))
            meas = np.mean([measured_mse(fa, S, Xt) for S in rr])
            meas_true = np.mean([measured_mse(fa_true, S, Xt) for S in rr])
            rows.append(dict(**cfg, trial=tr, k=k, sel="random", measured=meas, measured_trueparams=meas_true, theory=th, asym=asym, floor=full_true))
            rows.append(dict(**cfg, trial=tr, k=k, sel="fa_opt", measured=measured_mse(fa, S_opt[:k], Xt), theory=bayes_mse(W, psi, S_opt[:k]), floor=full_true))
            rows.append(dict(**cfg, trial=tr, k=k, sel="true_opt", measured=measured_mse(fa_true, S_true[:k], Xt), theory=bayes_mse(W, psi, S_true[:k]), floor=full_true))
    print(ci + 1, len(configs), cfg, flush=True)
pd.DataFrame(rows).to_csv(a.out, index=False)
