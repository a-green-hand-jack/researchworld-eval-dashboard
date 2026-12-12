"""Exact score-space thresholds, up to bounded 1-D numerical inversion error.

All vectorized solvers take n-by-m arrays, one row (target) per problem.
The caller uses cap families for which sorted scores and upper bounds agree.
"""
import numpy as np

RULES = ('mean', 'median', 'tail', 'geo')
BISECT = 40  # bracket starts with width at most 100 score points
TOL = 1e-9  # roundoff guard only; not a scoring/tie margin


def score(x, rule, *, presorted=False):
    x = np.asarray(x)
    if rule == 'mean':
        return np.mean(x, axis=-1)
    if rule == 'geo':
        return np.expm1(np.log1p(x).mean(axis=-1))
    if not presorted:
        x = np.sort(x, axis=-1)
    m = x.shape[-1]
    k = m//2
    if rule == 'median':
        return x[..., k] if m % 2 else (.5 * (x[..., k-1] + x[..., k]))
    if rule == 'tail':
        # Mean of precisely the bottom 25% in the empirical task distribution.
        n = m//4
        rem = (m % 4) / 4
        return (x[..., :n].sum(axis=-1) + rem*x[..., n]) / (m/4)
    raise ValueError(rule)


def caps(x, family, value):
    if family == 'absolute':
        return np.minimum(100, x + value)
    if family == 'headroom':
        return x + (100 - x) * (value / 100)
    raise ValueError(family)


def bisect_path(x, threshold, rule, path, right=100.):
    """Lower and upper parameter brackets on a monotone, feasible path."""
    lo = np.zeros(len(x))
    hi = np.full(len(x), right, dtype=float)
    for _ in range(BISECT):
        mid = (lo + hi) / 2
        gets = score(path(mid[:, None]), rule, presorted=True) >= threshold
        hi = np.where(gets, mid, hi)
        lo = np.where(gets, lo, mid)
    return lo, hi


def minimum_cap(x, threshold, rule, family):
    """Smallest shared gain cap (absolute points or % of headroom)."""
    x = np.sort(x, axis=-1)
    threshold = np.broadcast_to(threshold, (len(x),))
    z = score(x, rule, presorted=True)
    eligible = (z < threshold - TOL) & (threshold <= 100 + TOL)
    ans = np.full(len(x), np.inf)
    ans[z >= threshold - TOL] = 0.
    if not np.any(eligible):
        return ans
    a = x[eligible]
    t = np.minimum(threshold[eligible], 100.)
    if family == 'headroom' and rule != 'geo':
        s = z[eligible]
        ans[eligible] = 100 * (t - s)/(100 - s)
    else:
        _, hi = bisect_path(a, t, rule, lambda p: caps(a, family, p))
        ans[eligible] = hi
    return ans


def _sorted_witness(x, u, t, rule):
    """One least-cost solution, for feasible sorted inputs needing uplift."""
    if rule == 'median':
        n = x.shape[1]
        k = n//2
        y = x.copy()
        if n % 2:
            y[:, k:] = np.maximum(x[:, k:], t[:, None])
        else:
            p = np.minimum.reduce((t, u[:, k-1], 2*t - x[:, k]))
            q = 2*t - p
            y[:, k-1] = p
            y[:, k:] = np.maximum(x[:, k:], q[:, None])
        return np.clip(y, x, u)
    if rule == 'mean':
        # Mean gain = total uplift / m for any allocation. Use equal-point
        # allocation as a canonical witness instead of imposing a task order.
        path = lambda h: np.minimum(u, x + h)
    elif rule in ('tail', 'geo'):
        path = lambda h: np.clip(h, x, u)
    else:
        raise ValueError(rule)
    _, hi = bisect_path(x, t, rule, path)
    return path(hi[:, None])


def solve(x, u, threshold, rule, *, full=False):
    """Least feasible average points and optionally untargeted cost and witness.

    Infeasible cases return +inf in cost and NaN in witness. The full option
    returns (targeted_cost, equal_point_cost, optimized_scores); each cost
    is per task, not the sum. If the goal already holds, all costs are zero.
    """
    x = np.asarray(x, dtype=float)
    u = np.asarray(u, dtype=float)
    threshold = np.broadcast_to(threshold, (len(x),))
    assert x.ndim == 2 and x.shape == u.shape and np.all(u >= x - TOL)
    order = np.argsort(x, axis=-1, kind='stable')
    a = np.take_along_axis(x, order, axis=-1)
    b = np.take_along_axis(u, order, axis=-1)
    if not np.all(np.diff(b, axis=-1) >= -TOL):
        raise ValueError('co-monotone sorted upper limits are required')
    base = score(a, rule, presorted=True)
    end = score(b, rule, presorted=True)
    done = (base >= threshold - TOL)
    ok = ~done & (end >= threshold - TOL)
    ans = np.full(len(x), np.inf)
    ans[done] = 0.
    if rule == 'mean' and not full:
        ans[ok] = np.minimum(threshold[ok], end[ok]) - base[ok]
        return ans
    t = np.minimum(threshold[ok], end[ok])  # floating-point endpoint safety
    y = _sorted_witness(a[ok], b[ok], t, rule)
    assert np.all(y >= a[ok] - TOL) and np.all(y <= b[ok] + TOL)
    assert np.all(score(y, rule, presorted=True) >= t - 2*TOL)
    ans[ok] = (y - a[ok]).mean(axis=1)
    if not full:
        return ans
    control = np.full(len(x), np.inf)
    control[done] = 0.
    if rule == 'mean':
        control[ok] = ans[ok]
    else:
        path = lambda h: np.minimum(b[ok], a[ok] + h)
        _, hi = bisect_path(a[ok], t, rule, path)
        control[ok] = (path(hi[:, None]) - a[ok]).mean(axis=1)
    assert np.all(ans[ok] <= control[ok] + TOL)
    witness = np.full_like(x, np.nan)
    witness[done] = x[done]
    ordered = np.full_like(x, np.nan)
    ordered[done] = a[done]
    ordered[ok] = y
    np.put_along_axis(witness, order, ordered, axis=1)
    return ans, control, witness


def minimum_tasks(x, u, threshold, rule):
    """Minimum number of tasks to raise, independent of total uplift cost.

    For a fixed set of modified coordinates the best outcome is to take
    those coordinates to their caps, by monotonicity of every rule here.
    """
    x = np.asarray(x, dtype=float)
    u = np.asarray(u, dtype=float)
    threshold = np.broadcast_to(threshold, (len(x),))
    m = x.shape[1]
    ans = np.full(len(x), np.inf)
    done = score(x, rule) >= threshold - TOL
    ok = ~done & (score(u, rule) >= threshold - TOL)
    ans[done] = 0.
    if not np.any(ok):
        return ans
    a, b, t = x[ok], u[ok], threshold[ok]
    if rule in ('mean', 'geo'):
        base, top = (np.log1p(a), np.log1p(b)) if rule == 'geo' else (a, b)
        remaining = m*(np.log1p(t) if rule == 'geo' else t) - base.sum(axis=1)
        c = np.cumsum(np.sort(top-base, axis=1)[:, ::-1], axis=1)
        ans[ok] = 1 + (c < remaining[:, None] - m*TOL).sum(axis=1)
    elif rule == 'median' and m % 2:
        ans[ok] = m//2 + 1 - (a >= t[:, None] - TOL).sum(axis=1)
    elif rule == 'median':
        k = m//2
        levels = np.concatenate((t[:, None], np.minimum(a, t[:, None]),
                                 np.minimum(b, t[:, None])), axis=1)
        low = levels[:, :, None]
        high = 2*t[:, None, None] - low
        at_l = a[:, None, :] >= low - TOL
        at_h = a[:, None, :] >= high - TOL
        can_l = b[:, None, :] >= low - TOL
        can_h = b[:, None, :] >= high - TOL
        need_l = np.maximum(0, k+1-at_l.sum(axis=-1))
        need_h = np.maximum(0, k-at_h.sum(axis=-1))
        both = ((~at_l) & can_h).sum(axis=-1)
        count = np.maximum.reduce((need_l, need_h, need_l+need_h-both))
        feasible = (can_l.sum(axis=-1) >= k+1) & (can_h.sum(axis=-1) >= k)
        ans[ok] = np.where(feasible, count, np.inf).min(axis=1)
    elif rule == 'tail':
        mass = m/4
        z = np.concatenate((a, b), axis=1)[:, :, None]
        short = np.maximum(z-a[:, None, :], 0.)
        gains = short - np.maximum(z-b[:, None, :], 0.)
        needed = mass*(t[:, None]-z[:, :, 0]) + short.sum(axis=-1)
        c = np.cumsum(np.sort(gains, axis=-1)[:, :, ::-1], axis=-1)
        ans[ok] = (1 + (c < needed[:, :, None] - m*TOL).sum(axis=-1)).min(axis=1)
    else:
        raise ValueError(rule)
    assert np.all((ans[ok] >= 1) & (ans[ok] <= m))
    return ans


def rivals(base, ids):
    """Highest *other* score/id for each row; deterministic display on ties."""
    ix = np.lexsort((ids, -base))
    j = np.full(len(base), ix[0])
    j[ix[0]] = ix[1]
    return base[j], ids[j]
