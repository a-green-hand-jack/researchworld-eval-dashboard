"""Stochastic Shapley-value estimators that read a coalition payoff table.

`v` is the length-2^d table of one instance (index = bitmask; see payoff.py).  Budget `m` is the number
of non-trivial coalitions evaluated (v(empty) and v(full) are always available and not counted),
the unit shap calls `nsamples`.  Each estimator returns phi_hat (d,) with sum(phi) = v(full) - v(empty).

  kernel   : Kernel SHAP as implemented in shap.KernelExplainer (paired sampling, enumeration of the
             most heavily weighted subset sizes while the budget allows, sampling of the rest,
             constrained weighted least squares).  `l1` = None: plain regression; "num_features(10)":
             shap>=0.4x default LARS pre-selection of 10 attributes.
  perm     : antithetic permutation sampling (forward + reversed permutations); m // (2(d-1)) pairs, each coalition
             visit paid for even when repeated (so fewer than m distinct coalitions), never capped at 2^d - 2.
  perm_eq  : the same sampler with the number of pairs chosen so that the expected number of distinct coalitions is m.
  leverage : Leverage SHAP (Musco & Witter, ICLR 2025), stratified variant: per size class s <= d/2 min(C(d,s), c) pairs
             (a coalition and its complement), small classes enumerated, others sampled uniformly without replacement
             inside the class, inverse-probability weights from the leverage score 1/C(d,|S|); budget m = evaluations.
"""
import warnings
from functools import lru_cache
from math import comb

import numpy as np

warnings.filterwarnings("ignore", module="sklearn.linear_model._least_angle")


@lru_cache(maxsize=None)
def masks_by_size(d):
    idx = np.arange(2 ** d, dtype=np.int64)
    pop = np.zeros(2 ** d, dtype=np.int8)
    for j in range(d):
        pop += ((idx >> j) & 1).astype(np.int8)
    return [idx[pop == s] for s in range(d + 1)]


def _bits(masks, d):
    return ((masks[:, None] >> np.arange(d)[None, :]) & 1).astype(np.float64)


def constrained_wls(Z, w, y, delta):
    """argmin_phi sum_i w_i (y_i - Z_i phi)^2  s.t.  sum(phi) = delta.  Z (n,d) in {0,1}.
    Minimum-norm least squares, so that an under-determined sample (very small budgets) still returns a value."""
    Zl = Z[:, -1]
    Zp = Z[:, :-1] - Zl[:, None]
    yp = y - Zl * delta
    sw = np.sqrt(w)
    sol = np.linalg.lstsq(sw[:, None] * Zp, sw * yp, rcond=None)[0]
    return np.concatenate([sol, [delta - sol.sum()]])


def _kernel_sample(rng, d, nsamples):
    """Port of the coalition sampling of shap.KernelExplainer.  Returns masks (int64), weights."""
    nsub = int(np.ceil((d - 1) / 2))
    npair = int(np.floor((d - 1) / 2))
    wv = np.array([(d - 1.0) / (i * (d - i)) for i in range(1, nsub + 1)])
    wv[:npair] *= 2
    wv /= wv.sum()
    rem = wv.copy()
    left = nsamples
    by = masks_by_size(d)
    full_masks, full_w = [], []
    nfull = 0
    full = (1 << d) - 1
    for s in range(1, nsub + 1):
        n_s = comb(d, s) * (2 if s <= npair else 1)
        if left * rem[s - 1] / n_s >= 1.0 - 1e-8:
            nfull += 1
            left -= n_s
            if rem[s - 1] < 1.0:
                rem /= (1 - rem[s - 1])
            w = wv[s - 1] / comb(d, s)
            if s <= npair:
                w /= 2.0
            ms = by[s]
            full_masks.append(ms)
            full_w.append(np.full(len(ms), w))
            if s <= npair:
                full_masks.append(full ^ ms)
                full_w.append(np.full(len(ms), w))
        else:
            break
    masks = np.concatenate(full_masks) if full_masks else np.zeros(0, dtype=np.int64)
    ws = np.concatenate(full_w) if full_w else np.zeros(0)
    nfixed = len(masks)
    left = nsamples - nfixed
    if nfull != nsub and left > 0:
        r = wv.copy()
        r[:npair] /= 2
        r = r[nfull:]
        r /= r.sum()
        ndraw = 4 * left
        sizes = rng.choice(len(r), ndraw, p=r) + nfull + 1
        orig = np.empty(ndraw, dtype=np.int64)
        for s in np.unique(sizes):
            sel = np.nonzero(sizes == s)[0]
            pool = by[s]
            orig[sel] = pool[rng.integers(0, len(pool), len(sel))]
        paired = sizes <= npair
        key = np.where(paired, np.minimum(orig, full ^ orig), orig)
        _, first, inv = np.unique(key, return_index=True, return_inverse=True)
        is_first = np.zeros(ndraw, dtype=bool)
        is_first[first] = True
        cost = np.where(is_first, np.where(paired, 2, 1), 0)
        cum = np.cumsum(cost)
        stop = int(np.searchsorted(cum, left, side="left"))  # first position reaching the budget
        stop = min(stop, ndraw - 1)
        keep = np.arange(ndraw) <= stop
        counts = np.bincount(inv[keep], minlength=len(first)).astype(float)
        fi = first[np.argsort(first)]
        # distinct units in order of first appearance, truncated at budget
        order = np.argsort(first)
        units_first = first[order]
        units_cnt = counts[order]
        ok = units_first <= stop
        units_first, units_cnt = units_first[ok], units_cnt[ok]
        um = orig[units_first]
        up = paired[units_first]
        total_cost = np.cumsum(np.where(up, 2, 1))
        over = total_cost > left
        add_m, add_w = [], []
        for mk, pr, c, ov in zip(um, up, units_cnt, over):
            add_m.append(mk)
            add_w.append(c)
            if pr and not ov:
                add_m.append(full ^ mk)
                add_w.append(c)
        if add_m:
            sm = np.array(add_m, dtype=np.int64)
            sw = np.array(add_w, dtype=float)
            weight_left = wv[nfull:].sum()
            sw *= weight_left / sw.sum()
            masks = np.concatenate([masks, sm])
            ws = np.concatenate([ws, sw])
    return masks, ws


def kernel_shap(v, d, m, rng, l1=None):
    v0, vN = float(v[0]), float(v[(1 << d) - 1])
    masks, w = _kernel_sample(rng, d, min(m, 2 ** d - 2))
    Z = _bits(masks, d)
    y = v[masks].astype(np.float64) - v0
    delta = vN - v0
    if l1 is not None:
        from sklearn.linear_model import lars_path
        s = Z.sum(1)
        w_aug = np.hstack((w * (d - s), w * s))
        sq = np.sqrt(w_aug)
        y_aug = np.hstack((y, y - delta)) * sq
        Z_aug = sq[:, None] * np.vstack((Z, Z - 1))
        r = int(l1[len("num_features("):-1])
        keep = np.asarray(lars_path(Z_aug, y_aug, max_iter=r)[1])
        phi = np.zeros(d)
        if len(keep) == 0:
            return phi
        y2 = y - Z[:, keep[-1]] * delta
        Zt = Z[:, keep[:-1]] - Z[:, [keep[-1]]]
        A = Zt.T @ (w[:, None] * Zt)
        b = Zt.T @ (w * y2)
        sol = np.linalg.solve(A, b) if len(keep) > 1 else np.zeros(0)
        phi[keep[:-1]] = sol
        phi[keep[-1]] = delta - sol.sum()
        return phi
    return constrained_wls(Z, w, y, delta)


def permutation_shap(v, d, m, rng):
    """Antithetic permutation sampling; one forward+reverse pair costs 2(d-1) evaluations."""
    v0, vN = float(v[0]), float(v[(1 << d) - 1])
    P = max(1, m // (2 * (d - 1)))
    perms = np.argsort(rng.random((P, d)), axis=1)
    phi = np.zeros(d)
    full = (1 << d) - 1
    for order in (perms, perms[:, ::-1]):
        bits = (1 << order).astype(np.int64)
        pref = np.cumsum(bits, axis=1)                       # coalition after adding t-th feature
        vals = np.empty((P, d + 1))
        vals[:, 0] = v0
        vals[:, d] = vN
        vals[:, 1:d] = v[pref[:, :d - 1]]
        marg = vals[:, 1:] - vals[:, :-1]
        for p in range(P):
            phi[order[p]] += marg[p]
    return phi / (2 * P)


def _leverage_sample(d, m, rng):
    """Coalitions and weights of Leverage SHAP with the stratified (deterministic-count) pair sampling of the reference
    implementation: per size class s <= d/2 the number of sampled pairs is min(C(d,s), c), c chosen so that the
    classes together use m evaluations; small classes are enumerated, larger ones are sampled uniformly without
    replacement within the class (a pair = a coalition and its complement)."""
    m = min(m, 2 ** d - 2)
    full = (1 << d) - 1
    binom = np.array([comb(d, s) for s in range(d + 1)], dtype=float)
    lo, hi = 0.0, float(binom.max())
    for _ in range(100):  # solve sum_s min(C(d,s), 2c) = m
        c2 = (lo + hi) / 2
        if np.minimum(binom[1:d], c2).sum() < m:
            lo = c2
        else:
            hi = c2
    c2 = hi
    by = masks_by_size(d)
    masks, ws = [], []
    for s in range(1, d // 2 + 1):
        k = int(round(min(binom[s], c2)))
        if 2 * s == d:  # middle size: pairs inside one size class
            npairs = int(round(k / 2))
            pool = by[s]
            canon = pool[pool < (full ^ pool)]
            k_use = min(npairs, len(canon))
            if k_use == 0:
                continue
            sel = canon[rng.choice(len(canon), k_use, replace=False)]
            pr = k_use / len(canon)
            sel_all = np.concatenate([sel, full ^ sel])
            masks.append(sel_all)
            ws.append(np.full(len(sel_all), (d - 1.0) / (s * (d - s) * binom[s]) / pr))
        else:
            k = min(k, len(by[s]))
            if k == 0:
                continue
            sel = by[s][rng.choice(len(by[s]), k, replace=False)]
            pr = k / binom[s]
            wt = (d - 1.0) / (s * (d - s) * binom[s]) / pr
            masks.append(np.concatenate([sel, full ^ sel]))
            ws.append(np.full(2 * k, wt))
    return np.concatenate(masks), np.concatenate(ws)


def leverage_shap(v, d, m, rng):
    v0, vN = float(v[0]), float(v[(1 << d) - 1])
    masks, ws = _leverage_sample(d, m, rng)
    Z = _bits(masks, d)
    return constrained_wls(Z, ws, v[masks].astype(np.float64) - v0, vN - v0)


def perm_expected_distinct(d, P):
    """Expected number of distinct non-trivial coalitions visited by P antithetic permutations (forward + reversed): a
    size-s coalition is a prefix of the forward or of the reversed permutation with probability 2/C(d,s) (exclusive events)."""
    s = np.arange(1, d)
    c = np.array([comb(d, int(t)) for t in s], dtype=float)
    return float(np.sum(c * (1.0 - np.power(np.clip(1.0 - 2.0 / c, 0.0, 1.0), P))))


def perm_pairs_equal_distinct(d, m):
    """Number of antithetic pairs whose expected number of distinct coalitions is closest to m (m is capped at 95% of
    the 2^d - 2 non-trivial coalitions, which the sampler can only approach)."""
    target = min(m, 0.95 * (2 ** d - 2))
    hi = max(1, m // (2 * (d - 1)))
    while perm_expected_distinct(d, hi) < target:
        hi *= 2
    lo = max(1, hi // 2)
    while lo < hi:                      # smallest P with E >= target, then the nearer of P and P - 1
        mid = (lo + hi) // 2
        if perm_expected_distinct(d, mid) >= target:
            hi = mid
        else:
            lo = mid + 1
    if lo > 1 and target - perm_expected_distinct(d, lo - 1) < perm_expected_distinct(d, lo) - target:
        lo -= 1
    return lo


def permutation_shap_equal_distinct(v, d, m, rng):
    """Antithetic permutation sampling with the number of pairs chosen so that the expected number of *distinct*
    coalitions evaluated equals m (the budget unit of the Kernel SHAP and Leverage SHAP samplers, which evaluate each
    coalition once)."""
    return permutation_shap(v, d, 2 * (d - 1) * perm_pairs_equal_distinct(d, m), rng)


def realised_cost(est, d, m, rng):
    """(model evaluations paid, distinct non-trivial coalitions) of one run of `est` at budget m (no payoff table needed)."""
    full = (1 << d) - 1
    if est in ("kernel", "kernel_l1"):
        masks, _ = _kernel_sample(rng, d, min(m, 2 ** d - 2))
        return len(masks), len(np.unique(masks))
    if est == "leverage":
        masks, _ = _leverage_sample(d, m, rng)
        return len(masks), len(np.unique(masks))
    P = max(1, m // (2 * (d - 1))) if est == "perm" else perm_pairs_equal_distinct(d, m)
    perms = np.argsort(rng.random((P, d)), axis=1)
    pref = []
    for order in (perms, perms[:, ::-1]):
        pref.append(np.cumsum((1 << order).astype(np.int64), axis=1)[:, :d - 1].ravel())
    return 2 * P * (d - 1), len(np.unique(np.concatenate(pref)))


ESTIMATORS = {
    "kernel": lambda v, d, m, rng: kernel_shap(v, d, m, rng),
    "perm": permutation_shap,
    "leverage": leverage_shap,
    "kernel_l1": lambda v, d, m, rng: kernel_shap(v, d, m, rng, l1="num_features(10)"),
    "perm_eq": permutation_shap_equal_distinct,      # appended last: the order fixes the random streams of the others
}
