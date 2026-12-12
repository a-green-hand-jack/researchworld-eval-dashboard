"""Exact subset minima for monotone score improvements on a declared integer lattice."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.stats import rankdata

RULES = ('mean', 'median', 'borda')
SCALE = 10**9


def quantize(a, q=SCALE):
    a = np.asarray(a)
    if np.any(~np.isfinite(a)) or np.any(a < 0) or np.any(a > 1):
        raise ValueError('scores outside [0,1]')
    return np.rint(a * q).astype(np.int64)


def twice_median(a):
    m = a.shape[-1]
    low, high = (m - 1) // 2, m // 2
    v = np.partition(a, (low, high), axis=-1)
    return v[..., low] + v[..., high]


def upper(a):
    i = a.shape[-1] // 2
    return np.partition(a, i, axis=-1)[..., i]


def two_credits(x, y):
    return 2 * (x > y) + (x == y)


@dataclass
class Board:
    x: np.ndarray

    def __post_init__(self):
        self.n, self.m = self.x.shape
        if self.n < 2 or self.m < 1 or self.x.dtype != np.int64:
            raise ValueError('need ≥2 entrants and ≥1 task on the integer lattice')
        self.sorted_columns = np.sort(self.x, axis=0).T.copy()
        self.borda_tasks = (2 * rankdata(self.x, axis=0, method='average') - 2).astype(np.int64)
        self.base = {'mean': self.x.sum(axis=1), 'median': twice_median(self.x),
                     'borda': self.borda_tasks.sum(axis=1), 'upper_median': upper(self.x)}
        self.order = {r: np.argsort(-v, kind='stable') for r, v in self.base.items()}
        self.ranks = {r: self.n - np.searchsorted(np.sort(v), v, side='right') + 1
                      for r, v in self.base.items()}
        self.best_rival = {r: np.where(np.arange(self.n) == o[0], o[1], o[0])
                           for r, o in self.order.items()}

    def threshold(self, r, p, strict=True):
        return int(self.base[r][self.best_rival[r][p]]) + int(strict)

    def endpoint_gain(self, p, u):
        # Treat p as removed before computing endpoint credits against the roster.
        x = self.x[p]
        return np.array([np.searchsorted(y, v, side='left') + np.searchsorted(y, v, side='right') - 1
                         - int(v > a) - self.borda_tasks[p, j]
                         for j, (y, v, a) in enumerate(zip(self.sorted_columns, u, x))], np.int64)


@dataclass
class Case:
    support: np.ndarray | None
    status: str
    method: str
    margin: int | None = None  # actual target minus updated best rival, on the rule's integer scale
    lower: int | None = None
    upper: int | None = None  # Borda no-displacement bound
    incumbent: int | None = None  # Borda against one original best rival only
    dual: float | None = None
    nodes: int | None = None

    @property
    def k(self):
        return None if self.support is None else len(self.support)


EMPTY = np.array([], dtype=np.int64)


def result(support, method, **kw):
    return Case(support, 'optimal' if support is not None else 'unreachable', method, **kw)


def sorted_prefix(gain, need):
    if need <= 0:
        return EMPTY
    order = np.argsort(-gain, kind='stable')
    k = np.searchsorted(np.cumsum(gain[order]), need, side='left')
    return order[:k + 1] if k < len(gain) else None


def median_odd(x, u, t, h, strict):
    good = (x > t) if strict else (x >= t)
    attainable = (u > t) if strict else (u >= t)
    d = h - int(good.sum())
    movers = np.flatnonzero(attainable & ~good)
    return movers[:max(0, d)] if len(movers) >= d else None


@lru_cache(maxsize=None)
def supports(m):
    if not 0 < m <= 12:
        raise ValueError('powerset restricted to at most twelve tasks')
    mask = (np.arange(2**m)[:, None] & (1 << np.arange(m))) != 0
    sizes = mask.sum(axis=1)
    order = np.argsort(sizes, kind='stable')
    return mask[order], sizes[order]


def median_even(x, u, threshold):
    m = len(x)
    if m <= 8:
        s, _ = supports(m)
        win = np.flatnonzero(twice_median(np.where(s, u, x)) >= threshold)
        return np.flatnonzero(s[win[0]]) if len(win) else None
    # Enumerate possible lower-central values and satisfy two nested counting constraints.
    h = m // 2
    a = np.unique(np.concatenate([x, u]))[:, None]
    b = np.maximum(a, threshold - a)
    xl, xh = x >= a, x >= b
    dl = np.maximum(0, h + 1 - xl.sum(axis=1))
    dh = np.maximum(0, h - xh.sum(axis=1))
    l, r = (~xl) & (u >= a), (~xh) & (u >= b)
    both = l & r
    nb = both.sum(axis=1)
    k = np.maximum.reduce([dl, dh, dl + dh - nb])
    k[(dl > l.sum(axis=1)) | (dh > r.sum(axis=1))] = m + 1
    i = np.argmin(k)
    if k[i] > m:
        return None
    v = np.flatnonzero(both[i])[:max(dl[i], dh[i])]
    return np.concatenate([v, np.flatnonzero(l[i] & ~r[i])[:max(0, dl[i] - len(v))],
                           np.flatnonzero(r[i] & ~l[i])[:max(0, dh[i] - len(v))]])


def borda_system(board, p, u, strict):
    v = board.base['borda']
    leader = board.best_rival['borda'][p]
    # Rivals more than 2m below the old best rival cannot bind if that rival is beaten.
    # Omit also already cleared rivals: no target-vs-rival margin decreases.
    active = np.flatnonzero((v + 2 * board.m >= v[leader]) & (v >= v[p] + 1 - int(strict)))
    active = active[active != p]
    other = board.x[active]
    x = board.x[p]
    g = board.endpoint_gain(p, u)
    a = g + two_credits(u, other) - two_credits(x, other)
    need = v[active] - v[p] + int(strict)
    return a, need, active, g


def borda(board, p, u, strict):
    a, need, ids, g = borda_system(board, p, u, strict)
    if not len(ids):
        return result(EMPTY, 'baseline', lower=0, upper=0, incumbent=0)
    actual_leader = board.best_rival['borda'][p]
    ub = sorted_prefix(g, board.threshold('borda', p, strict) - board.base['borda'][p])
    upper = None if ub is None else len(ub)
    prefixes = np.argsort(-a, axis=1, kind='stable')
    gains = np.take_along_axis(a, prefixes, axis=1).cumsum(axis=1)
    minima = (gains < need[:, None]).sum(axis=1) + 1
    ix = int(np.argmax(minima))
    lb = int(minima[ix])
    idx = int(np.flatnonzero(ids == actual_leader)[0])
    incumbent = int(minima[idx]) if minima[idx] <= board.m else None
    if lb > board.m:
        return result(None, 'all-task', upper=upper, incumbent=incumbent)
    info = {'lower': lb, 'upper': upper, 'incumbent': incumbent}
    if board.m <= 8:
        s, _ = supports(board.m)
        ok = np.flatnonzero(np.all(s @ a.T >= need, axis=1))
        if not len(ok):  # If all single rivals are feasible, all tasks jointly suffice.
            raise AssertionError('all-task feasibility contradiction')
        return result(np.flatnonzero(s[ok[0]]), 'powerset', **info)
    if upper == lb:
        return result(ub, 'meeting-bounds', **info)
    for j in np.argsort(-minima, kind='stable'):
        s = prefixes[j, :lb]
        if np.all(a[:, s].sum(axis=1) >= need):
            return result(s, 'single-rival-lower+replay', **info)
    out = milp(np.ones(board.m), integrality=np.ones(board.m), bounds=Bounds(0, 1),
               constraints=LinearConstraint(a, need, np.inf), options={'mip_rel_gap': 0})
    dual = getattr(out, 'mip_dual_bound', None)
    nodes = getattr(out, 'mip_node_count', None)
    if out.status != 0 or out.x is None:
        raise RuntimeError(f'Unresolved Borda MILP status {out.status}: {out.message}')
    s = np.flatnonzero(out.x > .5)
    if dual is None or not (len(s) - 1 < dual <= len(s) + 1e-6) or np.any(a[:, s].sum(axis=1) < need):
        raise RuntimeError('Unresolved Borda MILP integer replay or dual-bound failure')
    return result(s, 'integer-solver', **info, dual=float(dual), nodes=int(nodes))


def replay_margin(board, r, p, u, support):
    """Independent witness replay; Borda uses direct pairwise credits, not the solver matrix."""
    x = board.x[p]
    z = x.copy()
    z[support] = u[support]
    i = board.best_rival[r][p]
    if r == 'mean':
        return int(sum(z)) - int(board.base[r][i])
    if r in ('median', 'upper_median'):
        v = sorted(z)
        mid = len(v) // 2
        actual = v[mid] if r == 'upper_median' else v[mid] + v[(len(v) - 1) // 2]
        return int(actual - board.base[r][i])
    old, new = x[support], z[support]
    y = board.x[:, support]
    old_credit = (old > y).astype(np.int64) + (old >= y)
    new_credit = (new > y).astype(np.int64) + (new >= y)
    demotion = (new_credit - old_credit).sum(axis=1)
    demotion[p] = 0
    target = board.base[r][p] + demotion.sum()
    rivals = board.base[r] - demotion
    rivals[p] = -1
    return int(target - rivals.max())


def solve(board, r, p, u, strict=True, fixed_rival=None):
    x = board.x[p]
    threshold = (board.threshold(r, p, strict) if fixed_rival is None else
                 int(board.base[r][fixed_rival]) + int(strict))
    if r == 'mean':
        case = result(sorted_prefix(u - x, threshold - int(board.base[r][p])), 'prefix')
    elif r == 'upper_median':
        case = result(median_odd(x, u, threshold - int(strict), (board.m + 1) // 2, strict), 'crossings')
    elif r == 'median' and board.m % 2:
        # Twice-median comparisons reduce to comparing the central score itself.
        case = result(median_odd(x, u, (threshold - int(strict)) // 2, (board.m + 1) // 2, strict), 'crossings')
    elif r == 'median':
        case = result(median_even(x, u, threshold), 'powerset' if board.m <= 8 else 'two-thresholds')
    else:
        if fixed_rival is not None:
            raise ValueError('fixed-rival comparison here is cardinal only')
        case = borda(board, p, u, strict)
    s = case.support if case.support is not None else np.arange(board.m)
    if fixed_rival is None:
        case.margin = replay_margin(board, r, p, u, s)
    else:
        y = x.copy()
        y[s] = u[s]
        v = sorted(y)
        case.margin = int(sum(v) if r == 'mean' else v[len(v)//2] + v[(len(v)-1)//2]) - int(board.base[r][fixed_rival])
    if (case.margin >= int(strict)) != (case.support is not None):
        raise AssertionError(f'{r}: independent witness/all-task replay disagrees for row {p}')
    return case
