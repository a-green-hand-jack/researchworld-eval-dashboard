"""Exact bounded breadth-to-first algorithms and random-choice controls.

All comparisons use integer score ticks (median and Borda multiplied by two).
The result sentinel -1 denotes unreachable, never a cost or rank.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from math import comb

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.stats import rankdata

from boards import SCALE

RULES = ('mean', 'median', 'borda')


@dataclass(frozen=True)
class Solution:
    selected: np.ndarray | None
    method: str

    @property
    def k(self) -> int:
        return -1 if self.selected is None else len(self.selected)

    @property
    def mask(self) -> int:
        return 0 if self.selected is None else sum(1 << int(j) for j in self.selected)


def doubled_median(x: np.ndarray) -> np.ndarray:
    m = x.shape[-1]
    a, b = (m - 1) // 2, m // 2
    p = np.partition(x, (a, b), axis=-1)
    return p[..., a] + p[..., b]


def endpoints(x: np.ndarray, cap: int, cap_mode: str) -> np.ndarray:
    if not 0 <= cap <= 100:
        raise ValueError('cap must be an integer percentage in [0,100]')
    if cap_mode == 'absolute':
        return np.minimum(x + cap * (SCALE // 100), SCALE)
    if cap_mode == 'headroom':
        return x + (SCALE - x) * cap // 100
    raise ValueError(cap_mode)


@lru_cache(maxsize=16)
def subsets(m: int) -> tuple[np.ndarray, np.ndarray]:
    mask = np.arange(1 << m, dtype=np.int64)
    z = ((mask[:, None] >> np.arange(m, dtype=np.int64)) & 1).astype(np.int64)
    return z, z.sum(axis=1)


def first_permutations(win: np.ndarray, m: int) -> np.ndarray:
    """Uniform-random support success CDF from exhaustive masks, OLL."""
    k = subsets(m)[1]
    return np.bincount(k[win], minlength=m + 1) / np.array([comb(m, j) for j in range(m + 1)])


def topk_need(gains: np.ndarray, need: int) -> Solution:
    order = np.argsort(-gains, kind='stable')
    c = np.r_[0, gains[order].cumsum()]
    k = c.searchsorted(need)
    return Solution(None if k == len(c) else order[:k], 'mean_sort')


def median_need(x: np.ndarray, hi: np.ndarray, threshold: int) -> Solution:
    m = len(x)
    label = 'median_odd' if m % 2 else 'median_even'
    if doubled_median(x) >= threshold:
        return Solution(np.empty(0, dtype=int), label)
    if doubled_median(hi) < threshold:
        return Solution(None, label)
    if m % 2:
        a = (threshold + 1) // 2
        deficit = m // 2 + 1 - int(np.count_nonzero(x >= a))
        return Solution(np.flatnonzero((x < a) & (hi >= a))[:deficit], label)
    a = np.unique(np.r_[x, hi])
    b = np.maximum(a, threshold - a)
    below_a, below_b = x < a[:, None], x < b[:, None]
    reaches_a, reaches_b = hi >= a[:, None], hi >= b[:, None]
    need_a = np.maximum(below_a.sum(axis=1) - (m // 2 - 1), 0)
    need_b = np.maximum(below_b.sum(axis=1) - m // 2, 0)
    overlap = below_a & reaches_b
    upgrades_a, upgrades_b = below_a & reaches_a, below_b & reaches_b
    both = np.minimum(np.minimum(need_a, need_b), overlap.sum(axis=1))
    k = np.where((need_a <= upgrades_a.sum(axis=1)) & (need_b <= upgrades_b.sum(axis=1)),
                 need_a + need_b - both, m + 1)
    t = k.argmin()
    if k[t] > m:
        raise AssertionError('full-cap median feasible but threshold sweep failed')
    b_idx = np.r_[np.flatnonzero(overlap[t]), np.flatnonzero(upgrades_b[t] & ~overlap[t])][:need_b[t]]
    a_idx = np.flatnonzero(upgrades_a[t] & ~np.isin(np.arange(m), b_idx))
    add = max(0, need_a[t] - int(upgrades_a[t, b_idx].sum()))
    idx = np.r_[b_idx, a_idx[:add]]
    assert len(idx) == k[t]
    return Solution(idx, label)


def ordinal_solve(w: np.ndarray, need: np.ndarray, m: int) -> Solution:
    if np.all(need <= 0):
        return Solution(np.empty(0, dtype=int), 'borda_baseline')
    if np.any(w.sum(axis=1) < need):
        return Solution(None, 'borda_full_cap')
    g_order = np.argsort(-w.sum(axis=0), kind='stable')
    ready = (np.cumsum(w[:, g_order], axis=1) >= need[:, None]).all(axis=0)
    upper = int(np.flatnonzero(ready)[0] + 1)
    rcum = np.cumsum(np.sort(w, axis=1)[:, ::-1], axis=1)
    lower = int(np.max(np.sum(rcum < need[:, None], axis=1)) + 1)
    if lower == upper:
        return Solution(g_order[:upper], 'borda_matched_bounds')
    if m <= 12:
        z, k = subsets(m)
        indices = np.flatnonzero((k >= lower) & (k < upper))
        good = indices[np.all(z[indices] @ w.T >= need, axis=1)]
        if len(good):
            return Solution(np.flatnonzero(z[good[k[good].argmin()]]), 'borda_enum')
        return Solution(g_order[:upper], 'borda_enum')
    useful = np.flatnonzero(np.any(w > 0, axis=0))
    # An optimal feasible result for the restricted problem is optimal overall. An infeasible
    # restricted problem certifies the incumbent upper-bound witness is already optimal.
    weights = np.vstack((w[:, useful], np.ones(len(useful), dtype=int)))
    c = LinearConstraint(weights, np.r_[need, lower], np.r_[np.full(len(need), np.inf), upper - 1])
    r = milp(c=np.ones(len(useful)), integrality=np.ones(len(useful)),
             bounds=Bounds(0, 1), constraints=c, options={'mip_rel_gap': 0.0})
    if r.status == 2:
        return Solution(g_order[:upper], 'borda_milp_infeasible_below')
    if not r.success or r.status != 0 or r.mip_gap != 0 or r.x is None:
        raise RuntimeError(f'MILP did not certify optimality: {r}')
    bits = np.rint(r.x).astype(int)
    if np.max(np.abs(r.x - bits)) > 1e-5 or not np.isin(bits, [0, 1]).all():
        raise RuntimeError(f'Non-integer solver witness: {r}')
    idx = useful[bits == 1]
    if not (lower <= len(idx) < upper and np.all(w[:, idx].sum(axis=1) >= need)):
        raise AssertionError('Invalid integer solver witness')
    return Solution(idx, 'borda_milp_optimal')


class Context:
    def __init__(self, x: np.ndarray):
        self.x = x
        self.n, self.m = x.shape
        assert self.n >= 2 and self.m >= 1
        self.sorted_cols = np.sort(x, axis=0).T.copy()
        pts = np.array([self.search(j, x[:, j]) - 1 for j in range(self.m)]).T
        self.base = {'mean': x.sum(axis=1), 'median': doubled_median(x), 'borda': pts.sum(axis=1)}
        self.ranks = {r: rankdata(-p, method='min').astype(int) for r, p in self.base.items()}
        self.leaders = {r: np.argsort(-p, kind='stable')[:2] for r, p in self.base.items()}
        self.opp_max = {r: np.where(np.arange(self.n) == a, p[b], p[a])
                        for r, p in self.base.items() for a, b in [self.leaders[r]]}

    def search(self, j: int, scores: np.ndarray) -> np.ndarray:
        s = self.sorted_cols[j]
        return np.searchsorted(s, scores, 'left') + np.searchsorted(s, scores, 'right')

    def ordinal(self, hi: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        g = np.array([self.search(j, hi[:, j]) - self.search(j, self.x[:, j]) - (hi[:, j] > self.x[:, j])
                      for j in range(self.m)]).T
        valid = np.flatnonzero(self.base['borda'] >= self.base['borda'][self.leaders['borda'][1]] - 2 * self.m)
        return g, valid

    def attack(self, i: int, hi: np.ndarray, ordinal: tuple[np.ndarray, np.ndarray],
               strict: bool) -> Attack:
        return Attack(self, i, hi[i], ordinal, strict)


class Attack:
    def __init__(self, ctx: Context, i: int, hi: np.ndarray, ordinal: tuple[np.ndarray, np.ndarray],
                 strict: bool):
        self.ctx, self.i, self.hi, self.strict = ctx, i, hi, strict
        self.x = ctx.x[i]
        self.gain = self.hi - self.x
        self.mean_need = int(ctx.opp_max['mean'][i] - ctx.base['mean'][i] + strict)
        self.median_threshold = int(ctx.opp_max['median'][i] + strict)
        g, valid = ordinal
        rivals = valid[(i != valid) & (ctx.base['borda'][valid] >= ctx.opp_max['borda'][i] - 2 * ctx.m)]
        self.rivals = rivals
        y = ctx.x[rivals]
        # A touched task gives g_j to target and takes d_pj from rival p. d in {0,1,2}.
        d = (self.hi > y).astype(int) + (self.hi >= y) - (self.x > y) - (self.x >= y)
        self.w = g[i] + d
        self.borda_need = ctx.base['borda'][rivals] - ctx.base['borda'][i] + strict

    def solve(self, rule: str) -> Solution:
        if rule == 'mean':
            sol = topk_need(self.gain, self.mean_need)
        elif rule == 'median':
            sol = median_need(self.x, self.hi, self.median_threshold)
        elif rule == 'borda':
            sol = ordinal_solve(self.w, self.borda_need, self.ctx.m)
        else:
            raise ValueError(rule)
        if sol.selected is not None:
            z = np.isin(np.arange(self.ctx.m), sol.selected).astype(int)[None, :]
            if not self.win(rule, z)[0]:
                raise AssertionError(f'{rule}: incorrect witness {sol}')
        return sol

    def win(self, rule: str, z: np.ndarray) -> np.ndarray:
        if rule == 'mean':
            return z @ self.gain >= self.mean_need
        if rule == 'median':
            return doubled_median(np.where(z, self.hi, self.x)) >= self.median_threshold
        if rule == 'borda':
            return np.all(z @ self.w.T >= self.borda_need, axis=1)
        raise ValueError(rule)

    def exact_random(self, rule: str) -> np.ndarray:
        m = self.ctx.m
        return first_permutations(self.win(rule, subsets(m)[0]), m)

    def permutation_cost(self, rule: str, inv_order: np.ndarray) -> np.ndarray:
        """First successful prefix for each permutation, m+1 encodes infeasible."""
        n, m = inv_order.shape
        z0, z1 = np.zeros((1, m), dtype=bool), np.ones((1, m), dtype=bool)
        if self.win(rule, z0)[0]:
            return np.zeros(n, dtype=np.int16)
        if not self.win(rule, z1)[0]:
            return np.full(n, m + 1, dtype=np.int16)
        lo, hi = np.zeros(n, dtype=np.int16), np.full(n, m, dtype=np.int16)
        while np.any(hi - lo > 1):
            mid = ((hi + lo) // 2)
            win = self.win(rule, inv_order < mid[:, None])
            hi[win] = mid[win]
            lo[~win] = mid[~win]
        return hi

    def fixed_borda(self) -> Solution:
        """Ablation: freeze incumbents' pre-attack Borda scores while target earns crossings."""
        # Target-only increments are retained explicitly to avoid relying on which rivals survived screening.
        g = np.array([self.ctx.search(j, self.hi[j]) - self.ctx.search(j, self.x[j]) - (self.hi[j] > self.x[j])
                      for j in range(self.ctx.m)])
        need = int(self.ctx.opp_max['borda'][self.i] - self.ctx.base['borda'][self.i] + self.strict)
        return topk_need(g, need)
