"""Benchmark selectors. Each returns an ordered list of column indices (prefixes are valid selections of size k)
or, for non-nested ones, a function of k. All use only the historical (training) matrix."""
import numpy as np
from scipy.linalg import qr


def random_order(N, rng):
    return list(rng.permutation(N))


def hub_order(C):
    """Rank benchmarks by mean absolute correlation with the others (most 'representative' first)."""
    s = (np.abs(C).sum(1) - 1) / (C.shape[0] - 1)
    return list(np.argsort(-s, kind="stable"))


def coverage_order(mask):
    """Most-reported benchmarks first (ties: column order)."""
    return list(np.argsort(-mask.sum(0), kind="stable"))


def qr_order(Zc):
    """Column-pivoted QR (Businger-Golub column subset selection) on the completed training matrix."""
    _, _, piv = qr(Zc, mode="economic", pivoting=True)
    return list(piv)


def kmedoids(C, k, n_iter=30):
    """Greedy-BUILD k-medoids on D = 1 - |corr|; returns k medoid indices."""
    D = 1 - np.abs(C)
    N = D.shape[0]
    med = [int(np.argmin(D.sum(1)))]
    while len(med) < k:
        cur = D[:, med].min(1)
        gain = np.array([np.maximum(cur - D[:, j], 0).sum() if j not in med else -1 for j in range(N)])
        med.append(int(np.argmax(gain)))
    for _ in range(n_iter):
        assign = np.argmin(D[:, med], 1)
        new = []
        for c in range(k):
            idx = np.flatnonzero(assign == c)
            if len(idx) == 0:
                new.append(med[c]); continue
            sub = D[np.ix_(idx, idx)].sum(1)
            new.append(int(idx[np.argmin(sub)]))
        if new == med:
            break
        med = new
    return med


def stratified(cats, k, rng):
    """Proportional allocation over benchmark categories (largest remainder, >=1 per category when k allows),
    then uniformly random within each category."""
    cats = np.asarray(cats)
    names = sorted(set(cats))
    sizes = np.array([(cats == c).sum() for c in names])
    k = min(k, len(cats))
    quota = np.zeros(len(names), int)
    if k >= len(names):
        quota += 1
    raw = sizes / sizes.sum() * k
    extra = k - quota.sum()
    # largest remainder on the remaining budget
    base = np.minimum(np.floor(raw).astype(int), sizes)
    quota = np.maximum(quota, base)
    while quota.sum() > k:
        quota[np.argmax(quota)] -= 1
    while quota.sum() < k:
        room = quota < sizes
        j = np.argmax(np.where(room, raw - quota, -np.inf)); quota[j] += 1
    out = []
    for c, q in zip(names, quota):
        out += list(rng.choice(np.flatnonzero(cats == c), size=q, replace=False))
    return out


def greedy_fa_opt(fa, kmax, cand=None, tmask=None):
    """Model-based greedy design: add the benchmark minimising the mean posterior excess variance
    (1/|T|) tr(P^-1 sum_{t in T} w_t w_t^T), P = I + sum_{s in S} w_s w_s^T / psi_s  (Bayesian V-optimal design).
    cand: boolean mask of benchmarks that may be selected; tmask: boolean mask of the benchmarks that count as
    targets (a selected target leaves the target set). Defaults: all / all."""
    W, psi = fa["W"], fa["psi"]
    N, r = W.shape
    cand = np.ones(N, bool) if cand is None else cand
    tmask = np.ones(N, bool) if tmask is None else tmask
    if r == 0:
        return list(np.flatnonzero(cand)[:kmax])
    A = W / np.sqrt(psi)[:, None]
    Pinv = np.eye(r); G = (W[tmask]).T @ W[tmask]; nT = int(tmask.sum())
    S = []
    for _ in range(min(kmax, int(cand.sum()) - 1)):
        U = A @ Pinv                                   # rows u_j = Pinv a_j
        den = 1 + np.einsum("ja,ja->j", U, A)
        tj = tmask.astype(float)
        Gj = G[None] - tj[:, None, None] * (W[:, :, None] * W[:, None, :])
        Pj = Pinv[None] - U[:, :, None] * U[:, None, :] / den[:, None, None]
        J = np.einsum("jab,jba->j", Pj, Gj) / np.maximum(nT - tj, 1)
        J[~cand] = np.inf; J[S] = np.inf
        j = int(np.argmin(J)); S.append(j)
        Pinv = Pj[j]; G = Gj[j]; nT -= int(tmask[j])
    return S


def greedy_emp(fa, Zc, obs, kmax, cand=None, tmask=None):
    """Empirical greedy design: add the benchmark minimising the mean squared error, over the rows of the
    matrix Zc (observed cells `obs` only), of the FA posterior-mean prediction of the benchmarks not selected.
    Zc is the completed matrix (used as the reveal values); with Zc = test matrix this is the oracle."""
    W, psi, mu = fa["W"], fa["psi"], fa["mu"]
    N, r = W.shape
    n = Zc.shape[0]
    cand = np.ones(N, bool) if cand is None else cand
    tmask = np.ones(N, bool) if tmask is None else tmask
    if r == 0:
        return list(np.flatnonzero(cand)[:kmax])
    A = W / np.sqrt(psi)[:, None]
    Y = (Zc - mu) / np.sqrt(psi)                      # n x N whitened reveals
    Pinv = np.eye(r); b = np.zeros((n, r)); S = []
    Mo = obs.astype(float); cnt = Mo.sum(0)
    X0 = np.where(obs, Zc, 0.0)
    for _ in range(min(kmax, int(cand.sum()) - 1)):
        m = b @ Pinv                                   # n x r  (Pinv symmetric)
        base = mu + m @ W.T
        R = np.where(obs, Zc - base, 0.0)
        U = A @ Pinv; den = 1 + np.einsum("ja,ja->j", U, A)
        WU = W @ U.T                                   # t x j
        Delta = (Y - m @ A.T) / den                    # n x j
        Qtj = R.T @ Delta
        Vtj = Mo.T @ (Delta ** 2)
        c_t = (R ** 2).sum(0)
        SSE_tj = c_t[:, None] - 2 * WU * Qtj + WU ** 2 * Vtj
        keep = np.repeat(tmask[:, None], N, 1)         # t a target, t not in S and t != j
        keep[S, :] = False; np.fill_diagonal(keep, False)
        num = np.where(keep, SSE_tj, 0).sum(0)
        dnm = np.where(keep, cnt[:, None], 0).sum(0)
        J = num / np.maximum(dnm, 1)
        J[~cand] = np.inf; J[S] = np.inf
        j = int(np.argmin(J)); S.append(j)
        Pinv = Pinv - np.outer(U[j], U[j]) / den[j]
        b = b + Y[:, [j]] * A[j][None]
    return S


def design_value(fa, S, T=None):
    """Model-implied mean excess error (z^2 units) of the Bayes predictor of the benchmarks T (default: all
    non-selected) given the selected set S."""
    W, psi = fa["W"], fa["psi"]
    N, r = W.shape
    T = np.setdiff1d(np.arange(N), S) if T is None else T
    Ws = W[S]
    P = np.eye(r) + Ws.T @ (Ws / psi[S, None])
    return float(np.trace(np.linalg.solve(P, W[T].T @ W[T])) / len(T))
