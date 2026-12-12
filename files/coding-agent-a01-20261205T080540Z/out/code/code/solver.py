"""Monotone score-only reachability under a cap and task-count budget."""
import math
import numpy as np

EPS = 1e-12
RULES = ('mean', 'median', 'quartile')
QUANTILES = {'median': 0.5, 'quartile': 0.25}


def order_index(rule, d):
    return math.ceil(QUANTILES[rule] * d) - 1


def score(x, rule):
    if rule == 'mean':
        return x.mean(axis=-1)
    if rule == 'midpoint':
        return np.median(x, axis=-1)
    j = order_index(rule, x.shape[-1])
    return np.partition(x, j, axis=-1)[..., j]


def thresholds(x, rows, rule, margin):
    values = score(x, rule)
    # Exclude only the target; tied maxima are each other's rivals.
    i = np.argmax(values)
    other = np.where(rows == i, np.partition(values, -2)[-2], values[i])
    return other + margin


def intervention(x, t, rule, b, c, relative=False):
    """Return minimum breadth under c, min L1 at (b,c), min absolute cap at b.

    Inputs x [n,d], t [n]. Inf = unreachable (never silently dropped).
    Only an absolute cap is inverted; mincap is None for relative caps.
    """
    n, d = x.shape
    assert t.shape == (n,) and 0 <= b <= d
    h = 1 - x
    g = h * c if relative else np.minimum(c, h)
    if rule == 'mean':
        delta = np.maximum(0, (t - score(x, rule)) * d)
        largest_h = np.sort(h, axis=1)[:, ::-1]
        gs = np.sort(g, axis=1)[:, ::-1]
        prefix = np.column_stack((np.zeros(n), gs.cumsum(axis=1)))
        passed = prefix >= delta[:, None] - EPS * d
        k = np.where(passed[:, -1], np.argmax(passed, axis=1), np.inf)
        total = np.where(k <= b, delta, np.inf)
        if relative:
            return k, total, None
        if b:
            chosen_h = largest_h[:, :b][:, ::-1]
            sat = np.column_stack((np.zeros(n), chosen_h.cumsum(axis=1)))
            cap = np.maximum(0, np.max((delta[:, None] - sat[:, :-1]) /
                                      np.arange(b, 0, -1)[None, :], axis=1))
            mincap = np.where(sat[:, -1] >= delta - EPS * d, np.minimum(cap, 1), np.inf)
        else:
            mincap = np.where(delta <= EPS * d, 0., np.inf)
        return k, total, mincap
    j = order_index(rule, d)
    gaps = t[:, None] - x
    below = gaps > EPS
    need = np.maximum(below.sum(axis=1) - j, 0)
    feasible = np.sum(below & (gaps <= g + EPS), axis=1) >= need
    k = np.where(feasible, need, np.inf)
    costs = np.sort(np.where(below, gaps, np.inf), axis=1)
    eligible_costs = np.sort(np.where(below & (gaps <= g + EPS), gaps, np.inf), axis=1)
    prefix = np.column_stack((np.zeros(n), eligible_costs.cumsum(axis=1)))
    total = np.where(k <= b, prefix[np.arange(n), need], np.inf)
    if relative:
        return k, total, None
    cap = np.column_stack((np.zeros(n), costs))[np.arange(n), need]
    mincap = np.where((need <= b) & ((t <= 1 + EPS) | (need == 0)), cap, np.inf)
    return k, total, mincap


def subset_success(x, t, rule, cap, subsets):
    """Matrix [subset,target] with all chosen coordinates bumped to their cap."""
    wins = []
    for idx in subsets:
        y = x.copy()
        y[:, idx] = np.minimum(1, y[:, idx] + cap)
        wins.append(score(y, rule) >= t - EPS)
    return np.asarray(wins)
