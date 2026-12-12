"""Effective rank vs history size M (H1 rank clause, deliverable (6)): likelihood-selected rank r_hat(M) against the BBP prediction
rank_eff(M) = #{rho_i > sqrt(N/M)} on the real dense matrices.  Two counts of the signal strengths rho_i:
  mp    : sample-covariance eigenvalues above the finite-size Marchenko-Pastur/TW edge, noise level by the median (isotropic noise)
  white : eigenvalues of Psi^-1/2 S Psi^-1/2 above (1+sqrt(N/M))^2, Psi from the likelihood-rank FA fit (heterogeneous noise)
python scripts/22_rank_check.py OUT.csv [--data mteb_A|oll] [--reps 4]
"""
import os, sys, argparse
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
import data as dd, methods as mt
from fa import FA

ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--data', default='mteb_A'); ap.add_argument('--reps', type=int, default=4)
args = ap.parse_args()
D = dd.load_mteb('A') if args.data == 'mteb_A' else dd.load_oll()
X = D['X']; Mtot, N = X.shape
Ms = [30, 45, 60, 85] if args.data == 'mteb_A' else [60, 125, 250, 500, 1000]
rows = []
for rep in range(args.reps):
    rng = np.random.default_rng(300 + rep)
    perm = rng.permutation(Mtot)
    for M in Ms:
        if M > Mtot * 0.8 + 1: continue
        Xh = X[perm[:M]]
        mu, sd = Xh.mean(0), Xh.std(0) + 1e-9
        Z = (Xh - mu) / sd
        ranks = [q for q in (1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20) if q < M // 2 and q < N // 2]
        r, ll = mt.choose_rank_fa(Z, ranks, folds=5, seed=rep)
        fa = FA(r).fit(Z)
        n_mp, s2, edge = mt.mp_rank_eff(Z)
        c = N / M
        Zc = Z - Z.mean(0)
        Sw = (Zc / np.sqrt(fa.psi)).T @ (Zc / np.sqrt(fa.psi)) / M
        ev = np.sort(np.linalg.eigvalsh(Sw))[::-1]
        n_white = int((ev > (1 + np.sqrt(c)) ** 2).sum())
        # strengths rho_i from the BBP inversion of the sample eigenvalues above the edge
        top = ev[ev > (1 + np.sqrt(c)) ** 2]
        rho = ((top - 1 - c) + np.sqrt(np.clip((top - 1 - c) ** 2 - 4 * c, 0, None))) / 2
        rho_fit = np.sort(np.linalg.eigvalsh(fa.Lam.T @ (fa.Lam / fa.psi[:, None])))[::-1]      # eigenvalues of Lambda' Psi^-1 Lambda (whitened strengths of the fitted factors)
        rows.append(dict(matrix=args.data, rep=rep, n_fit_rho_above=int((rho_fit > np.sqrt(c)).sum()), rho_fit_min=float(rho_fit.min()), M=M, N=N, c=c, r_hat_likelihood=r, rank_eff_mp=n_mp, rank_eff_white=n_white,
                         threshold_sqrt_N_over_M=float(np.sqrt(c)), n_rho_above_threshold=int((rho > np.sqrt(c)).sum()),
                         rho_top=float(rho[0]) if len(rho) else np.nan, mean_psi=float(fa.psi.mean())))
        print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv(args.out, index=False)
