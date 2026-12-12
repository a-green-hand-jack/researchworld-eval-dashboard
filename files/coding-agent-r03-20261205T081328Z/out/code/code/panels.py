"""History-only covariance estimation, panel construction and cold-row prediction."""
from __future__ import annotations

from itertools import combinations

import numpy as np
from scipy.linalg import cho_factor, cho_solve


def covariance(x, guard=20.):
    """Pairwise complete Pearson, support shrinkage, then positive-definite repair."""
    mask = np.isfinite(x).astype(float)
    count = mask.sum(axis=0)
    mu = np.divide(np.nansum(x, axis=0), count, out=np.full(x.shape[1], .5), where=count > 0)
    z = np.where(mask > 0, x - mu, 0.)
    sd = np.maximum(.005, np.sqrt((z * z).sum(axis=0) / np.maximum(count, 1)))
    # overlap-specific means, scale, and cross products
    n = mask.T @ mask
    sm = z.T @ mask
    c = z.T @ z - sm * sm.T / np.maximum(n, 1.)
    ss = (z * z).T @ mask - sm * sm / np.maximum(n, 1.)
    denom = np.sqrt(np.maximum(ss, 0.) * np.maximum(ss.T, 0.))
    r = np.divide(c, denom, out=np.zeros_like(c), where=(n >= 3) & (denom > 1e-12))
    r = .98 * np.clip(r, -1., 1.) * n / np.maximum(n + guard, 1.)
    np.fill_diagonal(r, 1.)
    e, v = np.linalg.eigh(r)
    r = (v * np.maximum(e, .02)) @ v.T
    d = np.sqrt(np.diag(r))
    cov = r / (d[:, None] * d[None, :]) * (sd[:, None] * sd[None, :])
    return mu, cov, count, n


def onefactor(cov):
    sd = np.sqrt(cov.diagonal())
    r = cov / (sd[:, None] * sd[None, :])
    e, v = np.linalg.eigh(r)
    l = (np.sqrt(e[-1]) * v[:, -1]) * sd
    f = np.outer(l, l)
    f.flat[::len(f)+1] += np.maximum(.02 * sd**2, sd**2 - l**2)
    return f


def greedy(cov, candidates, targets, k, rule):
    """Sorted, deterministic ties. Trace targets can include all queried coordinates."""
    c = cov.copy()
    result = []
    avail = np.array(sorted(candidates))
    targets = np.asarray(targets, dtype=int)
    for _ in range(k):
        var = c.diagonal()[avail]
        if rule == 'trace':
            gain = (c[np.ix_(targets, avail)]**2).sum(axis=0) / var
        elif rule == 'entropy':
            gain = var  # identical ordering to conditional log variance
        else:
            raise ValueError(rule)
        loc = np.argmax(gain)
        j = int(avail[loc])
        result.append(j)
        col = c[:, j].copy()
        c -= np.outer(col, col) / c[j, j]
        avail = np.delete(avail, loc)
    return tuple(result)


def conditional(cov, observed, targets):
    """Covariance-to-regression transform, also returning conditional variances."""
    target_vars = cov.diagonal()[targets].copy()
    if not len(observed):
        return np.zeros((0, len(targets))), target_vars
    cross = cov[np.ix_(observed, targets)]
    beta = cho_solve(cho_factor(cov[np.ix_(observed, observed)], check_finite=False), cross, check_finite=False)
    return beta, np.maximum(0., target_vars - (beta * cross).sum(axis=0))


def exact(cov, candidates, targets, k):
    """Minimize fitted trace by enumeration; used only on the six-task leaderboard."""
    return min(combinations(sorted(candidates), k), key=lambda s: conditional(cov, s, targets)[1].sum())


def row_metrics(x, mu, cov, panel, target, lower, use_mean=False):
    """A missing attempted score costs budget but is not conditioned on. Unknown targets stay unknown."""
    y = x[:, target]
    finite = np.isfinite(y)
    n = finite.sum(axis=1)
    mean = np.broadcast_to(mu[target], y.shape).copy()
    vars_ = np.zeros_like(mean)
    masks, ix = np.unique(np.isfinite(x[:, panel]), axis=0, return_inverse=True)
    for i, m in enumerate(masks):
        rows = np.flatnonzero(ix == i)
        observed = np.asarray(panel, dtype=int)[m]
        if use_mean:
            observed = observed[:0]
        beta, var = conditional(cov, observed, target)
        mean[rows] += (x[np.ix_(rows, observed)] - mu[observed]) @ beta
        vars_[rows] = var
    err = np.clip(mean, lower, 1.) - y
    den = np.where(n == 0, np.nan, n)
    return dict(mae=np.nansum(np.abs(err), axis=1)/den,
                mse=np.nansum(err**2, axis=1)/den,
                mse_raw=np.nansum((mean-y)**2, axis=1)/den,
                fitted_mse=np.sum(np.where(finite, vars_, 0), axis=1)/den,
                n_target=n,
                n_revealed=np.isfinite(x[:, panel]).sum(axis=1))


def folds(groups, rng, repeats=5):
    """Size-balanced group assignment, not using scores or missingness."""
    ids, rev, n = np.unique(groups, return_inverse=True, return_counts=True)
    order = np.lexsort((rng.random(len(ids)), -n))
    load = np.zeros(repeats, dtype=int)
    assignment = np.zeros(len(ids), dtype=int)
    for i in order:
        j = load.argmin()
        assignment[i] = j
        load[j] += n[i]
    return assignment[rev]
