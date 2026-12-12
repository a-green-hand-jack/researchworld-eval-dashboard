"""Core numerics: factor-analysis fit, selectors, imputers, theory quantities.

Everything works in *standardised* units (columns centred/scaled with TRAINING rows only);
callers convert errors to score points with the training column std.
Notation: Z (n x N) standardised scores, S index array of selected (run) benchmarks,
T index array of target benchmarks, P index array of the candidate pool.
"""
import numpy as np
from scipy.linalg import qr

PSI_MIN = 0.05  # floor on the standardised noise variance in the factor model


# ----------------------------------------------------------------------------- factor model
def parallel_analysis(Z, rng, n_perm=30, q=95):
    """Effective rank r_hat: eigenvalues of the correlation matrix above the q-th percentile of
    column-permuted data (Horn). At least 1."""
    n, N = Z.shape
    ev = np.linalg.eigvalsh(np.corrcoef(Z, rowvar=False))[::-1]
    null = np.empty((n_perm, N))
    for b in range(n_perm):
        Zp = np.column_stack([rng.permutation(Z[:, j]) for j in range(N)])
        null[b] = np.linalg.eigvalsh(np.corrcoef(Zp, rowvar=False))[::-1]
    thr = np.percentile(null, q, axis=0)
    r = int(np.sum(ev > thr))
    return max(r, 1), ev


def fit_fa(Z, r, n_iter=300, tol=1e-6, psi_min=PSI_MIN):
    """Maximum-likelihood factor analysis y = B z + eps, eps ~ N(0, diag(psi)), by EM (dense data,
    columns already centred). Returns B (N x r), psi (N,)."""
    n, N = Z.shape
    C = Z.T @ Z / n
    w, V = np.linalg.eigh(C)
    idx = np.argsort(w)[::-1][:r]
    s2 = max(w[np.argsort(w)[::-1][r:]].mean(), 1e-3) if r < N else 1e-3
    B = V[:, idx] * np.sqrt(np.maximum(w[idx] - s2, 1e-3))
    psi = np.maximum(np.diag(C) - (B ** 2).sum(1), psi_min)
    ll_old = -np.inf
    for _ in range(n_iter):
        Bp = B / psi[:, None]
        Vz = np.linalg.inv(np.eye(r) + B.T @ Bp)            # posterior cov of z
        Ez = Z @ Bp @ Vz                                     # n x r
        Ezz = n * Vz + Ez.T @ Ez
        B = np.linalg.solve(Ezz, Ez.T @ Z).T                 # (Z^T Ez) Ezz^-1
        psi = np.maximum(np.diag(C) - (B * (Z.T @ Ez / n)).sum(1), psi_min)
        # log-lik up to constants
        Sg = B @ B.T + np.diag(psi)
        sign, ld = np.linalg.slogdet(Sg)
        ll = -0.5 * (ld + np.trace(np.linalg.solve(Sg, C)))
        if abs(ll - ll_old) < tol:
            break
        ll_old = ll
    return B, psi


def select_rank_cv(Ztr, P, T, rng, grid=(1, 2, 3, 4, 6, 8, 12), n_fold=4):
    """Rank of the factor model chosen on the TRAINING rows only: held-out training rows predict the
    fixed targets T from the whole pool P by the FA posterior mean; smallest CV error wins."""
    n = len(Ztr)
    folds = np.array_split(rng.permutation(n), n_fold)
    grid = [r for r in grid if r < min(len(P), n // 3)] or [1]
    err = np.zeros(len(grid))
    for f in folds:
        trn = np.setdiff1d(np.arange(n), f)
        for gi, r in enumerate(grid):
            B, psi = fit_fa(Ztr[trn], r, n_iter=100, tol=1e-4)
            S = np.asarray(P)[None]
            ctx = dict(B=B, psi=psi)
            pr = imp_fa(S, None, Ztr[f], T, ctx)[0]
            err[gi] += ((pr - Ztr[f][:, T]) ** 2).sum()
    return grid[int(np.argmin(err))]


def coherence(B, psi):
    """Whitened leverage coherence mu = (N/r) max_j l_j, l_j = b~_j^T (B~^T B~)^-1 b~_j."""
    Bt = B / np.sqrt(psi)[:, None]
    G = Bt.T @ Bt
    lev = np.einsum("jr,rs,js->j", Bt, np.linalg.inv(G), Bt)
    return B.shape[0] / B.shape[1] * lev.max(), lev


def t1_excess(B, psi, S, T):
    """Theory T1: expected squared error excess tr(B_T P_S B_T^T) of the Bayesian imputer (per target
    average = excess/|T|)."""
    r = B.shape[1]
    if len(S) == 0:
        P = np.eye(r)
    else:
        Bs = B[S] / np.sqrt(psi[S])[:, None]
        P = np.linalg.inv(np.eye(r) + Bs.T @ Bs)
    return np.trace(B[T] @ P @ B[T].T)


# ----------------------------------------------------------------------------- selectors
def greedy_variance_order(B, psi, pool, T, kmax):
    """Label-free predictive-variance greedy: repeatedly add the pool benchmark that most reduces
    tr(B_T P_S B_T^T) (Bayesian V-optimal design on the fixed target set). Returns ordered list."""
    r = B.shape[1]
    P = np.eye(r)
    GT = B[T].T @ B[T]
    cand = list(pool)
    order = []
    for _ in range(min(kmax, len(cand))):
        Bc = B[cand]                                   # c x r
        PB = Bc @ P                                    # rows: (P b_j)^T
        denom = psi[cand] + np.einsum("cr,cr->c", PB, Bc)
        gain = np.einsum("cr,rs,cs->c", PB, GT, PB) / denom
        j = int(np.argmax(gain))
        b = B[cand[j]]
        Pb = P @ b
        P = P - np.outer(Pb, Pb) / (psi[cand[j]] + b @ Pb)
        order.append(cand.pop(j))
    return order


def reliability_order(psi, pool, kmax):
    pool = np.asarray(pool)
    return list(pool[np.argsort(psi[pool], kind="stable")][:kmax])


def pivoted_qr_order(Ztr, pool, kmax):
    """Column subset selection by pivoted QR on the (standardised) training columns of the pool."""
    pool = np.asarray(pool)
    _, _, piv = qr(Ztr[:, pool], mode="economic", pivoting=True)
    return list(pool[piv][:kmax])


def ridge_loo_sse(Zs, Zt, lams):
    """Analytic leave-one-row-out SSE of multi-output ridge Zs -> Zt for each lambda. Zs: (..., n, k)."""
    U, d, _ = np.linalg.svd(Zs, full_matrices=False)
    UtY = np.swapaxes(U, -1, -2) @ Zt                    # (..., k, T)
    out = []
    for lam in lams:
        f = d ** 2 / (d ** 2 + lam)                       # (..., k)
        Yhat = U @ (f[..., :, None] * UtY)
        h = np.einsum("...ik,...k->...i", U ** 2, f)
        res = (Zt - Yhat) / (1 - h)[..., :, None]
        out.append((res ** 2).sum((-1, -2)))
    return np.stack(out, -1)                              # (..., n_lams)


def wrapper_greedy_order(Ztr, pool, T, kmax, lams=(0.3, 3.0, 30.0)):
    """Forward selection on the training rows' leave-one-out ridge error over the fixed targets."""
    Zt = Ztr[:, T]
    cand = list(pool)
    sel = []
    for _ in range(min(kmax, len(cand))):
        Zs = np.stack([Ztr[:, sel + [j]] for j in cand])  # c x n x (|sel|+1)
        sse = ridge_loo_sse(Zs, np.broadcast_to(Zt, (len(cand),) + Zt.shape), lams).min(-1)
        sel.append(cand.pop(int(np.argmin(sse))))
    return sel


def stratified_orders(pool, cats, D, rng):
    """D random permutations of the pool that are category-stratified: round-robin over task
    categories (random category order each round, random member within category), so the first k
    elements cover min(k, #categories) categories first."""
    pool = np.asarray(pool)
    out = np.empty((D, len(pool)), dtype=int)
    cats = np.asarray(cats)[pool]
    ucat = np.unique(cats)
    for d in range(D):
        buckets = {c: list(rng.permutation(pool[cats == c])) for c in ucat}
        o = []
        while len(o) < len(pool):
            for c in rng.permutation(ucat):
                if buckets[c]:
                    o.append(buckets[c].pop())
        out[d] = o
    return out


# ----------------------------------------------------------------------------- imputers
# Every imputer: f(S (D,k) int, Ztr (n x N), Zte (m x N), T, ctx) -> predictions (D, m, |T|)
def imp_colmean(S, Ztr, Zte, T, ctx):
    return np.zeros((S.shape[0], Zte.shape[0], len(T)))


def imp_fa(S, Ztr, Zte, T, ctx):
    """Bayesian factor-analysis imputer (ours): posterior mean of z given y_S, then B_T m."""
    B, psi = ctx["B"], ctx["psi"]
    D, k = S.shape
    r = B.shape[1]
    Bs = B[S] / psi[S][..., None]                            # D k r
    A = np.eye(r) + np.einsum("dkr,dks->drs", Bs, B[S])      # D r r
    rhs = np.einsum("dkr,mdk->dmr", Bs, Zte[:, S])           # D m r
    m = np.linalg.solve(A[:, None], rhs[..., None])[..., 0]  # D m r
    return m @ B[T].T


def imp_offset(S, Ztr, Zte, T, ctx):
    """Rank-1 'general factor' baseline: u = mean of y_S; per-target simple regression of z_T on u
    fitted on training rows (column mean + one model-level offset)."""
    D, k = S.shape
    utr = Ztr[:, S].mean(-1)                                  # n D
    ute = Zte[:, S].mean(-1)                                  # m D
    uc = utr - utr.mean(0)
    Zt = Ztr[:, T]
    cov = np.einsum("nd,nt->dt", uc, Zt) / len(Ztr)           # D T
    var = (uc ** 2).mean(0) + 1e-9                             # D
    beta = cov / var[:, None]
    return (ute - utr.mean(0)).T[:, :, None] * beta[:, None, :]  # D m T (Zt centred => zero intercept)


def imp_ridge(S, Ztr, Zte, T, ctx, lams=(0.3, 3.0, 30.0)):
    """Per-target multi-output ridge Z_S -> Z_T, lambda by analytic LOO on training rows."""
    D, k = S.shape
    Zs = np.moveaxis(Ztr[:, S], 1, 0)                         # D n k
    Zt = Ztr[:, T]
    sse = ridge_loo_sse(Zs, np.broadcast_to(Zt, (D,) + Zt.shape), lams)  # D L
    best = sse.argmin(-1)
    out = np.empty((D, Zte.shape[0], len(T)))
    U, d, Vt = np.linalg.svd(Zs, full_matrices=False)
    UtY = np.swapaxes(U, -1, -2) @ Zt
    for i in range(D):
        lam = lams[best[i]]
        coef = Vt[i].T @ ((d[i] / (d[i] ** 2 + lam))[:, None] * UtY[i])   # k T
        out[i] = Zte[:, S[i]] @ coef
    return out


def imp_knn(S, Ztr, Zte, T, ctx, K=10):
    D, k = S.shape
    K = min(K, max(3, len(Ztr) // 8))
    A = np.moveaxis(Ztr[:, S], 1, 0)                          # D n k
    Q = np.moveaxis(Zte[:, S], 1, 0)                          # D m k
    d2 = ((Q[:, :, None, :] - A[:, None, :, :]) ** 2).sum(-1)  # D m n
    nn = np.argpartition(d2, K - 1, axis=-1)[..., :K]          # D m K
    return Ztr[:, T][nn].mean(2)                               # D m T


def imp_pcr(S, Ztr, Zte, T, ctx, lam=0.1):
    """PCA-then-linear (observational-scaling-law style): top-r PCs of the training matrix, scores
    of the new model by lightly ridged least squares on y_S, prediction through the PC loadings."""
    V = ctx["V"]                                              # N x r (unit-norm PC directions)
    Vs = V[S]                                                 # D k r
    A = np.einsum("dkr,dks->drs", Vs, Vs) + lam * np.eye(V.shape[1])
    rhs = np.einsum("dkr,mdk->dmr", Vs, Zte[:, S])
    c = np.linalg.solve(A[:, None], rhs[..., None])[..., 0]
    return c @ V[T].T


def imp_facv(S, Ztr, Zte, T, ctx):
    """Same Bayesian factor imputer with the rank chosen by training-row CV (ctx['B2'], ctx['psi2'])."""
    return imp_fa(S, Ztr, Zte, T, dict(B=ctx["B2"], psi=ctx["psi2"]))


IMPUTERS = {"colmean": imp_colmean, "offset": imp_offset, "ridge": imp_ridge, "knn": imp_knn,
            "fa": imp_fa, "pcr": imp_pcr, "facv": imp_facv}
# cheap imputers get all random draws; the others a subset (see run_board)
CHEAP = {"colmean", "offset", "fa", "pcr", "facv"}


# ----------------------------------------------------------------------------- theory
def k_eps_pred(r_eff, eps):
    return r_eff / eps


def k_g_pred(r_eff, rho, g=0.9):
    """T2 prediction for the anchored criterion (|P| term dropped): r_eff / ((g+(1-g) sqrt(rho))^2 - 1)."""
    den = (g + (1 - g) * np.sqrt(rho)) ** 2 - 1
    return np.where(den > 1e-9, r_eff / np.maximum(den, 1e-9), np.inf)
