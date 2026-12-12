"""Fixed-cap interventional SHAP estimators; all receive the identical coalition oracle."""
from dataclasses import dataclass
from functools import lru_cache
from math import comb

import numpy as np
from scipy.linalg import lstsq
from sklearn.linear_model import lars_path

METHODS = ('kernel', 'leverage', 'permutation', 'kernel10')
CAPS = (40, 80, 160, 320, 640)  # interior masks; shared endpoints are additional
RUNS = 24


@dataclass
class Plan:
    masks: np.ndarray
    weights: np.ndarray | None = None
    orders: np.ndarray | None = None
    slots: int = 0
    exact: bool = False


@lru_cache(None)
def bits(d):
    return 1 << np.arange(d, dtype=np.int32)


def indicators(masks, d):
    return (masks[:, None] & bits(d)) != 0


@lru_cache(None)
def layers(d):
    masks = np.arange(1, (1 << d) - 1, dtype=np.int32)
    count = np.bitwise_count(masks.astype(np.uint32))
    return tuple(masks[count == s] for s in range(1, d))


@lru_cache(None)
def kernel_design(d, cap):
    sizes = np.arange(1, d//2+1)
    paired = sizes * 2 != d
    mass = (1 + paired.astype(int)) / (sizes * (d-sizes))
    mass /= mass.sum()
    nmask = [len(layers(d)[s-1]) * (1 + int(p)) for s,p in zip(sizes, paired)]
    fixed, weights = [], []
    left = cap
    l = 0
    for i, (s, n) in enumerate(zip(sizes, nmask)):
        if left * mass[i] / mass[i:].sum() < n * (1-1e-8):
            break
        fixed.extend(layers(d)[s-1])
        if paired[i]:
            fixed.extend(layers(d)[d-s-1])
        weights.extend([mass[i]/n]*n)
        left -= n
        l += 1
    p = mass[l:] / (1 + paired[l:])
    cdf = np.cumsum(p/p.sum()) if left else np.array([])
    return np.array(fixed, np.int32), np.asarray(weights), sizes[l:], paired[l:], mass[l:].sum(), cdf, left


def kernel_plan(d, cap, rng):
    # Port of SHAP 0.51 optimized sampling: deterministic outer layers, then
    # multiplicity-weighted random sizes and complements. The pending-sample
    # loop continues rather than returning short when a batch exhausts draws.
    fixed, w, sizes, paired, mass, cdf, left = kernel_design(d, cap)
    remaining = left
    counted = {}
    complement = (1 << d) - 1
    pool = [layers(d)[s-1] for s in sizes]
    while remaining:
        u = rng.random((2, max(16, 4*remaining)))
        ids = np.minimum(np.searchsorted(cdf, u[0]), len(pool)-1)
        for i, f in zip(ids, u[1]):
            z = int(pool[i][int(f*len(pool[i]))])
            prev = counted.get(z, 0)
            counted[z] = prev + 1
            remaining -= prev == 0
            if remaining and paired[i]:
                zc = complement ^ z
                prevc = counted.get(zc, 0)
                counted[zc] = prevc + 1
                remaining -= prevc == 0
            if not remaining:
                break
    if not left:
        return Plan(fixed, w, slots=cap)
    wc = np.fromiter(counted.values(), dtype=float)
    return Plan(np.r_[fixed, np.fromiter(counted, dtype=np.int32)], np.r_[w, mass*wc/wc.sum()], slots=cap)


@lru_cache(None)
def leverage_design(d, cap):
    # Musco & Witter Eq. 12 and deterministic per-size counts (Sec. 3.2).
    sizes = np.arange(1, d//2+1)
    pairs = [layers(d)[s-1] if s*2 != d else layers(d)[s-1][layers(d)[s-1] < 1 << (d-1)]
             for s in sizes]
    count = np.asarray([len(p) for p in pairs])
    capacity = np.asarray([comb(d, int(s)) for s in sizes])
    scale = count/capacity
    lo, hi = 0., float(capacity.max())
    for _ in range(50):
        mid = (lo + hi)/2
        if np.minimum(count, scale*mid).sum() < cap//2:
            lo = mid
        else:
            hi = mid
    mu = np.minimum(count, scale*hi)
    take = np.floor(mu + 1e-10).astype(int)
    if gap := cap//2 - take.sum():
        assert gap > 0
        indices = np.argsort(-(mu-take), kind='stable')
        take[indices[:gap]] += 1
    assert np.all(take <= count) and take.sum() == cap//2
    # Actual within-stratum inclusion probability after rounding, rather than
    # pre-round Bernoulli probability. No empty strata at the chosen caps.
    assert np.all(take > 0)
    w = 1/(sizes * (d-sizes) * capacity) * count / take
    return pairs, take, np.repeat(w, take)


def leverage_plan(d, cap, rng):
    pairs, take, w = leverage_design(d, cap)
    z = np.concatenate([rng.choice(pool, size=n, replace=False) for pool,n in zip(pairs,take)])
    return Plan(np.r_[z, ((1 << d) - 1) ^ z], np.r_[w,w], slots=cap)


def permutation_plan(d, cap, rng):
    n = cap//(2*(d-1))
    assert n > 0
    order = np.argsort(rng.random((n,d)), axis=-1)
    fwd = np.cumsum(bits(d)[order], axis=-1)[:, :-1]
    rev = ((1 << d) - 1) ^ fwd[:, ::-1]
    return Plan(np.concatenate([fwd, rev]).ravel(), orders=np.concatenate([order, order[:,::-1]]), slots=2*n*(d-1))


def make_plan(method, d, cap, rng):
    if cap >= (1 << d)-2:
        return Plan(np.arange(1, (1 << d)-1, dtype=np.int32), slots=(1 << d)-2, exact=True)
    return {'kernel':kernel_plan, 'leverage':leverage_plan, 'permutation':permutation_plan}[method](d, cap, rng)


@lru_cache(None)
def shapley_weights(d):
    return np.array([1/(d*comb(d-1,s)) for s in range(d)])


def exact_from_values(v):
    d = len(v).bit_length()-1
    assert len(v) == (1 << d)
    z = np.arange(len(v), dtype=np.int32)
    w = shapley_weights(d)[np.bitwise_count(z[:-1].astype(np.uint32))]
    out = []
    for j in bits(d):
        left = z[z & j == 0]
        out.append(np.sum((v[left | j]-v[left])*w[left]))
    return np.array(out)


def constrained_fit(z, w, offset, delta):
    d = z.shape[1]
    z0 = z.mean(axis=1)
    sw = np.sqrt(w/w.max())
    a = sw[:,None]*(z-z0[:,None])
    b = sw*(offset-delta*z0)
    x, _, rank, _ = lstsq(a, b, cond=1e-10, lapack_driver='gelsy', check_finite=False)
    return x-x.mean()+delta/d, rank == d-1


def solve(plan, values, v0, v1, d, nselect=None):
    if plan.exact:
        return exact_from_values(np.r_[v0, values, v1]), True
    if plan.orders is not None:
        path = values.reshape(-1,d-1)
        dv = np.diff(np.column_stack([np.full(len(path),v0),path,np.full(len(path),v1)]), axis=-1)
        return np.bincount(plan.orders.ravel(), weights=dv.ravel(), minlength=d)/len(path), True
    z = indicators(plan.masks, d).astype(float)
    delta = v1 - v0
    y = values-v0
    if nselect is None:
        return constrained_fit(z, plan.weights, y, delta)
    # SHAP 0.51 num_features(10): weighted augmented LARS support selection,
    # followed by constrained, unpenalized refit on selected features.
    s = z.sum(axis=1)
    sw = np.sqrt(np.r_[plan.weights*(d-s), plan.weights*s])
    target = np.r_[y, y-delta]*sw
    aug = sw[:,None]*np.r_[z,z-1]
    _, support, _ = lars_path(aug, target, max_iter=nselect)
    phi = np.zeros(d)
    if not support:
        return phi, False
    phi[support], ok = constrained_fit(z[:,support], plan.weights, y, delta)
    return phi, ok
