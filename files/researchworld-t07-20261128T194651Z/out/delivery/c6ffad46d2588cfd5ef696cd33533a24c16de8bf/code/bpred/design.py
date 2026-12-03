"""Sampling designs for phase 2 and the design-based variance estimator."""
import numpy as np


def inclusion_probs(w, n, floor_alpha=0.0):
    """pi_i = n*((1-a) w_i/sum w + a/len(w)), items that would exceed 1 are taken with certainty
    and the rest rescaled; sum(pi) = n exactly."""
    w = np.asarray(w, np.float64) + 1e-12
    p = (1 - floor_alpha) * w / w.sum() + floor_alpha / len(w)
    fixed = np.zeros(len(p), bool)
    pi = np.empty(len(p))
    for _ in range(200):
        free = ~fixed
        pi[free] = (n - fixed.sum()) * p[free] / p[free].sum()
        over = free & (pi > 1.0)
        if not over.any():
            break
        fixed |= over
        pi[fixed] = 1.0
    pi[fixed] = 1.0
    return pi


def systematic_pps(pi, rng, perm=None, u=None):
    """Randomised (random-order) systematic sampling: fixed size round(sum pi), exact inclusion probs pi.
    perm / u (the random order and the random start in [0,1)) can be given, for exact enumeration in the tests."""
    n = int(round(pi.sum()))
    perm = rng.permutation(len(pi)) if perm is None else perm
    cs = np.cumsum(pi[perm])
    pts = (rng.random() if u is None else u) + np.arange(n)
    idx = np.searchsorted(cs, pts, side="right")
    idx = np.minimum(idx, len(pi) - 1)
    return perm[idx]


def srs(N, n, rng):
    return rng.choice(N, n, replace=False)


def hajek_var_total(e, pi):
    """Hajek (1964) variance estimator of the HT total of e over a fixed-size sample (high-entropy design)."""
    n = len(e)
    z = e / pi
    c = (1 - pi) * n / (n - 1)
    if c.sum() <= 0:
        return 0.0
    zb = (c * z).sum() / c.sum()
    return float((c * (z - zb) ** 2).sum())
