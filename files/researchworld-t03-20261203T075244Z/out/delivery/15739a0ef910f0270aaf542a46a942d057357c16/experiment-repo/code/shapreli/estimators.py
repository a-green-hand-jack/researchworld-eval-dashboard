"""Stochastic Shapley estimators written against a value-function oracle.

An estimator is split in two steps so that the (expensive) value function can be
tabulated or evaluated on demand:

    design = make_design(name, d, m, rng)      # which coalitions to evaluate (+ how to combine)
    phi    = design.estimate(y, v0, vN)        # y[k] = v(design.masks[k]);  v0=v(empty), vN=v(full)

Budget m = number of *distinct* non-trivial coalitions (neither empty nor full) whose value
is evaluated (each costs |background| model calls).  `design.n_eval` is the number actually used.
If m >= 2^d - 2 every estimator that enumerates returns the exact value.
"""
import itertools
import sys
import os
from math import comb

import numpy as np
from scipy.special import comb as binom

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "third_party"))
from leverageshap_sampling import CoalitionSampler  # noqa: E402  (vendored, MIT)

EST_NAMES = ["kernel", "kernel_unbiased", "leverage", "permutation", "mc"]


class Design:
    def __init__(self, masks, estimate):
        self.masks = masks  # (K, d) bool, distinct, non-trivial
        self.estimate = estimate
        self.n_eval = len(masks)


def _wls_constrained(Z, w, y, v0, vN):
    """Shapley-kernel WLS with sum(phi) = vN - v0 (as in shap's KernelExplainer.solve)."""
    return _wls_operator(Z, w)(y, v0, vN)


def _wls_operator(Z, w):
    """Estimator y -> phi for a fixed design. The solution is the minimum-norm one (pseudoinverse, as shap does for
    singular designs): at small m the sampled design can be rank-deficient, where a normal-equations solve returns
    ~1e15-sized garbage instead of raising."""
    Zf = Z.astype(float)
    last = Zf[:, -1]
    X = Zf[:, :-1] - last[:, None]
    sw = np.sqrt(w)
    Pinv = np.linalg.pinv(sw[:, None] * X, rcond=1e-9) * sw[None, :]  # (d-1, K)

    def est(y, v0, vN):
        T = vN - v0
        phi = Pinv @ ((y - v0) - last * T)
        return np.append(phi, T - phi.sum())
    return est


# --------------------------------------------------------------------------- KernelSHAP (shap-style)
_enum_cache = {}


def _kernel_enum(d, n_full):
    """Masks and weights of all subset sizes < n_full+1 enumerated (shap's scheme)."""
    key = (d, n_full)
    if key in _enum_cache:
        return _enum_cache[key]
    n_sizes = int(np.ceil((d - 1) / 2.0))
    n_paired = int(np.floor((d - 1) / 2.0))
    wv = np.array([(d - 1.0) / (i * (d - i)) for i in range(1, n_sizes + 1)])
    wv[:n_paired] *= 2
    wv /= wv.sum()
    masks, ws = [], []
    for s in range(1, n_full + 1):
        w = wv[s - 1] / comb(d, s)
        if s <= n_paired:
            w /= 2.0
        for inds in itertools.combinations(range(d), s):
            mk = np.zeros(d, bool)
            mk[list(inds)] = True
            masks.append(mk)
            ws.append(w)
            if s <= n_paired:
                masks.append(~mk)
                ws.append(w)
    out = (np.array(masks, bool).reshape(-1, d), np.array(ws, float))
    _enum_cache[key] = out
    return out


def kernel_design(d, m, rng):
    """Port of shap.KernelExplainer's coalition sampling (nsamples=m, l1_reg off)."""
    max_samples = 2 ** d - 2 if d <= 30 else 2 ** 30
    m = min(m, max_samples)
    n_sizes = int(np.ceil((d - 1) / 2.0))
    n_paired = int(np.floor((d - 1) / 2.0))
    wv = np.array([(d - 1.0) / (i * (d - i)) for i in range(1, n_sizes + 1)])
    wv[:n_paired] *= 2
    wv /= wv.sum()
    n_full, left = 0, m
    rem = wv.copy()
    for s in range(1, n_sizes + 1):
        nsub = comb(d, s) * (2 if s <= n_paired else 1)
        if left * rem[s - 1] / nsub >= 1.0 - 1e-8:
            n_full += 1
            left -= nsub
            if rem[s - 1] < 1.0:
                rem = rem / (1 - rem[s - 1])
        else:
            break
    em, ew = _kernel_enum(d, n_full) if n_full > 0 else (np.zeros((0, d), bool), np.zeros(0))
    masks, ws = [em], [ew]
    if n_full != n_sizes:
        samples_left = m - len(em)
        rw = wv.copy()
        rw[:n_paired] /= 2
        rw = rw[n_full:]
        rw = rw / rw.sum()
        sizes = rng.choice(len(rw), 4 * samples_left + 8, p=rw) + n_full + 1
        used = {}
        rm, rwt = [], []
        pos = 0
        while samples_left > 0 and pos < len(sizes):
            s = sizes[pos]
            pos += 1
            mk = np.zeros(d, bool)
            mk[rng.permutation(d)[:s]] = True
            key = mk.tobytes()
            new = key not in used
            if new:
                used[key] = len(rm)
                samples_left -= 1
                rm.append(mk)
                rwt.append(1.0)
            else:
                rwt[used[key]] += 1.0
            if samples_left > 0 and s <= n_paired:
                cm = ~mk
                if new:
                    samples_left -= 1
                    rm.append(cm)
                    rwt.append(1.0)
                else:
                    rwt[used[key] + 1] += 1.0
        if rm:
            rwt = np.array(rwt)
            weight_left = wv[n_full:].sum()
            rwt *= weight_left / rwt.sum()
            masks.append(np.array(rm, bool))
            ws.append(rwt)
    Z = np.concatenate(masks)
    w = np.concatenate(ws)
    return Design(Z, _wls_operator(Z, w))


# --------------------------------------------------------------------------- unbiased KernelSHAP (Covert & Lee 2021)
_A_cache = {}


def _kernel_moments(d):
    if d in _A_cache:
        return _A_cache[d]
    k = np.arange(1, d)
    p = 1.0 / (k * (d - k))
    p /= p.sum()
    off = np.sum(p * k * (k - 1) / (d * (d - 1)))
    A = np.full((d, d), off)
    np.fill_diagonal(A, 0.5)
    Ainv = np.linalg.inv(A)
    one = np.ones(d)
    _A_cache[d] = (p, A, Ainv, one @ Ainv @ one)
    return _A_cache[d]


def kernel_unbiased_design(d, m, rng):
    """Unbiased KernelSHAP with paired sampling: i.i.d. paired draws from the Shapley-kernel
    size distribution, A = E[zz^T] in closed form, until m distinct coalitions are evaluated."""
    if m >= 2 ** d - 2 and d <= 12:
        return exact_design(d)
    p, A, Ainv, s11 = _kernel_moments(d)
    sizes_all = np.arange(1, d)
    seen = {}
    rows = []  # index into masks for each sample (with repetition)
    masks = []
    n_dist = 0
    while n_dist + 2 <= m:
        B = max(1, (m - n_dist) // 2)
        ks = rng.choice(sizes_all, B, p=p)
        for k in ks:
            mk = np.zeros(d, bool)
            mk[rng.permutation(d)[:k]] = True
            key = mk.tobytes()
            if key not in seen:
                if n_dist + 2 > m:
                    continue
                seen[key] = len(masks)
                masks.append(mk)
                masks.append(~mk)
                seen[(~mk).tobytes()] = len(masks) - 1
                n_dist += 2
            rows.append(seen[key])
            rows.append(seen[(~mk).tobytes()])
    Z = np.array(masks, bool)
    idx = np.array(rows)

    def est(y, v0, vN):
        Zs = Z[idx].astype(float)
        b = (Zs * (y[idx] - v0)[:, None]).mean(0)
        Ab = Ainv @ b
        lam = (Ab.sum() - (vN - v0)) / s11
        return Ab - lam * Ainv.sum(1)
    return Design(Z, est)


# --------------------------------------------------------------------------- Leverage SHAP (authors' sampler)
def leverage_design(d, m, rng):
    if m < 6:
        m = 6
    seed = int(rng.integers(2 ** 31 - 1))
    sampler = CoalitionSampler(n_players=d, sampling_weights=np.ones(d - 1), pairing_trick=True, random_state=seed)
    sampler.sample(m + 2)
    C = sampler._sampled_coalitions_matrix
    probs = sampler._sampled_coalitions_probability
    sizes = C.sum(1)
    keep = (sizes > 0) & (sizes < d)
    Z, pr, sz = C[keep], probs[keep], sizes[keep]
    reg_w = 1.0 / (binom(d, sz) * sz * (d - sz))
    kw = reg_w / pr
    P = np.eye(d) - np.ones((d, d)) / d

    def est(y, v0, vN):
        ya = (y - v0) - (vN - v0) * sz / d
        WT = Z.T * kw
        Atb = P @ WT @ ya
        AtA = P @ WT @ Z @ P
        return np.linalg.lstsq(AtA, Atb, rcond=None)[0] + (vN - v0) / d
    return Design(Z, est)


# --------------------------------------------------------------------------- permutation sampling (antithetic)
def permutation_design(d, m, rng, n_pairs=None):
    """Antithetic permutation sampling; stops once m distinct coalitions are evaluated, or (validation against shap's
    PermutationExplainer, which budgets in permutations) after exactly n_pairs permutation + reversed-permutation pairs."""
    seen = {}
    masks = []
    paths = []  # per permutation: (perm, idx of d-1 prefix coalitions)
    while True:
        perm = rng.permutation(d)
        pair = []
        newm = {}
        for p in (perm, perm[::-1]):
            mk = np.zeros(d, bool)
            idxs = []
            for j in range(d - 1):
                mk = mk.copy()
                mk[p[j]] = True
                key = mk.tobytes()
                if key not in seen and key not in newm:
                    newm[key] = (len(masks) + len(newm), mk)
                idxs.append(key)
            pair.append((p, idxs))
        if n_pairs is None and len(seen) + len(newm) > m and paths:
            break
        for key, (i, mk) in newm.items():
            seen[key] = i
            masks.append(mk)
        for p, idxs in pair:
            paths.append((p, np.array([seen[k] for k in idxs])))
        if (n_pairs is None and len(seen) >= m) or (n_pairs is not None and len(paths) >= 2 * n_pairs):
            break
    Z = np.array(masks, bool).reshape(-1, d)

    def est(y, v0, vN):
        phi = np.zeros(d)
        for p, ix in paths:
            vals = np.concatenate([[v0], y[ix], [vN]])
            phi[p] += np.diff(vals)
        return phi / len(paths)
    return Design(Z, est)


# --------------------------------------------------------------------------- plain Monte Carlo (Strumbelj-Kononenko)
def mc_design(d, m, rng):
    seen = {}
    masks = []
    recs = []  # per round, per feature: (idx_without, idx_with)  (-2 = empty, -1 = full)

    def get(mk):
        s = int(mk.sum())
        if s == 0:
            return -2  # v0
        if s == d:
            return -1  # vN
        key = mk.tobytes()
        if key in new:
            return new[key][0]
        if key not in seen:
            new[key] = (len(masks) + len(new), mk)
            return new[key][0]
        return seen[key]

    while True:
        new = {}
        rr = []
        for i in range(d):
            perm = rng.permutation(d)
            pos = int(np.where(perm == i)[0][0])
            mk = np.zeros(d, bool)
            mk[perm[:pos]] = True
            a = get(mk)
            mk2 = mk.copy()
            mk2[i] = True
            b = get(mk2)
            rr.append((a, b))
        if len(seen) + len(new) > m and recs:
            break
        for key, (i, mk) in new.items():
            seen[key] = i
            masks.append(mk)
        recs.append(rr)
        if len(seen) >= m:
            break
    Z = np.array(masks, bool).reshape(-1, d)
    R = np.array(recs)  # (rounds, d, 2)

    def est(y, v0, vN):
        yy = np.concatenate([y, [v0, vN]])  # index -2 -> v0, -1 -> vN
        a = yy[R[:, :, 0]]
        b = yy[R[:, :, 1]]
        return (b - a).mean(0)
    return Design(Z, est)


# --------------------------------------------------------------------------- exact
def exact_design(d):
    allm = ((np.arange(1, 2 ** d - 1)[:, None] >> np.arange(d)) & 1).astype(bool)
    k = allm.sum(1)
    w = 1.0 / (comb_vec(d, k) * k * (d - k))  # Shapley kernel up to a constant
    return Design(allm, _wls_operator(allm, w))


def comb_vec(d, k):
    return binom(d, k)


DESIGNS = {
    "kernel": kernel_design,
    "kernel_unbiased": kernel_unbiased_design,
    "leverage": leverage_design,
    "permutation": permutation_design,
    "mc": mc_design,
}


def make_design(name, d, m, rng):
    return DESIGNS[name](d, m, rng)
