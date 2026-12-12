"""Exact score-space frontiers for equal-weight means and order statistics."""
import itertools
from dataclasses import dataclass
import numpy as np

RULES = ('mean', 'majority', 'minimum')
EPS = 1e-9  # score-points tolerance; comparisons only
CEILING = 100.


def rank_index(rule, m):
    """Zero-indexed ascending order statistics."""
    return {'minimum': 0, 'majority': (m - 1) // 2, 'upper': m // 2}[rule]


def score(x, rule):
    if rule == 'mean':
        return np.mean(x, axis=1)
    if rule == 'midpoint':
        return np.median(x, axis=1)
    j = rank_index(rule, x.shape[1])
    return np.partition(x, j, axis=1)[:, j]


def rival(s):
    """Largest other entry, also for a unique incumbent and tied incumbents."""
    # Also correct under ties: replacing an arbitrary maximum by the second maximum.
    out = np.full(s.size, np.max(s))
    out[np.argmax(s)] = np.partition(s, -2)[-2]
    return out


def headroom(x, cap=100., relative=False):
    h = CEILING - x
    return h * cap if relative else np.minimum(h, cap)


@dataclass(frozen=True)
class Frontier:
    k: np.ndarray  # minimum support; inf if unattainable
    points: np.ndarray  # minimum total (not divided by m)

    def feasible(self, budget):
        return np.isfinite(self.k) & (self.k <= budget)


def frontier(x, rule, t, h):
    """Every feasible point has the same minimum points for these unweighted rules.

    C(k)=points for k>=k_min, infinity otherwise. Passing individual raw
    thresholds makes the same solver applicable to controlled (non-ranking) tests.
    """
    n, m = x.shape
    t = np.broadcast_to(t, n)
    if rule == 'mean':
        required = np.maximum(0., (t - x.mean(1)) * m)
        available = np.cumsum(np.sort(h, axis=1)[:, ::-1], axis=1)
        k = 1 + np.sum(available + EPS < required[:, None], axis=1)
        k = np.where(required <= EPS, 0, k)
        return Frontier(np.where(k <= m, k, np.inf), np.where(k <= m, required, np.inf))

    r = m - rank_index(rule, m)
    gap = np.maximum(0., t[:, None] - x)
    d = np.sort(np.where(gap <= h + EPS, gap, np.inf), axis=1)[:, :r]
    points = d.sum(1)
    return Frontier(np.where(np.isfinite(points), (d > EPS).sum(1), np.inf), points)


def critical_cap(x, rule, t, k):
    """Minimum common absolute cap to reach threshold using at most k tasks."""
    n, m = x.shape
    t = np.broadcast_to(t, n)
    if rule != 'mean':
        f = frontier(x, rule, t, headroom(x))
        r = m - rank_index(rule, m)
        kth = np.partition(np.maximum(0., t[:, None] - x), r - 1, axis=1)[:, r - 1]
        return np.where(f.feasible(k), kth, np.inf)
    required = np.maximum(0., (t - x.mean(1)) * m)
    if k == 0:
        return np.where(required <= EPS, 0., np.inf)
    # Keep k largest headrooms, in ascending order. For each possible number j
    # of saturated tasks, sum min(c,h_i) <= sum_{i<=j} h_i + (k-j)c.
    a = np.sort(headroom(x), axis=1)[:, -k:]
    prefix = np.column_stack((np.zeros(n), a.cumsum(1)))
    cap = np.max((required[:, None] - prefix[:, :-1]) / np.arange(k, 0, -1), axis=1)
    return np.where(required <= prefix[:, -1] + EPS, np.maximum(cap, 0.), np.inf)


def uniform_cost(x, rule, t, h):
    """Capped equal increment on every task; smallest total gain, or infinity."""
    t = np.broadcast_to(t, x.shape[0])
    doable = frontier(x, rule, t, h).feasible(x.shape[1])
    if rule == 'mean':
        return frontier(x, rule, t, h).points
    r = x.shape[1] - rank_index(rule, x.shape[1])
    gap = np.maximum(0., t[:, None] - x)
    levels = np.where(gap <= h + EPS, gap, np.inf)
    step = np.partition(levels, r - 1, axis=1)[:, r - 1]
    return np.where(doable, np.minimum(h, step[:, None]).sum(1), np.inf)


def weighted_cost(x, rule, t, h, weights):
    """Minimum effort with heterogeneous positive marginal prices, no scope cap."""
    t = np.broadcast_to(t, x.shape[0])
    w = np.broadcast_to(weights, x.shape)
    if rule == 'mean':
        required = np.maximum(0., (t - x.mean(1)) * x.shape[1])
        perm = np.argsort(w, axis=1, kind='stable')
        avail = np.take_along_axis(h, perm, axis=1)
        price = np.take_along_axis(w, perm, axis=1)
        previous = np.cumsum(avail, axis=1) - avail
        spent = np.minimum(np.maximum(required[:, None] - previous, 0.), avail)
        return np.where(required <= avail.sum(1) + EPS, (spent * price).sum(1), np.inf)
    r = x.shape[1] - rank_index(rule, x.shape[1])
    gap = np.maximum(0., t[:, None] - x)
    return np.sort(np.where(gap <= h + EPS, gap * w, np.inf), axis=1)[:, :r].sum(1)


def midpoint_margins(x, t, h):
    """For six scores, exact minimum support and minimum points at full scope.

    Distinct minima are reported; they need not be simultaneously attainable.
    Not used for primary analyses. Each candidate partitions four chosen tasks
    into three required to reach b=2t-a and one at a<=b (see paper appendix).
    """
    n, m = x.shape
    assert m == 6
    t = np.broadcast_to(t, n)
    kk, cc = np.full(n, np.inf), np.full(n, np.inf)
    u = x + h
    for top in itertools.combinations(range(m), 3):
        for low in sorted(set(range(m)) - set(top)):
            lo = np.maximum(0., 2*t - np.min(u[:, top], axis=1))
            hi = np.minimum(t, u[:, low])
            valid = lo <= hi + EPS
            hi = np.maximum(lo, hi)  # resolve floating-point touches
            a = np.column_stack((lo, hi, x[:, low], 2*t[:, None] - x[:, top]))
            a = np.clip(a, lo[:, None], hi[:, None])
            gaps = np.concatenate((np.maximum(0., a-x[:, low, None])[:, :, None],
                                   np.maximum(0., 2*t[:, None, None] - a[:, :, None] -
                                              x[:, None, top])), axis=2)
            kk = np.minimum(kk, np.where(valid, (gaps > EPS).sum(2).min(1), np.inf))
            cc = np.minimum(cc, np.where(valid, gaps.sum(2).min(1), np.inf))
    return Frontier(kk, cc)
