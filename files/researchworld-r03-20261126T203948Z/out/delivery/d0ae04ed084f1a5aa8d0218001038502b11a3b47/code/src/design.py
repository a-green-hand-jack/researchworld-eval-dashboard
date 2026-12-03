"""Benchmark-selection rules (use history information only). Each returns an ordering of candidate column indices;
the first k entries are the selected set of size k (nested)."""
import numpy as np
import scipy.linalg as sla


def order_random(cand, rng):
    return list(rng.permutation(cand))


def order_greedy_A(W, psi, cand, T, kmax=None, cost=None):
    """Greedy A-optimal design: each step adds the candidate that most reduces the summed posterior variance of the
    targets' latent part, sum_{j in T} w_j' P w_j, P = (I + sum_S w w'/psi)^-1 (standardised scale, unweighted).
    cost (aligned with W's rows): cost-aware variant, the step maximises variance reduction per unit cost."""
    r = W.shape[1]
    P = np.eye(r)
    cand = list(cand)
    kmax = len(cand) if kmax is None else kmax
    WT = W[T]
    out = []
    avail = np.ones(len(cand), bool)
    Wc = W[cand]
    for _ in range(kmax):
        V = Wc @ P  # |C| x r  (P symmetric)
        den = psi[cand] + (V * Wc).sum(1)
        gain = ((WT @ V.T) ** 2).sum(0) / den
        if cost is not None: gain = gain / cost[cand]
        gain[~avail] = -np.inf
        j = int(np.argmax(gain))
        out.append(cand[j]); avail[j] = False
        v = V[j]
        P = P - np.outer(v, v) / den[j]
    return out


def order_highvar(W, psi, cand, kmax=None):
    """Uncertainty sampling: each step adds the candidate with the largest current predictive variance of its latent
    signal, w' P w (target-agnostic; the 'highest variance' heuristic of GP sensor placement)."""
    r = W.shape[1]
    P = np.eye(r)
    cand = list(cand)
    kmax = len(cand) if kmax is None else kmax
    avail = np.ones(len(cand), bool)
    Wc = W[cand]
    out = []
    for _ in range(kmax):
        V = Wc @ P
        q = (V * Wc).sum(1)
        s = np.where(avail, q, -np.inf)
        j = int(np.argmax(s))
        out.append(cand[j]); avail[j] = False
        P = P - np.outer(V[j], V[j]) / (psi[cand[j]] + q[j])
    return out


def order_qr(Zc, cand):
    """Column subset selection by pivoted QR on the completed standardised history (candidates only)."""
    _, _, piv = sla.qr(Zc[:, cand], pivoting=True, mode='economic')
    return [cand[i] for i in piv]


def order_wrapper(Zr, cand, T, folds, alpha_frac=0.05, kmax=None):
    """Wrapper greedy: forward selection minimising the group-K-fold ridge error of the targets T from the selected
    columns, on the rows Zr (complete history rows, standardised; folds = family folds). alpha = alpha_frac * n.
    Uses fold-wise Gram matrices so that each candidate costs K small solves."""
    n = Zr.shape[0]
    alpha = alpha_frac * n
    Y = Zr[:, T]
    cand = list(cand)
    kmax = len(cand) if kmax is None else kmax
    G = Zr.T @ Zr; XY = Zr.T @ Y
    parts = []
    for f in np.unique(folds):
        te = folds == f
        Xt = Zr[te]
        parts.append((Xt, Y[te], G - Xt.T @ Xt, XY - Xt.T @ Y[te]))
    S, out = [], []
    rem = list(cand)
    for _ in range(kmax):
        best, bj = np.inf, None
        for c in rem:
            cols = S + [c]
            I = alpha * np.eye(len(cols))
            e = 0.0
            for Xt, Yt, Gt, XYt in parts:
                B = np.linalg.solve(Gt[np.ix_(cols, cols)] + I, XYt[cols])
                e += ((Yt - Xt[:, cols] @ B) ** 2).sum()
            if e < best:
                best, bj = e, c
        S.append(bj); out.append(bj); rem.remove(bj)
    return out
