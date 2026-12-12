"""Randomised Shapley estimators simulated on a tabulated game v (length 2^d, bit i = feature i in S).

Because v(S) is deterministic for a trained model and fixed background, a run of a coalition-sampling
estimator is a function of the sampled coalitions only; sampling from the table is therefore the same
computation as calling the model, and an estimator at budget m is the prefix of its own iid pair stream.

Two stream types (each pair costs 2 distinct evaluations, resp. 2(d-1) for a permutation pair, plus v(empty), v(N)):
  ks_stream   paired kernel-weighted coalition sampling (size ~ 1/(s(d-s)), uniform subset, + complement),
              from which two estimators are formed on the same samples:
                 'ks'    empirical-A least squares (what KernelSHAP/shap fits: weighted regression on the sample)
                 'ks_cl' exact-A estimator of Covert & Lee (2021) (unbiased)
  perm_stream antithetic permutation sampling (forward + reverse path), the 'perm' estimator.
"""
import numpy as np
from numba import njit

# ---------------------------------------------------------------- kernel quantities


def kernel_probs(d):
    s = np.arange(1, d)
    p = 1.0 / (s * (d - s))
    return p / p.sum()


def exact_A(d):
    p = kernel_probs(d)
    s = np.arange(1, d)
    off = (p * s * (s - 1)).sum() / (d * (d - 1))
    A = np.full((d, d), off)
    np.fill_diagonal(A, 0.5)
    return A


def cl_linear_map(d):
    """phi_cl = M @ bhat + c * (v(N)-v(0)), exact-A constrained estimator."""
    A = exact_A(d)
    Ai = np.linalg.inv(A)
    one = np.ones(d)
    denom = one @ Ai @ one
    M = Ai - np.outer(Ai @ one, one @ Ai) / denom
    c = Ai @ one / denom
    return M, c


# ---------------------------------------------------------------- numba streams


@njit(cache=True)
def _ks_stream(v, d, pcum, prefixes, seed):
    """Returns cumulative sums at the given prefixes (numbers of pairs, ascending):
    U (P,d): sum of u_pair ; Z (P,d,d): sum of pair-averaged z z^T ; UU (P,d,d): sum of u u^T."""
    np.random.seed(seed)
    P = len(prefixes)
    U = np.zeros((P, d)); Z = np.zeros((P, d, d)); UU = np.zeros((P, d, d))
    u = np.zeros(d); cu = np.zeros(d); cz = np.zeros((d, d)); cuu = np.zeros((d, d))
    arr = np.arange(d)
    full = (1 << d) - 1
    v0 = v[0]
    nmax = prefixes[P - 1]
    pi = 0
    zin = np.zeros(d, dtype=np.int64)
    for n in range(1, nmax + 1):
        r = np.random.random()
        s = 1
        while s < d - 1 and r > pcum[s - 1]:
            s += 1
        for i in range(d):
            arr[i] = i; zin[i] = 0
        m1 = 0
        for i in range(s):
            j = i + int(np.random.random() * (d - i))
            t = arr[i]; arr[i] = arr[j]; arr[j] = t
            m1 |= 1 << arr[i]
            zin[arr[i]] = 1
        m2 = full ^ m1
        d1 = v[m1] - v0; d2 = v[m2] - v0
        for i in range(d):
            u[i] = 0.5 * (d1 * zin[i] + d2 * (1 - zin[i]))
        for i in range(d):
            cu[i] += u[i]
        for i in range(d):
            for j in range(d):
                cz[i, j] += 0.5 * (zin[i] * zin[j] + (1 - zin[i]) * (1 - zin[j]))
                cuu[i, j] += u[i] * u[j]
        while pi < P and prefixes[pi] == n:
            U[pi] = cu; Z[pi] = cz; UU[pi] = cuu
            pi += 1
    return U, Z, UU


@njit(cache=True)
def _perm_stream(v, d, prefixes, seed):
    np.random.seed(seed)
    P = len(prefixes)
    U = np.zeros((P, d)); UU = np.zeros((P, d, d))
    u = np.zeros(d); cu = np.zeros(d); cuu = np.zeros((d, d))
    perm = np.arange(d)
    nmax = prefixes[P - 1]
    pi = 0
    for n in range(1, nmax + 1):
        for i in range(d - 1, 0, -1):
            j = int(np.random.random() * (i + 1))
            t = perm[i]; perm[i] = perm[j]; perm[j] = t
        for i in range(d):
            u[i] = 0.0
        idx = 0; prev = v[0]
        for k in range(d):
            idx |= 1 << perm[k]
            cur = v[idx]
            u[perm[k]] += 0.5 * (cur - prev)
            prev = cur
        idx = 0; prev = v[0]
        for k in range(d - 1, -1, -1):
            idx |= 1 << perm[k]
            cur = v[idx]
            u[perm[k]] += 0.5 * (cur - prev)
            prev = cur
        for i in range(d):
            cu[i] += u[i]
        for i in range(d):
            for j in range(d):
                cuu[i, j] += u[i] * u[j]
        while pi < P and prefixes[pi] == n:
            U[pi] = cu; UU[pi] = cuu
            pi += 1
    return U, UU


# ---------------------------------------------------------------- estimates from cumulative sums


def _phi_ks(Ucum, Zcum, n, dv, d):
    """empirical-A constrained least squares from cumulative sums over n pairs (n array (P,))."""
    n_ = n[:, None]
    b = Ucum / n_
    A = Zcum / n_[:, :, None]
    Ai = np.linalg.pinv(A, rcond=1e-10, hermitian=True)
    one = np.ones(d)
    Aib = np.einsum("pij,pj->pi", Ai, b)
    Ai1 = Ai @ one
    den = Ai1 @ one
    lam = (Aib @ one - dv) / den
    return Aib - lam[:, None] * Ai1


def _phi_cl(Ucum, n, dv, M, c):
    return (Ucum / n[:, None]) @ M.T + dv * c[None, :]


def _se_cov(UUcum, Ucum, n, Mmat):
    """in-run SE of the mean-type estimator phi = Mmat @ ubar (+const): sqrt(diag(M C M^T)/n) with C the
    sample covariance of the pair statistic u from the run's own pairs."""
    n_ = n[:, None, None].astype(float)
    mean = Ucum / n[:, None]
    C = (UUcum - n_ * mean[:, :, None] * mean[:, None, :]) / np.maximum(n_ - 1, 1)
    var = np.einsum("ij,pjk,ik->pi", Mmat, C, Mmat) / n[:, None]
    return np.sqrt(np.maximum(var, 0.0)), C


def pairs_for_budget(est, m, d):
    if est == "perm":
        return max((m - 2) // (2 * (d - 1)), 0)
    return max((m - 2) // 2, 0)


def realized_budget(est, n, d):
    return 2 + n * (2 * (d - 1) if est == "perm" else 2)


def run_estimators(v, d, budgets, seed, which=("ks", "ks_cl", "perm")):
    """One repeat (one seed) of every requested estimator at each nominal budget.
    Returns dict est -> dict(phi (B,d), h1 (B,d), h2 (B,d), se (B,d) or None, n (B,)); rows with n==0 are NaN.
    h1/h2: estimates from the first/second half of the run's own pairs (in-run split)."""
    out = {}
    pcum = np.cumsum(kernel_probs(d))
    dv = v[-1] - v[0]
    M, c = cl_linear_map(d)
    for grp in ("ks", "perm"):
        ests = [e for e in which if (e == "perm") == (grp == "perm")]
        if not ests:
            continue
        key = "perm" if grp == "perm" else "ks"
        ns = np.array([pairs_for_budget(key, m, d) for m in budgets])
        half = ns // 2
        pref = np.unique(np.concatenate([ns[ns > 0], half[half > 0]])).astype(np.int64)
        if len(pref) == 0:
            continue
        if grp == "ks":
            U, Z, UU = _ks_stream(v, d, pcum, pref, seed)
        else:
            U, UU = _perm_stream(v, d, pref, seed)
        pos = {int(p): i for i, p in enumerate(pref)}
        for e in ests:
            B = len(budgets)
            res = dict(phi=np.full((B, d), np.nan), h1=np.full((B, d), np.nan), h2=np.full((B, d), np.nan),
                       se=np.full((B, d), np.nan), n=ns.copy())

            def est_from(Ucum, Zcum, UUcum, n):
                if e == "ks":
                    return _phi_ks(Ucum, Zcum, n, dv, d), None
                if e == "ks_cl":
                    phi = _phi_cl(Ucum, n, dv, M, c)
                    se, _ = _se_cov(UUcum, Ucum, n, M)
                    return phi, se
                phi = Ucum / n[:, None]
                se, _ = _se_cov(UUcum, Ucum, n, np.eye(d))
                return phi, se
            ok = np.where(ns > 0)[0]
            ii = np.array([pos[int(ns[k])] for k in ok])
            Zc = Z if grp == "ks" else None
            phi, se = est_from(U[ii], Zc[ii] if Zc is not None else None, UU[ii], ns[ok])
            res["phi"][ok] = phi
            if se is not None:
                res["se"][ok] = se
            ok2 = np.where(half > 0)[0]
            ok2 = np.array([k for k in ok2 if ns[k] > half[k]], dtype=int)
            if len(ok2):
                i1 = np.array([pos[int(half[k])] for k in ok2]); i2 = np.array([pos[int(ns[k])] for k in ok2])
                n1 = half[ok2]; n2 = ns[ok2] - half[ok2]
                p1, _ = est_from(U[i1], Zc[i1] if Zc is not None else None, UU[i1], n1)
                p2, _ = est_from(U[i2] - U[i1], (Zc[i2] - Zc[i1]) if Zc is not None else None, UU[i2] - UU[i1], n2)
                res["h1"][ok2] = p1; res["h2"][ok2] = p2
            out[e] = res
    return out
