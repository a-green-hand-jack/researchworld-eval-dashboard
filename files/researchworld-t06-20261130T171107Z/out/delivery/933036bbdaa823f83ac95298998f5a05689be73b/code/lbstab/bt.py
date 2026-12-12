"""Bradley-Terry GLM on count cells.

logit P(y=1 | cell c) = X[c] @ beta, beta = (theta_1..theta_m [, h]).  Outcomes y in {0, 1/2, 1}
(ties = half-win).  The likelihood depends on the data only through counts[c, k], k = 0,1,2 for
y = 0, 1/2, 1.  A small ridge (LAM) on theta identifies the mean; the home term h is unpenalised.
"""
import numpy as np
from scipy.special import expit, log_expit

LAM = 1e-3
YV = np.array([0.0, 0.5, 1.0])


class Design:
    """Cell design matrix X (C, p); the first m columns are items."""

    def __init__(self, X, m, items):
        self.X = np.asarray(X, float)
        self.m = m
        self.p = self.X.shape[1]
        self.items = list(items)
        self.lam = np.zeros(self.p)
        self.lam[:m] = LAM


def score_total(counts):
    return counts @ YV, counts.sum(1)


def loglik(d, beta, S, N):
    eta = d.X @ beta
    return float(np.sum(S * log_expit(eta) + (N - S) * log_expit(-eta)) - 0.5 * np.sum(d.lam * beta ** 2))


def fit(d, counts, beta0=None, tol=1e-9, maxit=60):
    """Return (beta, H) with H the Hessian of the penalised negative loglik."""
    S, N = score_total(counts)
    b = np.zeros(d.p) if beta0 is None else beta0.copy()
    X = d.X
    f = loglik(d, b, S, N)
    for _ in range(maxit):
        s = expit(X @ b)
        g = X.T @ (S - N * s) - d.lam * b
        H = (X.T * (N * s * (1 - s))) @ X + np.diag(d.lam)
        step = np.linalg.solve(H, g)
        t = 1.0
        while True:
            f2 = loglik(d, b + t * step, S, N)
            if f2 >= f - 1e-12 or t < 1e-6:
                break
            t *= 0.5
        b = b + t * step
        f = f2
        if np.max(np.abs(t * step)) < tol:
            break
    s = expit(X @ b)
    H = (X.T * (N * s * (1 - s))) @ X + np.diag(d.lam)
    return b, H


def contrast(d, t, c):
    v = np.zeros(d.p)
    v[t] = 1.0
    v[c] = -1.0
    return v


def delta_info(d, beta, H, t, c):
    """Delta = theta_t - theta_c, model-based variance of Delta, information I = 1/Var, z = Delta*sqrt(I)."""
    v = contrast(d, t, c)
    var = float(v @ np.linalg.solve(H, v))
    delta = float(beta[t] - beta[c])
    return delta, var, 1.0 / var, delta / np.sqrt(var)
