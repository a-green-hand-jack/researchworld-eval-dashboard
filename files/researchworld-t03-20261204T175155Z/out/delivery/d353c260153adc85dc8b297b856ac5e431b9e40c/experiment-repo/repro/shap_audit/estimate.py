"""Budgeted Shapley estimators over a common batched coalition-value oracle."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations
from math import comb

import numpy as np
from numba import njit

from .game import enumerate_shap, interior_edge_weights

METHODS = ('kernel', 'leverage', 'permutation')
PATH_PAIRS = np.array([2, 4, 8, 16], dtype=np.int32)
REPEATS = 24
SOLVER_SEED = 2307


def mask_bits(masks, d):
    return (masks[..., None] >> np.arange(d, dtype=np.int32)) & 1


@lru_cache(maxsize=None)
def _all_masks(d, k):
    return np.fromiter((sum(1 << j for j in cc) for cc in combinations(range(d), k)),
                       dtype=np.int32, count=comb(d, k))


@lru_cache(maxsize=None)
def _kernel_setup(d, q):
    # Optimized SHAP KernelExplainer: fully enumerate affordable low/high orders,
    # rescale the residual mass and sample the remaining orders with duplicates merged.
    sizes = np.arange(1, d // 2 + 1, dtype=int)
    is_paired = sizes * 2 < d
    w = (d - 1) / (sizes * (d - sizes))
    w[is_paired] *= 2
    w /= w.sum()
    budget = q
    all_sets, all_weights = [], []
    hi = (1 << d) - 1
    for j, k in enumerate(sizes):
        n = comb(d, k) * (2 if is_paired[j] else 1)
        if budget * w[j] / w[j:].sum() / n < 1 - 1e-8:
            break
        a = _all_masks(d, k)
        all_sets.extend((a, hi ^ a) if is_paired[j] else (a,))
        all_weights.append(np.full(n, w[j] / n))
        budget -= n
        if budget == 0:
            break
    else:
        j = len(sizes)
    p = w[j:] / np.where(is_paired[j:], 2., 1.)
    if p.size:
        p /= p.sum()
    fixed = np.concatenate(all_sets) if all_sets else np.empty(0, dtype=np.int32)
    fixed_w = np.concatenate(all_weights) if all_weights else np.empty(0)
    return fixed, fixed_w, sizes[j:], p, budget, 1. - fixed_w.sum()


def kernel_sample(d, q, rng):
    fixed, w, sizes, probs, n, mass = _kernel_setup(d, q)
    if n == 0:
        return fixed, w
    # All requested interior caps are even. If partial sampling also uses the
    # unpaired central layer, the last individual draw can exhaust the budget.
    count = {}
    hi = (1 << d) - 1
    bit = 1 << np.arange(d, dtype=np.int32)
    while len(count) < n:
        for k in rng.choice(sizes, size=4 * (n - len(count)), p=probs):
            z = int(bit[rng.permutation(d)[:k]].sum())
            count[z] = count.get(z, 0) + 1
            if len(count) < n and 2 * k < d:
                c = hi ^ z
                count[c] = count.get(c, 0) + 1
            if len(count) == n:
                break
    keys = np.fromiter(count, dtype=np.int32)
    wt = np.fromiter(count.values(), dtype=np.float64)
    return np.concatenate((fixed, keys)), np.concatenate((w, mass * wt / wt.sum()))


@lru_cache(maxsize=None)
def _leverage_setup(d, q):
    # Algorithm 1, exact-budget stratified version: equal target count per
    # layer, clipped by its capacity. Round in complement-pair units.
    sizes = np.arange(1, d // 2 + 1, dtype=np.int32)
    middle = sizes * 2 == d
    n = np.array([comb(d, k) for k in sizes], dtype=np.int32)
    caps = np.where(middle, n // 2, n)
    lo, hi = 0., float(max(n))
    for _ in range(48):
        md = (lo + hi) / 2
        ex = np.minimum(caps, md * np.where(middle, .5, 1.))
        if ex.sum() < q / 2:
            lo = md
        else:
            hi = md
    ex = np.minimum(caps, hi * np.where(middle, .5, 1.))
    counts = np.minimum(np.floor(ex + 1e-10).astype(int), caps)
    remainder = q // 2 - counts.sum()
    if remainder < 0:
        raise AssertionError((d, q, counts, ex))
    if remainder:
        order = np.argsort(np.where(counts < caps, counts - ex, np.inf), kind='stable')
        counts[order[:remainder]] += 1
    assert counts.sum() * 2 == q and np.all(counts <= caps)
    # Shapley kernel divided by realized inclusion probability = proportional
    # to 1/[s(d-s)*n_s], with n_s the realized number of masks in the layer.
    per_layer = np.where(middle, 2 * counts, counts)
    ws = [1 / (k * (d - k) * c) if c else 0. for k, c in zip(sizes, per_layer)]
    return sizes, caps, counts, ws


@lru_cache(maxsize=None)
def _binom_table(d):
    return np.array([[comb(i, k) if i >= k else 0 for k in range(d + 1)]
                     for i in range(d + 1)], dtype=np.int32)


@njit(cache=True)
def _unrank(d, k, ranks, table):
    """Uniform distinct ranks map to uniform distinct lexicographic k-sets."""
    masks = np.zeros(len(ranks), dtype=np.int32)
    for i in range(len(ranks)):
        r = ranks[i]
        p, rem = 0, k
        while rem > 0:
            c = table[d - 1 - p, rem - 1]
            if r < c:
                masks[i] |= 1 << p
                rem -= 1
            else:
                r -= c
            p += 1
    return masks


def leverage_sample(d, q, rng):
    sizes, caps, cnt, ws = _leverage_setup(d, q)
    masks, w = [], []
    hi = (1 << d) - 1
    table = _binom_table(d)
    for k, cap, n, weight in zip(sizes, caps, cnt, ws):
        if n == 0:
            continue
        if 2 * k == d:
            a = (_unrank(d - 1, k - 1, rng.choice(cap, n, replace=False), table)
                 | (1 << (d - 1)))
        elif n == cap:
            a = _all_masks(d, k)
        else:
            a = _unrank(d, k, rng.choice(cap, n, replace=False), table)
        masks.extend((a, hi ^ a))
        w.append(np.full(2 * n, weight))
    return np.concatenate(masks), np.concatenate(w)


@dataclass
class Plan:
    method: str
    groups: np.ndarray
    masks: np.ndarray   # Original-player mask indices; may repeat in permutation paths.
    aux: np.ndarray | None
    perms: np.ndarray | None = None


def build_plan(method, active, cap, rng):
    d = len(active)
    if cap >= (1 << d) - 2:
        kind, internal, aux, perms = 'exact', np.arange(1, (1 << d) - 1, dtype=np.int32), None, None
    elif method == 'permutation':
        kind = method
        p = np.array([rng.permutation(d) for _ in range(cap // (2 * (d - 1)))], dtype=np.int32)
        perms = np.concatenate([p, p[:, ::-1]])
        internal = np.cumsum(1 << perms[:, :-1], axis=1, dtype=np.int32).ravel()
        aux = None
    else:
        kind, perms = method, None
        sampler = kernel_sample if method == 'kernel' else leverage_sample
        internal, w = sampler(d, cap, rng)
        aux = np.column_stack([mask_bits(internal, d), w])
    original = np.asarray(mask_bits(internal, d) @ (1 << active), dtype=np.int32)
    return Plan(kind, active, original, aux, perms)


def fit_plan(plan, values, endpoint, d_total):
    d = len(plan.groups)
    base, pred = endpoint
    phi = np.zeros(d_total, dtype=np.float64)
    if d == 0:
        return phi, -1
    if plan.method == 'exact':
        v = np.concatenate(([base], values, [pred]))
        phi[plan.groups] = enumerate_shap(v, d, interior_edge_weights(d))
        return phi, -1
    if plan.method == 'permutation':
        p = plan.perms
        v = np.column_stack([np.full(len(p), base), values.reshape(len(p), d - 1), np.full(len(p), pred)])
        effects = np.empty(p.shape, dtype=np.float64)
        effects[np.arange(len(p))[:, None], p] = np.diff(v, axis=1)
        phi[plan.groups] = effects.mean(axis=0)
        return phi, -1
    z, w = plan.aux[:, :-1], np.sqrt(plan.aux[:, -1])
    avg = (pred - base) / d
    dz = z - z.mean(axis=1, keepdims=True)
    y = values - base - avg * z.sum(axis=1)
    sol, _, rank, _ = np.linalg.lstsq(dz * w[:, None], y * w, rcond=None)
    phi[plan.groups] = sol - sol.mean() + avg
    return phi, int(rank)


def stream(case, budget_index, method_index, rep, timing=False):
    # Independent streams within a case/method/budget. Using identical streams across
    # models pairs the method draws when the source-feature game shape is identical.
    seq = np.random.SeedSequence([SOLVER_SEED, case, budget_index, method_index, rep, int(timing)])
    return np.random.default_rng(seq)
