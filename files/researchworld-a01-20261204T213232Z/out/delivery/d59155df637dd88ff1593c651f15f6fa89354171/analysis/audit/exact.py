"""Exact fixed-score support optimization and independent endpoint replay."""
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.stats import rankdata

RULES = ('mean', 'median', 'borda')


def twice_median(x):
    m = x.shape[-1]
    at = ((m-1)//2, m//2)
    p = np.partition(x, at, axis=-1)
    return p[..., at[0]] + p[..., at[1]]


def high_first(x):
    return np.argsort(-x, axis=-1, kind='stable')


def comp_rank(x):
    return 1 + len(x) - np.searchsorted(np.sort(x), x, side='right')


@lru_cache(maxsize=12)
def subsets(m):
    if m > 12:
        raise ValueError('Subset enumeration only for small m')
    masks = ((np.arange(2**m)[:, None] >> np.arange(m)) & 1).astype(bool)
    return masks[np.argsort(masks.sum(axis=1), kind='stable')]


@dataclass
class Certificate:
    support: np.ndarray | None
    method: str
    lower: int | None = None
    upper: int | None = None
    single_rival: int | None = None
    no_displacement: int | None = None
    incumbent_only: int | None = None
    solver_dual: float | None = None
    solver_nodes: int | None = None
    replay_margin: int | None = None

    @property
    def k(self):
        return None if self.support is None else len(self.support)

    @property
    def status(self):
        return ('unreachable' if self.method == 'all_tasks_fail' else
                'unresolved' if self.support is None or self.method.startswith('unresolved') else 'optimal')


def _win(support, method, **kw):
    support = np.asarray(support, dtype=np.int64)
    return Certificate(support, method, lower=len(support), upper=len(support), **kw)


def _bounds_for_prefix(coeff, b):
    ordered = high_first(coeff)
    prefix = np.cumsum(np.take_along_axis(coeff, ordered, axis=-1), axis=-1)
    minimum = np.sum(prefix < np.expand_dims(b, -1), axis=-1) + 1
    return np.where(b <= 0, 0, minimum), ordered


class Board:
    def __init__(self, x):
        self.x = np.asarray(x, dtype=np.int64)
        self.n, self.m = self.x.shape
        assert self.n >= 2 and self.m >= 1
        self.sorted_tasks = np.sort(self.x.T, axis=1)
        # Left/right insertion rank, minus the comparison against oneself.
        task_scores = [np.searchsorted(col, orig, 'left') + np.searchsorted(col, orig, 'right') - 1
                       for col, orig in zip(self.sorted_tasks, self.x.T)]
        self.base = {'mean': self.x.sum(axis=1), 'median': twice_median(self.x),
                     'borda': np.sum(task_scores, axis=0)}
        self.base_order = {r: high_first(y) for r, y in self.base.items()}
        self.ranks = {r: comp_rank(y) for r, y in self.base.items()}
        self.leaders = np.unique(np.concatenate([np.flatnonzero(x == 1) for x in self.ranks.values()]))
        self.matched = np.setdiff1d(np.flatnonzero(np.min(list(self.ranks.values()), axis=0) <= 20), self.leaders)
        self._replay_borda = np.rint(2 * (rankdata(self.x, axis=0) - 1)).astype(np.int64).sum(axis=1)
        assert np.array_equal(self.base['borda'], self._replay_borda)

    def rival(self, rule, i):
        a, b = self.base_order[rule][:2]
        return int(b if a == i else a)

    def threshold(self, rule, i):
        return int(self.base[rule][self.rival(rule, i)])

    def replay(self, rule, i, y):
        """Margin, computed on actual scores, not the optimization constraints.

        For Borda re-score the focal entrant by direct comparisons against every
        row. Independently cached rival midranks (SciPy rankdata) only need their
        single head-to-head comparison with the focal entrant replaced.
        """
        if rule == 'mean':
            return int(np.sum(y) - self.threshold(rule, i))
        if rule == 'median':
            y = np.sort(y)
            return int(y[(self.m-1)//2] + y[self.m//2] - self.threshold(rule, i))
        x = self.x[i]
        actual = (self.x < y).astype(np.int8) - (self.x > y)
        before = (self.x < x).astype(np.int8) - (self.x > x)
        focal = self.m*(self.n-1) + actual.sum() - actual[i].sum()
        rivals = self._replay_borda + (before - actual).sum(axis=1)
        rivals[i] = -1  # Exclude focal; all possible doubled Borda totals are nonnegative.
        return int(focal - rivals.max())

    def solve(self, rule, i, u, co=False, replay=True):
        x = self.x[i]
        if np.any(u < x):
            raise ValueError('Endpoints below original score')
        if rule == 'mean':
            cert = solve_mean(x, u, self.threshold(rule, i), co)
        elif rule == 'median':
            cert = solve_median(x, u, self.threshold(rule, i), co)
        elif rule == 'borda':
            cert = self.solve_borda(i, u, co)
        else:
            raise ValueError(rule)
        if replay and (cert.support is not None or cert.status == 'unreachable'):
            y = x.copy()
            if cert.support is None:
                y[:] = u
            else:
                assert len(np.unique(cert.support)) == cert.k
                y[cert.support] = u[cert.support]
            margin = self.replay(rule, i, y)
            assert (margin >= int(not co)) == (cert.support is not None), (rule, i, cert, margin)
            cert.replay_margin = margin
        return cert

    def borda_terms(self, i, u, co=False):
        """Return total focal gains and all potentially active rival rows.

        If total focal gain is G, every rival loses at most 2m doubled points.
        Any winning support must have G >= max_requirement-2m; all rows at or
        below this bound are redundant (other losses only help). Keep the
        strongest rival even when the bound is vacuous, for diagnostics.
        """
        x = self.x[i]
        incumbent = self.rival('borda', i)
        b = self.base['borda'] - self.base['borda'][i] + int(not co)
        max_b = int(b[incumbent])
        if max_b <= 0:
            return np.zeros(self.m, dtype=np.int64), np.empty((0, self.m), dtype=np.int64), np.empty(0, dtype=np.int64), max_b, None
        gain = np.array([np.searchsorted(z, e, 'left') + np.searchsorted(z, e, 'right')
                         - np.searchsorted(z, a, 'left') - np.searchsorted(z, a, 'right')
                         - int(e > a)
                         for z, a, e in zip(self.sorted_tasks, x, u)], dtype=np.int64)
        take = ((b > max(0, max_b - 2*self.m)) & (np.arange(self.n) != i))
        rivals = self.x[take]
        credit = ((u > rivals).astype(np.int8) - (u < rivals)) - ((x > rivals).astype(np.int8) - (x < rivals))
        return gain, gain + credit, b[take], max_b, int(np.searchsorted(np.flatnonzero(take), incumbent))

    def solve_borda(self, i, u, co):
        g, c, b, max_b, inc = self.borda_terms(i, u, co)
        if max_b <= 0:
            return _win([], 'baseline', single_rival=0, no_displacement=0, incumbent_only=0)
        m = self.m
        up, by_gain = _bounds_for_prefix(g, max_b)
        lows, orders = _bounds_for_prefix(c, b)
        lb = int(lows.max())
        kw = {'single_rival': lb if lb <= m else None, 'no_displacement': int(up) if up <= m else None,
              'incumbent_only': int(lows[inc]) if lows[inc] <= m else None}
        if lb > m:
            return Certificate(None, 'all_tasks_fail', lower=m+1, **kw)
        if m <= 8:
            masks = subsets(m)
            feasible = np.all(masks @ c.T >= b, axis=1)
            assert feasible.any()
            return _win(np.flatnonzero(masks[np.argmax(feasible)]), 'subset_enumeration', **kw)
        # One rival's optimum need not be joint, so check it against all
        # constraints. A successful feasible support at the lower bound is exact.
        for candidate in np.vstack([by_gain, orders[lows == lb]])[:, :lb]:
            if np.all(c[:, candidate].sum(axis=1) >= b):
                return _win(candidate, 'borda_bound_match', **kw)
        # Nonbinding rows at the candidate breadth can still matter at a larger
        # budget for a different support; retain all the filtered rows here.
        # Verified feasible, so solver failure must not become unreachability.
        upper_support = by_gain[:int(up)] if up <= m else np.arange(m)
        result = milp(np.ones(m), integrality=np.ones(m), bounds=Bounds(0, 1),
                      constraints=LinearConstraint(c, b, np.inf),
                      options={'mip_rel_gap': 0, 'time_limit': 90})
        dual = getattr(result, 'mip_dual_bound', None)
        nodes = getattr(result, 'mip_node_count', None)
        if result.x is not None:
            selected = np.flatnonzero(np.rint(result.x).astype(int))
            if np.all(c[:, selected].sum(axis=1) >= b) and len(selected) < len(upper_support):
                upper_support = selected
        assert np.all(c[:, upper_support].sum(axis=1) >= b)
        # Coefficients and objective are integer; confirm primal feasibility
        # without solver tolerances and a lower bound excluding every smaller integer.
        if result.status == 0 and dual is not None and float(dual) > len(upper_support) - 1 + 1e-7:
            return _win(upper_support, 'borda_milp', solver_dual=dual, solver_nodes=nodes, **kw)
        return Certificate(upper_support, f'unresolved_milp_{result.status}', lb, len(upper_support),
                           solver_dual=dual, solver_nodes=nodes, **kw)


def solve_mean(x, u, t, co=False):
    required = t - x.sum() + int(not co)
    k, order = _bounds_for_prefix(u - x, required)
    if k > len(x):
        return Certificate(None, 'all_tasks_fail', lower=len(x)+1)
    return _win(order[:int(k)], 'mean_prefix' if k else 'baseline')


def solve_median(x, u, t, co=False):
    if twice_median(x) >= t + int(not co):
        return _win([], 'baseline')
    m = len(x)
    if twice_median(u) < t + int(not co):
        return Certificate(None, 'all_tasks_fail', lower=m+1)
    h = m//2
    if m % 2:
        threshold = (t + int(not co) + 1)//2
        s = h+1 - np.count_nonzero(x >= threshold)
        support = np.flatnonzero((x < threshold) & (u >= threshold))[:s]
        assert len(support) == s
        return _win(support, 'odd_threshold')
    if m <= 8:
        masks = subsets(m)
        feasible = twice_median(np.where(masks, u, x)) >= t + int(not co)
        assert feasible.any()
        return _win(np.flatnonzero(masks[np.argmax(feasible)]), 'subset_enumeration')
    # Iterate over possible lower-central values; at each there are two
    # nested requirements. Taking shared upgrades first is cardinality optimal.
    a = np.unique(np.r_[x, u])[:, None]
    b = np.maximum(a, t + int(not co) - a)
    xl, xh = x >= a, x >= b
    gl, gh = (u >= a) & ~xl, (u >= b) & ~xh
    dl = np.maximum(0, h+1 - xl.sum(axis=1))
    dh = np.maximum(0, h - xh.sum(axis=1))
    possible = (gl.sum(axis=1) >= dl) & (gh.sum(axis=1) >= dh)
    both = gl & gh
    sizes = np.maximum(np.maximum(dl, dh), dl + dh - both.sum(axis=1))
    q = np.argmin(np.where(possible, sizes, m+1))
    joint = np.flatnonzero(both[q])[:max(dl[q], dh[q])]
    only_l = np.flatnonzero(gl[q] & ~gh[q])[:max(0, dl[q]-len(joint))]
    only_h = np.flatnonzero(gh[q] & ~gl[q])[:max(0, dh[q]-len(joint))]
    support = np.r_[joint, only_l, only_h]
    assert possible[q] and len(support) == sizes[q]
    return _win(support, 'even_nested_thresholds')