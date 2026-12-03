"""Bootstrap intervals for linear-in-parameters regression estimators.
unit bootstrap  (Chin-style resampling of experimental units: rows (phi_i, y_i) resampled iid),
cluster bootstrap (blocks = graph clusters resampled with replacement).
Both are implemented as weighted least squares with multiplicity weights."""
import numpy as np


def boot_ci(X, y, c, weights, level=0.95):
    """X (n,k) features (unscaled), y (n,), c (k,) contrast mean(phi(1)-phi(0)), weights (n,B) multiplicities.
    Returns (lo, hi, se) of tau_b = c' beta_b, percentile interval."""
    n, k = X.shape
    mu = X.mean(0)
    sd = X.std(0)
    mu[0], sd[0] = 0.0, 1.0
    sd = np.where(sd < 1e-12, 1.0, sd)
    Xs = (X - mu) / sd
    cs = c / sd  # tau = c . beta_raw = sum_k c_k beta_s,k / sd_k  (intercept term cancels: c[0] = 0)
    XtX = np.einsum("nk,nl,nb->bkl", Xs, Xs, weights, optimize=True)
    Xty = np.einsum("nk,n,nb->bk", Xs, y, weights, optimize=True)
    beta = np.linalg.solve(XtX + 1e-9 * np.eye(k), Xty[..., None])[..., 0]
    tb = beta @ cs
    a = (1 - level) / 2
    lo, hi = np.quantile(tb, [a, 1 - a])
    return lo, hi, tb.std(ddof=1)


def unit_weights(n, B, rng):
    return rng.multinomial(n, np.full(n, 1.0 / n), size=B).T.astype(float)  # (n,B)


def cluster_weights(labels, B, rng):
    G = labels.max() + 1
    mult = rng.multinomial(G, np.full(G, 1.0 / G), size=B).T.astype(float)  # (G,B)
    return mult[labels]
