"""Forecast of error(k) on the dense MTEB block against the measured error (question 2 of paper-repo's request; H1).

Each held-out model i (all 95 models, one at a time) is folded in against a history of M other models:
M = 30 and 60 are random subsamples of the other 94 models; M = 94 is all of them. The full block has 95 models, so
the largest history that leaves a held-out row out is 94.

Per history (standardised on the history, as in the protocol):
- rank r = 5 (fixed, as in e1_grid.py; the PPCA BIC rank is logged as r_bic and saturates at the cap with M < N);
- noise variance sigma^2 = mean of the discarded eigenvalues of the history covariance (PPCA ML given r), factor
  variances ell_i = lambda_i - sigma^2 for i <= r; basis V = the top r eigenvectors;
- selectors on V: aopt (order_aopt, r), pivqr (pivoted QR on V^T), random.

Closed form for each selector and k (the one e1_grid.py tests, applied to the fitted history):
  forecast MSE = sigma^2 * (1 + mean_j v_j'(V_S'V_S)^+ v_j) + bias(k) + B(M), B(M) = basis_closed_form(sqrt(ell), N, M, sigma)
  (the 1 is the held-out observed score's own residual, which the observed-score metric counts; bias(k) is zero
  once k >= r, and is the unidentified part of the latent row when k < r, see unresolved_error).
Measured: least-squares fold-in on the k revealed tasks (lam = 1e-9, as in e1_grid), squared error on the unrevealed
observed scores of the held-out model.
Sanity floor: each task predicted from all other N-1 tasks by ridge (lam = 1, not tuned), on the same history.

H1 failure rule (Brief): the median relative RMSE gap over k in {1, 2, 3, 5, 8, 12, 20} exceeds 20%, or the forecast
falls below the lower limit of the sanity floor's bootstrap interval at some k. Gap = |forecast RMSE / measured RMSE - 1|.
Intervals: percentile bootstrap over held-out models (2000 draws, seed 12345).

Writes /hutian/work/results/forecast_dense.csv (one row per M, selector, k, and floor rows) and
forecast_dense_rank.csv (r per held-out model and M, for the BBP rank condition).
"""

import sys

import numpy as np
import pandas as pd
from scipy.linalg import qr

sys.path.insert(0, "/hutian/repo/src")
from common import load_block, order_aopt  # noqa: E402
from e1_grid import basis_closed_form  # noqa: E402

RES = "/hutian/work/results"
HISTORY = (30, 60, 94)
K_H1 = (1, 2, 3, 5, 8, 12, 20)
SELECTORS = ("aopt", "pivqr", "random")
R = 5  # basis rank, as in e1_grid.py and the selectors' default
R_MAX = 20
B = 2000
GAP_TOL = 0.20


def choose_rank(lam, M, N):
    """PPCA likelihood with BIC: returns (r, sigma^2). lam: eigenvalues of the history covariance, descending."""
    lam = np.maximum(lam, 1e-12)
    best = (np.inf, 1, lam[1:].mean())
    for r in range(1, min(M - 2, R_MAX) + 1):
        sig2 = max(lam[r:].mean(), 1e-8)
        ll = -0.5 * M * (N * np.log(2 * np.pi) + np.sum(np.log(lam[:r])) + (N - r) * np.log(sig2) + N)
        p = N * r - r * (r - 1) / 2 + 1
        bic = -2 * ll + p * np.log(M)
        if bic < best[0]:
            best = (bic, r, sig2)
    return best[1], best[2]


def fit_history(Yh):
    """Standardised history, its basis of rank R (fixed), PPCA noise variance and factor variances.

    The BIC rank (choose_rank) is returned as a diagnostic only: with M < N the PPCA likelihood has no interior maximum
    in r (the noise variance is fitted to the zero eigenvalues), so the rank is fixed at R.
    """
    mu = Yh.mean(axis=0)
    sd = Yh.std(axis=0, ddof=1)
    sd = np.where(sd > 0, sd, 1.0)
    Z = (Yh - mu) / sd
    M, N = Z.shape
    lam_all, vecs = np.linalg.eigh(Z.T @ Z / M)
    order = np.argsort(lam_all)[::-1]
    lam, vecs = lam_all[order], vecs[:, order]
    r_bic, _ = choose_rank(lam, M, N)
    r = R
    sig2 = max(lam[r:].mean(), 1e-8)
    V = vecs[:, :r]
    ell = np.maximum(lam[:r] - sig2, 1e-12)
    return Z, mu, sd, V, r, sig2, ell, r_bic


def unresolved_error(V, S, sig2, ell):
    """Fold-in error on the unrevealed tasks for least squares (lam -> 0), when k can be below the rank r.

    Latent c ~ N(0, diag(ell)) on the basis V, noise sig2 on the revealed cells. With G = V_S'V_S and P = G^+ G
    (projector on the revealed directions), the mean over unrevealed j of
      variance: sig2 * v_j' G^+ v_j, bias: v_j' (I - P) diag(ell) (I - P) v_j.
    The bias is zero once k spans the r directions (P = I), where this is the leverage formula of theory_check.
    """
    VS = V[S]
    G = VS.T @ VS
    Gp = np.linalg.pinv(G)
    I_P = np.eye(V.shape[1]) - Gp @ G
    mask = np.ones(V.shape[0], bool)
    mask[S] = False
    Vu = V[mask]
    var = sig2 * np.einsum("jr,rs,js->j", Vu, Gp, Vu).mean()
    bias = np.einsum("jr,rs,st,tu,ju->j", Vu, I_P, np.diag(ell), I_P.T, Vu).mean()
    return var + bias


def fold_in(V, S, z):
    VS = V[S]
    c = np.linalg.solve(VS.T @ VS + 1e-9 * np.eye(V.shape[1]), VS.T @ z[S])
    return V @ c


def floor_mse(Z, z):
    """Each task predicted from all other tasks by ridge (lam = 1), squared error on the held-out row."""
    N = Z.shape[1]
    err = np.zeros(N)
    for j in range(N):
        S = np.delete(np.arange(N), j)
        X = Z[:, S]
        w = np.linalg.solve(X.T @ X + np.eye(N - 1), X.T @ Z[:, j])
        err[j] = (z[S] @ w - z[j]) ** 2
    return err.mean()


def boot_idx(n):
    rng = np.random.default_rng(12345)
    return rng.integers(0, n, size=(B, n))


def run():
    block, _ = load_block(min_models=100)
    Y = block.values
    models = block.index.values
    n_models, N = Y.shape
    rows, rank_rows = [], []
    for M in HISTORY:
        mse = {s: {k: np.zeros(n_models) for k in K_H1} for s in SELECTORS}
        fc = {s: {k: np.zeros(n_models) for k in K_H1} for s in SELECTORS}
        fl = np.zeros(n_models)
        for i in range(n_models):
            others = np.delete(np.arange(n_models), i)
            pick_rng = np.random.default_rng([i, M])
            hist = others if M == n_models - 1 else pick_rng.choice(others, M, replace=False)
            Z, mu, sd, V, r, sig2, ell, r_bic = fit_history(Y[hist])
            z = (Y[i] - mu) / sd
            B_M = basis_closed_form(np.sqrt(ell), N, M, np.sqrt(sig2))
            rank_rows.append((M, models[i], r, r_bic, sig2))
            orders = {
                "aopt": order_aopt(Z, r=r)[:max(K_H1)],
                "pivqr": qr(V.T, pivoting=True)[2][:max(K_H1)],
                "random": np.random.default_rng([i, M, 9]).permutation(N)[:max(K_H1)],
            }
            fl[i] = floor_mse(Z, z)
            for s in SELECTORS:
                for k in K_H1:
                    S = orders[s][:k]
                    pred = fold_in(V, S, z)
                    mask = np.ones(N, bool)
                    mask[S] = False
                    mse[s][k][i] = np.mean((pred[mask] - z[mask]) ** 2)
                    fc[s][k][i] = unresolved_error(V, S, sig2, ell) + sig2 + B_M
            print(f"M={M} held-out {i + 1}/{n_models} r={r}", flush=True)
        idx = boot_idx(n_models)
        floor_rmse = np.sqrt(fl.mean())
        floor_boot = np.sqrt(fl[idx].mean(axis=1))
        floor_lo = np.percentile(floor_boot, 2.5)
        rows.append((M, "floor_ridge_all_others", 0, floor_rmse, floor_lo, np.percentile(floor_boot, 97.5),
                     np.nan, np.nan, np.nan, np.nan, np.nan, np.nan))
        for s in SELECTORS:
            gaps = []
            for k in K_H1:
                m_rmse = np.sqrt(mse[s][k].mean())
                m_boot = np.sqrt(mse[s][k][idx].mean(axis=1))
                f_rmse = np.sqrt(fc[s][k].mean())
                f_boot = np.sqrt(fc[s][k][idx].mean(axis=1))
                gap = abs(f_rmse / m_rmse - 1)
                gaps.append(gap)
                rows.append((M, s, k, m_rmse, np.percentile(m_boot, 2.5), np.percentile(m_boot, 97.5), f_rmse,
                             np.percentile(f_boot, 2.5), np.percentile(f_boot, 97.5), gap, np.nan, np.nan))
            med_gap = float(np.median(gaps))
            below = [k for k in K_H1 if np.sqrt(fc[s][k].mean()) < floor_lo]
            rows.append((M, s, "median_gap", np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, med_gap, len(below),
                         float(len(below) > 0)))
            print(f"M={M} {s}: median gap {med_gap:.3f}, below floor CI at k {below}", flush=True)
    cols = ["M", "selector", "k", "measured_rmse", "measured_ci_lo", "measured_ci_hi", "forecast_rmse",
            "forecast_ci_lo", "forecast_ci_hi", "rel_gap", "n_below_floor", "below_floor"]
    df = pd.DataFrame(rows, columns=cols)
    df.to_csv(f"{RES}/forecast_dense.csv", index=False)
    pd.DataFrame(rank_rows, columns=["M", "held_out", "r", "r_bic", "sigma2"]).to_csv(f"{RES}/forecast_dense_rank.csv",
                                                                             index=False)
    print(df.round(4).to_string(index=False))


if __name__ == "__main__":
    run()
