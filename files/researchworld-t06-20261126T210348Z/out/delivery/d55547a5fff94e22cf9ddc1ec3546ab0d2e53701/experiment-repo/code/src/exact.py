"""Exhaustive minimum attack size on tiny instances (calibration E0).

Enumerates every multiset of actions of total size k (k = 1, 2, ...), refits each candidate
exactly (batched damped Newton, same model/ridge as btlib) and returns the first k at which some
candidate reverses the pair (Delta < 0)."""
import itertools, math
import numpy as np
from scipy.special import expit
import btlib as B

MAX_CANDIDATES = 40_000_000     # exhaustive enumeration cap per k (memory); beyond it the instance is censored


def compositions(k, A):
    """All length-A nonnegative integer vectors summing to k (stars and bars)."""
    if A == 1:
        return np.array([[k]], dtype=np.int16)
    comb = np.array(list(itertools.combinations(range(k + A - 1), A - 1)), dtype=np.int16)
    pad = np.concatenate([np.full((len(comb), 1), -1, np.int16), comb,
                          np.full((len(comb), 1), k + A - 1, np.int16)], axis=1)
    return (pad[:, 1:] - pad[:, :-1] - 1).astype(np.int16)


def batch_delta(P, a, b, Cs, beta0, iters=30):
    """Delta after refit for each candidate count array Cs (Bn,K,3)."""
    X = P.X; lam = P.ridge
    Bn = Cs.shape[0]
    N = Cs.sum(2); S = Cs[:, :, 0] + 0.5 * Cs[:, :, 2]
    beta = np.tile(beta0, (Bn, 1))
    for _ in range(iters):
        p = expit(beta @ X.T)
        g = (S - N * p) @ X - lam * beta
        w = N * p * (1 - p)
        H = np.einsum('bk,kd,ke->bde', w, X, X) + np.diag(lam) + 1e-12 * np.eye(P.D)
        step = np.linalg.solve(H, g[..., None])[..., 0]
        step = np.clip(step, -2, 2)
        beta = beta + step
    return beta[:, a] - beta[:, b]


def exact_min(P, a, b, budget="delete", kmax=8, chunk=200000):
    names = list(B.BUDGETS[budget]); acts = [B.BUDGETS[budget][n] for n in names]
    A = len(acts) * P.K
    beta0 = P.fit()
    avail = np.array([[np.inf if s is None else P.C[k, s] for (s, d) in acts] for k in range(P.K)]).reshape(-1)
    use = np.where(avail > 0)[0]                      # actions with something to act on
    for k in range(1, kmax + 1):
        if math.comb(k + len(use) - 1, len(use) - 1) > MAX_CANDIDATES:
            return None                               # too many candidates: reported as censored
        cs = compositions(k, len(use))
        cs = cs[(cs <= avail[use][None, :]).all(1)]
        comp = np.zeros((len(cs), A), np.int16); comp[:, use] = cs
        best = np.inf
        for s in range(0, len(comp), chunk):
            cc = comp[s:s + chunk].reshape(-1, P.K, len(acts))
            Cs = np.broadcast_to(P.C, (cc.shape[0],) + P.C.shape).copy()
            for n, (src, dst) in enumerate(acts):
                if src is not None: Cs[:, :, src] -= cc[:, :, n]
                if dst is not None: Cs[:, :, dst] += cc[:, :, n]
            dl = batch_delta(P, a, b, Cs, beta0)
            best = min(best, dl.min())
        if best < -B.EPS:
            return k
    return None
