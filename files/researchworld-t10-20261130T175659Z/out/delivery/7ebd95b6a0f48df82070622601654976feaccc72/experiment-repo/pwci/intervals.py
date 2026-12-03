"""Interval constructions for theta = mean(y-c) + mean(u). All return (lo, hi)."""
import numpy as np
from scipy import stats
from .estimators import point_and_se


def wald(y, c, u, alpha=0.05, t=False, ddof=1):
    th, se = point_and_se(y, c, u, ddof)
    q = stats.t.ppf(1 - alpha / 2, len(y) - 1) if t else stats.norm.ppf(1 - alpha / 2)
    return th - q * se, th + q * se


def boot_t(y, c, u, alpha=0.05, B=400, rng=None):
    """Studentised bootstrap: labeled and unlabeled parts resampled independently, offsets held fixed."""
    rng = rng or np.random.default_rng(0)
    n, N = len(y), len(u)
    th, se = point_and_se(y, c, u)
    r = y - c
    il = rng.integers(0, n, size=(B, n))
    rb = r[il]
    thb = rb.mean(1)
    vb = rb.var(1, ddof=1) / n
    if N > 1:
        iu = rng.integers(0, N, size=(B, N))
        ub = u[iu]
        thb = thb + ub.mean(1)
        vb = vb + ub.var(1, ddof=1) / N
    sb = np.sqrt(np.maximum(vb, 1e-300))
    tb = (thb - th) / sb
    lo_q, hi_q = np.quantile(tb, [alpha / 2, 1 - alpha / 2])
    return th - hi_q * se, th - lo_q * se


def wilson(y, c, u, alpha=0.05, clip=True):
    """Score-type (Wilson) interval for binary Y: Var(Y)=theta(1-theta) is evaluated at the candidate theta.

    Solves (th_hat-theta)^2 <= z^2 [ (theta(1-theta) - 2 Cov(Y,c) + Var(c))/n + Var(u)/N ].
    With c=0, N=0 this is the classical Wilson interval."""
    n, N = len(y), len(u)
    z = stats.norm.ppf(1 - alpha / 2)
    th, _ = point_and_se(y, c, u)
    cc = np.cov(y, c)[0, 1] if np.any(c != 0) else 0.0
    vc = c.var(ddof=1) if np.any(c != 0) else 0.0
    W = u.var(ddof=1) / N if N > 1 else 0.0
    K = vc - 2 * cc
    z2 = z * z
    A = 1 + z2 / n
    B_ = -(2 * th + z2 / n)
    C = th * th - z2 * (K / n + W)
    disc = B_ * B_ - 4 * A * C
    if disc < 0:  # no real root: fall back to Wald
        return wald(y, c, u, alpha)
    s = np.sqrt(disc)
    lo, hi = (-B_ - s) / (2 * A), (-B_ + s) / (2 * A)
    return (max(lo, 0.0), min(hi, 1.0)) if clip else (lo, hi)
