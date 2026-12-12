"""Statistics used by the analysis: right-censored log-normal (Tobit) regression with group-specific scale,
cluster/seed bootstrap, TOST-style equivalence check on a slope."""
import os
import numpy as np
from scipy import optimize, stats


SIGMA_FLOOR = float(os.environ.get('GROK_SIGMA_FLOOR', '0.05'))   # added to the scale of every cell when scales are cell-specific (ln units): ~ the sd of the 20-step grid's rounding of ln t at t = 100 steps; 0 = the unbounded estimator, which degenerates when a cell's runs all share one grid value (design.md, departure 8)


def tobit_fit(X, y, cens, Z=None, cov=True):
    """y = log time (observed) or log lower bound (cens=True, right-censored).  Model y* ~ N(X b, exp(Z g)^2).
    Returns dict(b, g, cov_b (observed-information, unless cov=False), loglik)."""
    X = np.asarray(X, float); y = np.asarray(y, float); cens = np.asarray(cens, bool)
    Z = np.ones((len(y), 1)) if Z is None else np.asarray(Z, float)
    kb, kg = X.shape[1], Z.shape[1]
    floor = SIGMA_FLOOR if kg > 1 else 0.0     # only with cell-specific scales, where one cell of identical runs would otherwise get unbounded weight

    def nll(th):
        b, g = th[:kb], th[kb:]
        mu = X @ b; sg = np.exp(Z @ g) + floor
        z = (y - mu) / sg
        ll = np.where(cens, stats.norm.logsf(z), stats.norm.logpdf(z) - np.log(sg))
        return -ll.sum()

    b0 = np.linalg.lstsq(X, y, rcond=None)[0]
    th0 = np.concatenate([b0, np.full(kg, np.log(max(np.std(y - X @ b0), 0.05)) if kg == 1 else 0.0)])
    if kg > 1:
        th0[kb] = np.log(max(np.std(y - X @ b0), 0.05))
    r = optimize.minimize(nll, th0, method='BFGS')
    n = len(r.x)
    if not cov:
        return dict(b=r.x[:kb], g=r.x[kb:], loglik=-r.fun, nparams=n, ok=r.success)
    H = np.zeros((n, n)); h = 1e-4
    for i in range(n):
        for j in range(i, n):
            ei = np.eye(n)[i] * h; ej = np.eye(n)[j] * h
            H[i, j] = H[j, i] = (nll(r.x + ei + ej) - nll(r.x + ei - ej) - nll(r.x - ei + ej) + nll(r.x - ei - ej)) / (4 * h * h)
    cov = np.linalg.pinv(H)
    return dict(b=r.x[:kb], g=r.x[kb:], cov=cov, cov_b=cov[:kb, :kb], loglik=-r.fun, nparams=n, ok=r.success)


def cluster_boot(df, keys, fn, n_boot=500, seed=0):
    """resample seeds within each cell (keys = cell columns), apply fn(df_boot) -> array; return percentile CI (2.5,97.5)."""
    rng = np.random.default_rng(seed)
    groups = [g for _, g in df.groupby(keys)]
    out = []
    for _ in range(n_boot):
        parts = [g.iloc[rng.integers(0, len(g), len(g))] for g in groups]
        import pandas as pd
        out.append(fn(pd.concat(parts)))
    out = np.array(out, float)
    return np.nanpercentile(out, [2.5, 97.5], axis=0)


def tost_slope(est, se, delta, level=0.90):
    """equivalence: CI of level `level` of the effect lies inside (-delta, delta)."""
    z = stats.norm.ppf(0.5 + level / 2)
    lo, hi = est - z * se, est + z * se
    return dict(est=est, lo=lo, hi=hi, equivalent=(lo > -delta) and (hi < delta), refuted=(lo > delta) or (hi < -delta))
