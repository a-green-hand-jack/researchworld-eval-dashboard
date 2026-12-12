"""Conditional predictive checks and a post-result bounded-block sensitivity."""
import math

import numpy as np
from scipy.optimize import brentq
from scipy.special import rel_entr


def poisson_binomial_pmf(probabilities):
    """PMF of a sum of independent, not necessarily identical, Bernoullis."""
    ps = np.asarray(probabilities, dtype=float)
    if ps.ndim != 1 or not np.isfinite(ps).all() or np.any((ps < 0) | (ps > 1)):
        raise ValueError('expected finite Bernoulli probabilities in [0,1]')
    pmf = np.zeros(len(ps) + 1)
    pmf[0] = 1.
    for j, p in enumerate(ps):
        # Do not subtract nearly equal CDF values in a rare tail.
        pmf[1:j+2] = (1-p)*pmf[1:j+2] + p*pmf[:j+1]
        pmf[0] *= 1-p
    total = math.fsum(pmf)
    if not math.isclose(total, 1., rel_tol=0., abs_tol=1e-12):
        raise ArithmeticError(f'conditional prediction PMF sums to {total}')
    return pmf / total


def conditional_event_counts(indicators, probabilities, alpha=.05):
    """Inclusive tails and equal-tail predictive count limits, not a parameter CI."""
    y, ps = np.asarray(indicators), np.asarray(probabilities, dtype=float)
    if y.ndim != 1 or not len(y) or y.shape != ps.shape or not np.isin(y, (0, 1)).all():
        raise ValueError('exactly one event indicator and prediction per independent block')
    if not 0 < alpha < 1:
        raise ValueError('alpha must lie strictly between 0 and 1')
    pmf = poisson_binomial_pmf(ps)
    n, hits = len(y), int(y.sum())
    predicted = math.fsum(ps)
    # Direct tail sums avoid subtraction from 1 at the boundaries.
    lo_tail = float(math.fsum(pmf[:hits+1]))
    hi_tail = float(math.fsum(pmf[hits:]))
    cdf = np.cumsum(pmf)
    cdf[-1] = 1.
    lo, hi = (int(np.searchsorted(cdf, q, side='left')) for q in (alpha/2, 1-alpha/2))
    return dict(observed=hits/n, predicted=predicted/n, lower=lo/n, upper=hi/n,
                observed_count=hits, predicted_count=predicted,
                predictive_count_lower=lo, predictive_count_upper=hi,
                predictive_level=1-alpha, tail_below_inclusive=lo_tail,
                tail_above_inclusive=hi_tail, equal_tail_p=min(1., 2*min(lo_tail, hi_tail)))


def bounded_mean_lower(values, alpha):
    """One-sided Chernoff/KL lower bound for an independent mean, values in [-1,1].

    For z=(1+d)/2, exp(t z) <= (1-z) + z exp(t) by convexity. Apply
    Chernoff to independent blocks and minimize over t >= 0 for the
    Bernoulli KL bound. Inverting at probability alpha controls the
    lower bound on the mean; no binomial observation model for z is used.
    """
    d = np.asarray(values, dtype=float)
    if d.ndim != 1 or not len(d) or not np.isfinite(d).all() or np.any((d < -1) | (d > 1)):
        raise ValueError('expected one finite paired difference in [-1,1] per independent block')
    if not 0 < alpha < 1:
        raise ValueError('alpha must lie strictly between 0 and 1')
    point = math.fsum(d)/len(d)
    z = (1.+point)/2
    if z == 0:
        return -1.
    if z == 1:
        return 2*alpha**(1/len(d))-1
    loga = -math.log(alpha)

    def error(m):
        kl = rel_entr(z, m) + rel_entr(1-z, 1-m)
        return len(d)*kl-loga

    # At the representable lower limit the exact bracket may still be too
    # narrow for a z close to zero. Returning -1 is then conservative.
    lo = np.finfo(float).tiny
    if z <= lo or error(lo) < 0:
        return -1.
    return float(2*brentq(error,lo,z,xtol=1e-15)-1)
