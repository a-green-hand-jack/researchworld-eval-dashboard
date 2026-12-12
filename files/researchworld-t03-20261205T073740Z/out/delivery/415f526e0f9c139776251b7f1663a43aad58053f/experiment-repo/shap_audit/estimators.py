"""Hard-cap paired designs and efficiency-constrained fits."""
from dataclasses import dataclass
from functools import lru_cache
from math import comb

import numpy as np
from scipy.linalg import helmert

from .game import D_FLOOR, bits, design

METHODS = ('kernel', 'leverage', 'permutation')
SCORE_FLOOR = 1e-8


@lru_cache(None)
def pools(d):
    masks = np.arange(1, (1 << d) - 1, dtype=np.uint32)
    sizes = np.bitwise_count(masks)
    result = []
    for h in range(1, d // 2 + 1):
        in_size = sizes == h
        if 2 * h == d:
            in_size &= (masks & (1 << (d - 1))) == 0
        result.append(masks[in_size])
    return tuple(result)


@lru_cache(None)
def allocation(d, cap, method):
    """Round pair counts, not individual mask counts (valid even at midpoint)."""
    h = np.arange(1, d // 2 + 1, dtype=float)
    counts = np.array([len(pool) for pool in pools(d)])
    m = min(cap // 2, int(counts.sum()))
    if cap % 2 or m < len(counts):
        raise ValueError('Need even cap, at least one pair per stratum')
    if method == 'leverage':
        q = np.ones_like(h)
    elif method == 'kernel':
        q = 1 / (h * (d - h))
    else:
        raise ValueError(method)
    lo, hi = 0., max(counts / q)
    for _ in range(60):
        mid = (lo + hi) / 2
        if np.minimum(counts, mid * q).sum() < m:
            lo = mid
        else:
            hi = mid
    target = np.minimum(counts, hi * q)
    n = np.clip(np.floor(target).astype(int), 1, counts)
    while n.sum() < m:
        j = np.argmax(np.where(n < counts, target - n, -np.inf))
        n[j] += 1
    while n.sum() > m:
        j = np.argmax(np.where(n > 1, n - target, -np.inf))
        n[j] -= 1
    return n, counts


@dataclass
class Plan:
    method: str
    d: int
    cap: int
    masks: np.ndarray  # pairs-by-two for regression, paths-by-(d+1) for permutation
    permutation: np.ndarray | None = None
    strata: np.ndarray | None = None
    n: np.ndarray | None = None
    counts: np.ndarray | None = None

    def interior(self):
        return self.masks[:, 1:-1] if self.method == 'permutation' else self.masks

    def spend(self, bg_n=16):
        nominal = self.interior().size
        unique = len(np.unique(self.interior()))
        return nominal, unique, bg_n * (1 + unique) + 1


def plan(method, d, cap, generator):
    full = (1 << d) - 1
    if method == 'permutation':
        pairs = cap // (2 * (d - 1))
        if pairs < 1:
            raise ValueError('Cap cannot fit a complete pair of paths')
        forward = np.stack([generator.permutation(d) for _ in range(pairs)])
        orders = np.concatenate((forward, forward[:, ::-1]))
        traversed = np.cumsum(bits(d)[orders], axis=1, dtype=np.uint32)
        masks = np.column_stack((np.zeros(len(orders), dtype=np.uint32), traversed))
        return Plan(method, d, cap, masks, permutation=orders)
    n, counts = allocation(d, cap, method)
    selected = np.concatenate([pool[generator.choice(len(pool), k, replace=False)] for pool, k in zip(pools(d), n)])
    strata = np.repeat(np.arange(len(n)), n)
    return Plan(method, d, cap, np.column_stack((selected, selected ^ full)), strata=strata, n=n, counts=counts)


@lru_cache(None)
def basis(d):
    return helmert(d, full=False).T


@lru_cache(None)
def base_weights(d):
    return np.array([1 / (comb(d, h) * h * (d - h)) for h in range(1, d // 2 + 1)])


def solve(o, values, v0, v1, keep=None):
    """Weighted regression in a sum-zero subspace, with an exact efficiency offset."""
    if o.method == 'permutation':
        differences = np.diff(values, axis=1)
        phi = np.bincount(o.permutation.ravel(), weights=differences.ravel(), minlength=o.d) / len(o.permutation)
        return (phi, None) if np.isfinite(phi).all() else (None, None)
    masks = o.masks if keep is None else o.masks[keep]
    y = values if keep is None else values[keep]
    st = o.strata if keep is None else o.strata[keep]
    n = o.n if keep is None else np.bincount(st, minlength=len(o.n))
    if np.any(n == 0):
        return None, 0
    weights = np.repeat((base_weights(o.d) * o.counts / n)[st], 2)
    w = np.sqrt(weights / weights.mean())
    z = design(masks.ravel(), o.d).astype(float)
    center = (v1 - v0) / o.d
    a = (z @ basis(o.d)) * w[:, None]
    b = (y.ravel() - v0 - z.sum(axis=1) * center) * w
    try:
        coef, _, rank, _ = np.linalg.lstsq(a, b, rcond=None)
    except np.linalg.LinAlgError:
        return None, 0
    phi = center + basis(o.d) @ coef
    return (phi if rank == o.d - 1 and np.isfinite(phi).all() else None), int(rank)


def block_ids(o, generator, k=4):
    blocks = np.full(len(o.masks), -1, dtype=int)
    for h, (n, population) in enumerate(zip(o.n, o.counts)):
        if n == population:
            continue
        ids = generator.permutation(np.flatnonzero(o.strata == h))
        blocks[ids] = (np.arange(n) + int(generator.integers(k))) % k
    return blocks


def jackknife(o, values, v0, v1, generator):
    assigned = block_ids(o, generator)
    fits, ranks = zip(*(solve(o, values, v0, v1, assigned != k) for k in range(4)))
    if any(phi is None for phi in fits):
        return None, list(ranks), None
    a = np.stack(fits)
    sd = np.sqrt(3 / 4 * ((a - a.mean(axis=0))**2).sum(axis=0))
    return sd, list(ranks), a


def gap_and_norm(phi):
    mag = np.sort(np.abs(phi))[::-1]
    return float(mag[2] - mag[3]), max(float(mag.sum()), D_FLOOR)


def scores(phi, sd):
    if phi is None:
        return {'boundary': None, 'global': None, 'gap': None}
    gap, norm = gap_and_norm(phi)
    if sd is None:
        return {'boundary': None, 'global': None, 'gap': gap / norm}
    denom = float(sd.max()) + SCORE_FLOOR
    return {'boundary': gap / denom, 'global': float(np.ptp(phi)) / denom, 'gap': gap / norm}
