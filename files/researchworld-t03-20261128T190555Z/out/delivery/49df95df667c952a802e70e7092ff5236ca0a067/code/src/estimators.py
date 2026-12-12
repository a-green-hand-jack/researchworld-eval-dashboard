"""Shapley estimators on a Game. Each returns dict(phi, se, n_coal, ...). 'budget' m = number of sampled coalitions
(each costs |B| model evaluations), so cost in model evaluations = (m + 2)*|B| approx; game.n_evals is authoritative.

- unbiased_kernelshap: Covert & Lee (2021) unbiased KernelSHAP (known A), paired sampling, plug-in SE.
- permutation_antithetic: forward+reverse permutation passes, plug-in SE across permutations.
"""
import numpy as np


def _kernel_size_probs(d):
    k = np.arange(1, d)
    w = 1.0 / (k * (d - k))
    return w / w.sum()


def _A_matrix(d):
    """E[s s^T] under the Shapley-kernel coalition distribution (Covert & Lee 2021)."""
    k = np.arange(1, d)
    p = _kernel_size_probs(d)
    diag = 0.5  # E[s_i]
    off = np.sum(p * k * (k - 1) / (d * (d - 1)))
    A = np.full((d, d), off); np.fill_diagonal(A, diag)
    return A


def _constrained_solve(A, b, total):
    """argmin ... s.t. sum phi = total; b may be [d] or [d, n]."""
    Ainv = np.linalg.pinv(A, hermitian=True)  # pinv: the estimated-A variant is rank-deficient at tiny budgets
    Ai1 = Ainv @ np.ones(A.shape[0])
    Aib = Ainv @ b
    return Aib - np.outer(Ai1, (Aib.sum(0) - total)) / Ai1.sum() if b.ndim == 2 else \
        Aib - Ai1 * (Aib.sum() - total) / Ai1.sum()


def sample_paired_coalitions(d, n_pairs, rng):
    p = _kernel_size_probs(d)
    sizes = rng.choice(np.arange(1, d), size=n_pairs, p=p)
    S = np.zeros((n_pairs, d), bool)
    for i, k in enumerate(sizes):
        S[i, rng.choice(d, k, replace=False)] = True
    return S


def unbiased_kernelshap(game, m, rng):
    d = game.d
    npairs = max(2, m // 2)
    S = sample_paired_coalitions(d, npairs, rng)
    vs, vc = game.v(S), game.v(~S)
    # per-pair contribution to b: 0.5*(s (v(s)-v0) + (1-s)(v(sc)-v0))
    bi = 0.5 * (S * (vs - game.v0)[:, None] + (~S) * (vc - game.v0)[:, None])  # [n,d]
    A = _A_matrix(d); total = game.vN - game.v0
    phi = _constrained_solve(A, bi.mean(0), total)
    # phi is affine in b: per-pair contributions c_i = M bi_i, plug-in SE
    M = _constrained_solve(A, np.eye(d), 0.0)  # linear part: columns = solve for unit b (total=0)
    C = bi @ M.T
    se = C.std(0, ddof=1) / np.sqrt(npairs)
    return dict(phi=phi, se=se, n_coal=2 * npairs)


def permutation_antithetic(game, m, rng):
    """Each permutation costs 2(d-1) new coalition values (forward and reverse passes share the end points)."""
    d = game.d
    nperm = max(2, m // (2 * (d - 1)))
    contrib = np.zeros((nperm, d))
    for t in range(nperm):
        pi = rng.permutation(d)
        # forward: prefixes of pi; reverse: prefixes of reversed pi
        for order, sgn in ((pi, 0), (pi[::-1], 1)):
            S = np.zeros((d - 1, d), bool)
            for i in range(1, d):
                S[i - 1, order[:i]] = True
            vals = np.concatenate([[game.v0], game.v(S), [game.vN]])
            contrib[t, order] += 0.5 * np.diff(vals)
    phi = contrib.mean(0)
    se = contrib.std(0, ddof=1) / np.sqrt(nperm)
    return dict(phi=phi, se=se, n_coal=nperm * 2 * (d - 1))


def leverage_shap(game, m, rng):
    """Leverage SHAP (Musco & Witter, ICLR 2025, Alg. 1/2), deterministic-count variant ("released implementation"):
    paired sampling without replacement with inclusion prob min(1, 2c*l_z), l_z = 1/C(d,|z|); rows reweighted by
    w(|z|)/p; least squares on the projected system. m = target number of coalition evaluations (>= d)."""
    from math import comb
    from itertools import combinations
    d = game.d
    m = int(max(m, d))
    target_rows = m - 2
    C = np.array([comb(d, s) for s in range(1, d)], float)
    lo, hi = 0.0, float(C.max())
    for _ in range(200):  # binary search c: sum_s min(C_s, 2c) = target_rows
        c = (lo + hi) / 2
        if np.minimum(C, 2 * c).sum() < target_rows: lo = c
        else: hi = c
    c = hi
    half = d // 2
    raw = {}
    for s in range(1, half + 1):
        n_pairs_avail = comb(d, s) // (2 if 2 * s == d else 1)
        raw[s] = (n_pairs_avail, n_pairs_avail * min(1.0, 2 * c / comb(d, s)))
    k = {s: int(np.floor(v[1])) for s, v in raw.items()}
    need = int(round(target_rows / 2)) - sum(k.values())
    for s in sorted(raw, key=lambda s: -(raw[s][1] - np.floor(raw[s][1]))):
        if need <= 0: break
        if k[s] < raw[s][0]: k[s] += 1; need -= 1
    Zs, ws = [], []
    for s in range(1, half + 1):
        navail = raw[s][0]
        if k[s] == 0: continue
        if k[s] >= navail:
            if comb(d, s) > 5_000_000: raise ValueError("too many to enumerate")
            sets = [np.array(t) for t in combinations(range(d), s)]
            if 2 * s == d: sets = [t for t in sets if 0 in t]
        else:
            seen = set(); sets = []
            while len(sets) < k[s]:
                t = tuple(sorted(rng.choice(d, s, replace=False)))
                if 2 * s == d and 0 not in t: continue
                if t not in seen: seen.add(t); sets.append(np.array(t))
        pfrac = min(1.0, len(sets) / navail)
        kw = (d - 1) / (s * (d - s) * comb(d, s))
        for t in sets:
            z = np.zeros(d, bool); z[t] = True
            Zs += [z, ~z]; ws += [kw / pfrac] * 2
    Z = np.array(Zs); W = np.array(ws)
    y = game.v(Z) - game.v0
    total = game.vN - game.v0
    b = y - total / d * Z.sum(1)
    P = np.eye(d) - np.ones((d, d)) / d
    sw = np.sqrt(W)[:, None]
    x, *_ = np.linalg.lstsq(sw * (Z.astype(float) @ P), sw[:, 0] * b, rcond=None)
    phi = x - x.mean() + total / d
    return dict(phi=phi, se=None, n_coal=len(Z))


def kernelshap_regression(game, m, rng):
    """Covert & Lee (2021) paired-sampling KernelSHAP with *estimated* A (the variant `shapreg` runs by default),
    with a delta-method (influence function) plug-in SE computed from the same samples."""
    d = game.d
    npairs = max(2, m // 2)
    S = sample_paired_coalitions(d, npairs, rng)
    vs, vc = game.v(S), game.v(~S)
    Sf, Cf = S.astype(float), (~S).astype(float)
    bi = 0.5 * (Sf * (vs - game.v0)[:, None] + Cf * (vc - game.v0)[:, None])        # [n,d]
    Ai = 0.5 * (Sf[:, :, None] * Sf[:, None, :] + Cf[:, :, None] * Cf[:, None, :])  # [n,d,d]
    A, b = Ai.mean(0), bi.mean(0)
    total = game.vN - game.v0
    phi = _constrained_solve(A, b, total)
    M = _constrained_solve(A, np.eye(d), 0.0)           # affine map linearization wrt b (total fixed)
    # influence: dphi = M (db - dA phi) - (correction for the constraint through A^{-1}1 is handled by delta method numerically)
    resid = bi - np.einsum("nij,j->ni", Ai, phi)          # [n,d]
    # constrained-solution influence: phi = A^-1 (b - 1*lam), lam=(1'A^-1 b - total)/(1'A^-1 1) -> derivative wrt (A,b)
    Ainv = np.linalg.pinv(A, hermitian=True); one = np.ones(d)
    Ai1 = Ainv @ one; den = one @ Ai1
    # lam = (one' Ainv b - total)/den ; phi = Ainv (b - lam one)
    # d phi = Ainv (db - dlam one - dA phi); dlam = (one' Ainv (db - dA phi))/den - ... (the 'den' term cancels at the solution)
    G = Ainv - np.outer(Ai1, Ai1) / den                   # projects out the constraint direction
    C = resid @ G.T
    se = C.std(0, ddof=1) / np.sqrt(npairs)
    return dict(phi=phi, se=se, n_coal=2 * npairs)


def permutation_antithetic_fast(game, nperm, rng, block=64):
    """Same estimator as `permutation_antithetic` (forward + reverse pass of each random permutation, plug-in SE over
    permutations) but with all coalitions of a block of permutations evaluated in one batch; used for references."""
    d = game.d
    contrib = np.zeros((nperm, d))
    done = 0
    while done < nperm:
        pb = min(block, nperm - done)
        perms = np.argsort(rng.random((pb, d)), axis=1)                  # [pb,d]
        rank = np.argsort(perms, axis=1)                                 # position of feature j in perm
        t = np.arange(1, d)[None, :, None]
        Sf = rank[:, None, :] < t                                        # [pb,d-1,d] prefixes of the permutation
        Sr = (d - 1 - rank)[:, None, :] < t                              # prefixes of the reversed permutation
        vf = game.v(Sf.reshape(-1, d)).reshape(pb, d - 1)
        vr = game.v(Sr.reshape(-1, d)).reshape(pb, d - 1)
        for S_v, order in ((vf, perms), (vr, perms[:, ::-1])):
            vals = np.concatenate([np.full((pb, 1), game.v0), S_v, np.full((pb, 1), game.vN)], axis=1)
            inc = 0.5 * np.diff(vals, axis=1)                            # [pb,d]; inc[:,t] goes to feature order[:,t]
            np.put_along_axis(contrib[done:done + pb], order, np.take_along_axis(contrib[done:done + pb], order, 1) + inc, 1)
        done += pb
    return dict(phi=contrib.mean(0), se=contrib.std(0, ddof=1) / np.sqrt(nperm), n_coal=nperm * 2 * (d - 1))
