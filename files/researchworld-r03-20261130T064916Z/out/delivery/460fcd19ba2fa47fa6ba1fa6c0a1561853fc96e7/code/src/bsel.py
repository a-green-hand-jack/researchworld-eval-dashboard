"""Benchmark-subset selectors (module bsel).  All see history data only (never the test models' scores) except `oracle`.

Context `ctx` (dict): Xh (M,N) standardised history (NaN allowed), fa (fitted FA), cover (N,) fraction of models
with a score (from the mask), cost (N,) positive costs, cand (indices selectable), targets (indices or None = the
complement of S, the default), rng.
Every selector is a function  sel(ctx, k) -> list of k column indices (ordered)."""
import numpy as np
from scipy.linalg import qr


def _cand(ctx):
    if ctx.get("cand") is not None:
        return np.asarray(ctx["cand"])
    return np.arange(ctx["fa"].L.shape[0] if ctx.get("Xh") is None else ctx["Xh"].shape[1])


def random_sel(ctx, k):
    c = _cand(ctx)
    return list(ctx["rng"].choice(c, size=min(k, len(c)), replace=False))


def covered_sel(ctx, k):
    c = _cand(ctx)
    o = np.argsort(-ctx["cover"][c], kind="stable")
    return list(c[o[:k]])


def variance_sel(ctx, k):
    """largest raw-score variance (ctx['raw_var']), the 'most informative-looking' benchmark"""
    c = _cand(ctx)
    return list(c[np.argsort(-ctx["raw_var"][c], kind="stable")[:k]])


def _corr(Xh):
    X = np.where(np.isnan(Xh), 0.0, Xh)  # history is standardised; missing -> 0 (mean) for a quick pairwise correlation
    C = np.corrcoef(X.T)
    return np.nan_to_num(C)


def centrality_sel(ctx, k):
    c = _cand(ctx)
    C = np.abs(_corr(ctx["Xh"]))
    cen = (C.sum(1) - 1) / (C.shape[0] - 1)
    return list(c[np.argsort(-cen[c], kind="stable")[:k]])


def kmedoids_sel(ctx, k, n_init=8, iters=30):
    """k-medoids (alternating) on 1-|corr| restricted to candidates; the medoids are the selection."""
    c = _cand(ctx)
    D = 1 - np.abs(_corr(ctx["Xh"]))[np.ix_(c, c)]
    n = len(c)
    k = min(k, n)
    rng = ctx["rng"]
    best, bcost = None, np.inf
    for _ in range(n_init):
        med = rng.choice(n, k, replace=False)
        for _ in range(iters):
            lab = D[:, med].argmin(1)
            new = med.copy()
            for q in range(k):
                idx = np.where(lab == q)[0]
                if len(idx):
                    new[q] = idx[D[np.ix_(idx, idx)].sum(1).argmin()]
            if (np.sort(new) == np.sort(med)).all():
                break
            med = new
        cost = D[:, med].min(1).sum()
        if cost < bcost:
            best, bcost = med.copy(), cost
    return list(c[best])


def pivqr_sel(ctx, k):
    c = _cand(ctx)
    X = np.where(np.isnan(ctx["Xh"]), 0.0, ctx["Xh"])[:, c]
    _, _, piv = qr(X, pivoting=True, mode="economic")
    return list(c[piv[:k]])


def leverage_sel(ctx, k, rank=None):
    """top-k rank-r leverage scores (deterministic variant of Cohen et al. ridge leverage sampling)."""
    c = _cand(ctx)
    X = np.where(np.isnan(ctx["Xh"]), 0.0, ctx["Xh"])[:, c]
    r = rank or max(1, ctx["fa"].r)
    _, _, vt = np.linalg.svd(X, full_matrices=False)
    lev = (vt[:r] ** 2).sum(0)
    return list(c[np.argsort(-lev, kind="stable")[:k]])


def greedy_ridge_sel(ctx, k, lam=1.0):
    """Forward selection (Das-Kempe style): add the benchmark whose set minimises the leave-one-out squared error of a ridge
    predictor of the remaining benchmarks, on the history models (closed-form LOO via the hat matrix)."""
    Xh = ctx["Xh"]
    X = np.where(np.isnan(Xh), 0.0, Xh)  # history standardised: mean-fill
    M, N = X.shape
    c = list(_cand(ctx))
    tg = ctx.get("targets")
    S = []
    for _ in range(min(k, len(c))):
        best, bj = np.inf, None
        for j in c:
            if j in S:
                continue
            Sj = S + [j]
            A = X[:, Sj]
            G = np.linalg.inv(A.T @ A + lam * np.eye(len(Sj)))
            H = A @ G @ A.T
            T = np.setdiff1d(np.arange(N), Sj) if tg is None else np.asarray(tg)
            R = X[:, T] - H @ X[:, T]
            loo = R / (1 - np.diag(H))[:, None]
            e = (loo ** 2).mean()
            if e < best:
                best, bj = e, j
        S.append(bj)
    return S


def _gains_state(fa, W):
    return None


def greedy_aopt_sel(ctx, k, mode="all", cost_aware=False):
    """Greedy variance reduction on the fitted factor model.
    mode 'all':  weights W = L'L (all-benchmark latent weight; the idea's criterion f_W)
    mode 'comp': objective sum_{j not in S} l_j' P_S l_j   (the actual predicted latent error of the complement)
    mode 'group': W = L_T' L_T for the fixed target set ctx['targets']
    mode 'D': D-optimal  1/2 logdet(I + L_S' Psi^-1 L_S)
    cost_aware: gain per unit cost."""
    fa = ctx["fa"]
    L, psi = fa.L, fa.psi
    N, r = L.shape
    c = [int(j) for j in _cand(ctx)]
    cost = ctx.get("cost") if cost_aware else None
    P = np.eye(r)
    S = []
    if r == 0:
        return random_sel(ctx, k)
    if mode == "all":
        W = L.T @ L
    elif mode == "group":
        W = L[ctx["targets"]].T @ L[ctx["targets"]]
    for _ in range(min(k, len(c))):
        best, bj = -np.inf, None
        rest = [j for j in c if j not in S]
        Lj = L[rest]
        PL = Lj @ P  # (n, r)
        denom = psi[rest] + np.einsum("jr,jr->j", PL, Lj)
        if mode in ("all", "group"):
            PWP = P @ W @ P
            gain = np.einsum("jr,rs,js->j", Lj, PWP, Lj) / denom
        elif mode == "D":
            gain = 0.5 * np.log1p(np.einsum("jr,jr->j", PL, Lj) / psi[rest])
        elif mode == "comp":
            # f(S) = sum_{i not in S} l_i' P_S l_i ; evaluate each candidate j: P' = P - P l l' P / d, drop j from the sum
            allj = np.setdiff1d(np.arange(N), S)
            Q = L[allj].T @ L[allj]  # sum over currently-unselected
            base = np.trace(Q @ P)
            # after adding j: tr((Q - l_j l_j') P') ;  P' = P - (P l)(P l)'/d
            PL_ = PL
            t1 = np.trace(Q @ P)
            quad = np.einsum("jr,rs,js->j", PL_, Q, PL_) / denom  # (Pl)' Q (Pl) / d
            lPl = np.einsum("jr,jr->j", PL_, Lj)
            # tr((Q - l l') (P - u u'/d)),  u = P l
            new = t1 - quad - lPl + (lPl ** 2) / denom
            gain = t1 - new
        if cost is not None:
            gain = gain / cost[rest]
        bj = rest[int(np.argmax(gain))]
        S.append(bj)
        l = L[bj]
        u = P @ l
        P = P - np.outer(u, u) / (psi[bj] + l @ u)
    return S


def oracle_sel(ctx, k):
    """Upper bound: greedy forward selection on the *test* models' true scores with the FA predictor (ctx['Xtest'])."""
    fa, Xt = ctx["fa"], ctx["Xtest"]
    N = Xt.shape[1]
    S = []
    c = list(_cand(ctx))
    for _ in range(min(k, len(c))):
        best, bj = np.inf, None
        for j in c:
            if j in S:
                continue
            Sj = S + [j]
            T = np.setdiff1d(np.arange(N), Sj)
            e = ((fa.predict(Xt[:, Sj], Sj)[:, T] - Xt[:, T]) ** 2).mean()
            if e < best:
                best, bj = e, j
        S.append(bj)
    return S


def brute_force_sel(ctx, k, objective="comp"):
    """Exhaustive optimum of the model-based objective over k-subsets of the candidates (small N, k only)."""
    import itertools
    fa = ctx["fa"]
    L, psi = fa.L, fa.psi
    N, r = L.shape
    c = [int(j) for j in _cand(ctx)]
    best, bS = np.inf, None
    for S in itertools.combinations(c, k):
        S = list(S)
        P = fa.posterior_P(S)
        T = np.setdiff1d(np.arange(N), S)
        v = np.trace(L[T].T @ L[T] @ P) if objective == "comp" else -0.5 * np.linalg.slogdet(np.linalg.inv(P))[1]
        if v < best:
            best, bS = v, S
    return bS


SELECTORS = dict(random=random_sel, covered=covered_sel, variance=variance_sel, centrality=centrality_sel,
                 kmedoids=kmedoids_sel, pivqr=pivqr_sel, leverage=leverage_sel, greedy_ridge=greedy_ridge_sel,
                 aopt=lambda c, k: greedy_aopt_sel(c, k, "all"), aopt_comp=lambda c, k: greedy_aopt_sel(c, k, "comp"),
                 dopt=lambda c, k: greedy_aopt_sel(c, k, "D"),
                 aopt_group=lambda c, k: greedy_aopt_sel(c, k, "group"),
                 aopt_cost=lambda c, k: greedy_aopt_sel(c, k, "all", cost_aware=True),
                 aopt_comp_cost=lambda c, k: greedy_aopt_sel(c, k, "comp", cost_aware=True),
                 aopt_group_cost=lambda c, k: greedy_aopt_sel(c, k, "group", cost_aware=True),
                 cheapest=lambda c, k: list(np.asarray(_cand(c))[np.argsort(c["cost"][_cand(c)], kind="stable")[:k]]))
