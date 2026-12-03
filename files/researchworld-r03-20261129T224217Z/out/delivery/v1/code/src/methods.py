"""Selectors and inference methods for the cold-start benchmark-selection study.

All matrices are standardised on the history (Xh: Mh x N, no NaN in the dense setting).  A *selector* returns an
ordered list of column indices (nested prefixes for greedy-type selectors) or a set per k.  An *inferer* is built from the
history and a chosen set S and maps the observed standardised scores of new models (n x |S|) to predictions of all N
columns (n x N).  Every tuned quantity is tuned on history rows only.
"""
import numpy as np
from scipy.linalg import qr
from fa import FA, greedy_fa


# ====================================================================================== selectors
def sel_random(N, k, rng, cand=None):
    cand = np.arange(N) if cand is None else np.asarray(cand)
    return list(rng.choice(cand, size=min(k, len(cand)), replace=False))


def sel_by_score(score, k, cand=None):
    """Top-k by a per-benchmark score (higher = better), restricted to candidates."""
    cand = np.arange(len(score)) if cand is None else np.asarray(cand)
    order = cand[np.argsort(-np.asarray(score)[cand], kind='stable')]
    return list(order[:k])


def corr_matrix(Xh):
    C = np.corrcoef(Xh, rowvar=False)
    return np.nan_to_num(C)


def sel_centrality_order(Xh, cand=None):
    C = np.abs(corr_matrix(Xh)); np.fill_diagonal(C, 0)
    return sel_by_score(C.sum(1) / (C.shape[0] - 1), Xh.shape[1], cand)


def sel_kmedoids(Xh, k, cand=None, seed=0, iters=50):
    """PAM-style k-medoids on distance 1-|corr| among candidate benchmarks; returns the medoids."""
    cand = np.arange(Xh.shape[1]) if cand is None else np.asarray(cand)
    D = 1 - np.abs(corr_matrix(Xh))[np.ix_(cand, cand)]
    n = len(cand); k = min(k, n)
    # farthest-first init from the most central point
    med = [int(np.argmin(D.sum(1)))]
    while len(med) < k:
        med.append(int(np.argmax(D[:, med].min(1))))
    med = np.array(med)
    for _ in range(iters):
        lab = np.argmin(D[:, med], axis=1)
        new = med.copy()
        for c in range(k):
            idx = np.where(lab == c)[0]
            if len(idx):
                new[c] = idx[np.argmin(D[np.ix_(idx, idx)].sum(1))]
        if np.array_equal(np.sort(new), np.sort(med)):
            break
        med = new
    return list(cand[med])


def sel_hier(Xh, k, cand=None):
    """Average-linkage hierarchical clustering on 1-|corr|; cut into k clusters; pick the member with the highest
    mean |corr| to the rest of its cluster."""
    from scipy.cluster.hierarchy import linkage, fcluster
    from scipy.spatial.distance import squareform
    cand = np.arange(Xh.shape[1]) if cand is None else np.asarray(cand)
    k = min(k, len(cand))
    A = np.abs(corr_matrix(Xh))[np.ix_(cand, cand)]
    D = 1 - A; np.fill_diagonal(D, 0)
    Z = linkage(squareform(D, checks=False), 'average')
    lab = fcluster(Z, k, criterion='maxclust')
    out = []
    for c in np.unique(lab):
        idx = np.where(lab == c)[0]
        out.append(cand[idx[np.argmax(A[np.ix_(idx, idx)].sum(1))]])
    return list(out)


def sel_pivoted_qr(Xh, cand=None):
    cand = np.arange(Xh.shape[1]) if cand is None else np.asarray(cand)
    _, _, piv = qr(Xh[:, cand], mode='economic', pivoting=True)
    return list(cand[piv])


def sel_leverage_order(Xh, r, cand=None):
    """Deterministic: top-k by rank-r leverage scores of the columns."""
    cand = np.arange(Xh.shape[1]) if cand is None else np.asarray(cand)
    _, _, Vt = np.linalg.svd(Xh[:, cand], full_matrices=False)
    lev = (Vt[:r] ** 2).sum(0) / r
    return list(cand[np.argsort(-lev, kind='stable')])


def sel_greedy_ridge(Xh, kmax, cand=None, lam=None):
    """Forward selection (Das-Kempe-style): add the benchmark that most lowers the leave-one-model-out error of a ridge
    predictor of all the other benchmarks (closed-form LOO via the hat matrix; targets = all columns not in S+j)."""
    M, N = Xh.shape
    cand = list(range(N)) if cand is None else list(cand)
    lam = 1.0 if lam is None else lam
    S = []
    for _ in range(min(kmax, len(cand))):
        best, bj = np.inf, None
        for j in cand:
            if j in S:
                continue
            Sj = S + [j]
            XS = Xh[:, Sj]
            H = XS @ np.linalg.solve(XS.T @ XS + lam * np.eye(len(Sj)), XS.T)
            h = np.diag(H)
            T = [t for t in range(N) if t not in Sj]
            Y = Xh[:, T]
            res = (Y - H @ Y) / (1 - h)[:, None]
            e = (res ** 2).mean()
            if e < best:
                best, bj = e, j
        S.append(bj)
    return S


def brute_force_best(Lam, psi, k, cand=None, W=None):
    """Exhaustive optimum of the A-objective tr(W (I-P_S)) (all-benchmark weight) - feasible for small N, k."""
    from itertools import combinations
    N, r = Lam.shape
    cand = list(range(N)) if cand is None else list(cand)
    W = Lam.T @ Lam if W is None else W
    best, bS = -np.inf, None
    for S in combinations(cand, k):
        Ls = Lam[list(S)]
        P = np.linalg.inv(np.eye(r) + (Ls / psi[list(S), None]).T @ Ls)
        f = np.trace(W @ (np.eye(r) - P))
        if f > best:
            best, bS = f, S
    return list(bS), best


def f_A(Lam, psi, S, W=None):
    N, r = Lam.shape
    W = Lam.T @ Lam if W is None else W
    if len(S) == 0:
        return 0.0
    Ls = Lam[list(S)]
    P = np.linalg.inv(np.eye(r) + (Ls / psi[list(S), None]).T @ Ls)
    return float(np.trace(W @ (np.eye(r) - P)))


# ====================================================================================== history-side fits
def choose_rank_fa(Xh, ranks, folds=5, seed=0, psi_floor=0.05, iters=200):
    """Held-out marginal log-likelihood over history rows (K-fold on models); returns best r and the curve."""
    M = Xh.shape[0]
    rng = np.random.default_rng(seed)
    perm = rng.permutation(M)
    parts = np.array_split(perm, folds)
    ll = {r: 0.0 for r in ranks}
    for f in range(folds):
        te = parts[f]; tr = np.concatenate([parts[g] for g in range(folds) if g != f])
        mu, sd = Xh[tr].mean(0), Xh[tr].std(0) + 1e-9
        for r in ranks:
            fa = FA(r, psi_floor=psi_floor, iters=iters).fit(Xh[tr])
            ll[r] += fa.loglik(Xh[te]).sum() / len(te)
    ll = {r: v / folds for r, v in ll.items()}
    best = max(ll, key=ll.get)
    return best, ll


def mp_rank_eff(Xh):
    """Effective rank at the history size M by the spiked-covariance (BBP) edge: the number of sample-covariance eigenvalues above
    sigma^2 (1 + sqrt(c))^2, c = N/M, with sigma^2 (the noise level) estimated by matching the median of the eigenvalues to
    the median of the Marchenko-Pastur law.  Xh: (M, N) standardised, complete.  Returns (count, sigma2, edge)."""
    M, N = Xh.shape
    c = N / M
    S = (Xh - Xh.mean(0)).T @ (Xh - Xh.mean(0)) / M if N <= M else (Xh - Xh.mean(0)) @ (Xh - Xh.mean(0)).T / M
    ev = np.sort(np.clip(np.linalg.eigvalsh(S), 0, None))
    a, b = (1 - np.sqrt(c)) ** 2, (1 + np.sqrt(c)) ** 2
    x = np.linspace(max(a, 1e-9), b, 20001)
    dens = np.sqrt(np.clip((b - x) * (x - a), 0, None)) / (2 * np.pi * c * x) * max(c, 1.0)
    cdf = np.cumsum(dens) * (x[1] - x[0]); cdf /= cdf[-1]
    med_mp = float(np.interp(0.5, cdf, x))
    s2 = float(np.median(ev) / med_mp)
    # finite-size edge: Johnstone (2001) centring and scaling, 95th percentile of the Tracy-Widom(1) law (0.98)
    mu_j = (np.sqrt(M - 1) + np.sqrt(N)) ** 2 / M
    sg_j = (np.sqrt(M - 1) + np.sqrt(N)) / M * (1 / np.sqrt(M - 1) + 1 / np.sqrt(N)) ** (1 / 3)
    edge = s2 * (mu_j + 0.98 * sg_j)
    return int((ev > edge).sum()), s2, float(edge)


def participation_ratio(Xh):
    ev = np.linalg.eigvalsh(np.corrcoef(Xh, rowvar=False))
    ev = np.clip(ev, 0, None)
    return float(ev.sum() ** 2 / (ev ** 2).sum())


# ====================================================================================== inference methods
class Mean:
    name = 'mean'
    def __init__(self, Xh, S): self.mu = Xh.mean(0)
    def predict(self, XS): return np.tile(self.mu, (XS.shape[0], 1))


class AvgZ:
    """Mean of the observed standardised scores, then one simple regression per target (one-factor model)."""
    name = 'avgz'
    def __init__(self, Xh, S):
        self.S = S
        a = Xh[:, S].mean(1)
        self.am, self.av = a.mean(), a.var() + 1e-12
        Y = Xh
        self.ym = Y.mean(0)
        self.beta = ((a - self.am)[:, None] * (Y - self.ym)).mean(0) / self.av
    def predict(self, XS):
        a = XS.mean(1)
        return self.ym + (a - self.am)[:, None] * self.beta


class Ridge:
    """Multi-output ridge from S to all columns; alpha by closed-form leave-one-model-out on the history."""
    name = 'ridge'
    def __init__(self, Xh, S, alphas=(1e-2, 1e-1, 1, 3, 10, 30, 100, 300)):
        XS = Xh[:, S]
        self.xm, self.ym = XS.mean(0), Xh.mean(0)
        Xc, Yc = XS - self.xm, Xh - self.ym
        U, s, Vt = np.linalg.svd(Xc, full_matrices=False)
        best, ba = np.inf, alphas[0]
        for a in alphas:
            d = s ** 2 / (s ** 2 + a)
            H = (U * d) @ U.T
            res = (Yc - H @ Yc) / (1 - np.diag(H))[:, None]
            e = (res ** 2).mean()
            if e < best:
                best, ba = e, a
        self.alpha = ba
        self.B = Vt.T @ ((s / (s ** 2 + ba))[:, None] * (U.T @ Yc))
        self.S = S
    def predict(self, XS): return self.ym + (XS - self.xm) @ self.B


class KNN:
    name = 'knn'
    def __init__(self, Xh, S, Ks=(3, 5, 8, 12, 20)):
        self.Xs, self.Y = Xh[:, S], Xh
        D = ((self.Xs[:, None, :] - self.Xs[None, :, :]) ** 2).sum(-1)
        np.fill_diagonal(D, np.inf)
        order = np.argsort(D, axis=1)
        best, bk = np.inf, Ks[0]
        M = Xh.shape[0]
        for K in Ks:
            K = min(K, M - 1)
            idx = order[:, :K]
            w = 1 / (np.sqrt(np.take_along_axis(D, idx, 1)) + 1e-3)
            pred = (w[:, :, None] * self.Y[idx]).sum(1) / w.sum(1, keepdims=True)
            e = ((pred - self.Y) ** 2).mean()
            if e < best:
                best, bk = e, K
        self.K = bk
    def predict(self, XS):
        D = ((XS[:, None, :] - self.Xs[None, :, :]) ** 2).sum(-1)
        idx = np.argsort(D, axis=1)[:, :self.K]
        w = 1 / (np.sqrt(np.take_along_axis(D, idx, 1)) + 1e-3)
        return (w[:, :, None] * self.Y[idx]).sum(1) / w.sum(1, keepdims=True)


class SoftImpute:
    """Nuclear-norm regularised completion (Mazumder, Hastie, Tibshirani 2010) with a fully observed history: the history
    is soft-thresholded at lambda (B = V sqrt(max(d-lambda,0))), and a new row with observed S is folded in by the
    row subproblem min 1/2||x_S - B_S a||^2 + lambda/2 ||a||^2 (the exact row update of the max-margin factorisation).
    lambda is tuned by 5-fold cross-validation over history rows for the chosen S."""
    name = 'softimpute'
    def __init__(self, Xh, S, lams=None, folds=5, seed=0):
        self.S = S
        self.mu = Xh.mean(0)
        Xc = Xh - self.mu
        d0 = np.linalg.svd(Xc, compute_uv=False)[0]
        lams = d0 * np.array([0.01, 0.02, 0.04, 0.07, 0.1, 0.15, 0.2, 0.3, 0.45]) if lams is None else lams
        M = Xh.shape[0]
        parts = np.array_split(np.random.default_rng(seed).permutation(M), folds)
        T = [t for t in range(Xh.shape[1]) if t not in S]
        err = np.zeros(len(lams))
        for f in range(folds):
            te = parts[f]; tr = np.concatenate([parts[g] for g in range(folds) if g != f])
            m = Xh[tr].mean(0)
            U, d, Vt = np.linalg.svd(Xh[tr] - m, full_matrices=False)
            for li, lam in enumerate(lams):
                B = Vt.T * np.sqrt(np.maximum(d - lam, 0))
                P = self._fold(B, S, lam)
                pred = m + (Xh[te][:, S] - m[S]) @ P @ B.T
                err[li] += ((pred[:, T] - Xh[te][:, T]) ** 2).mean()
        self.lam = lams[int(np.argmin(err))]
        U, d, Vt = np.linalg.svd(Xc, full_matrices=False)
        self.B = Vt.T * np.sqrt(np.maximum(d - self.lam, 0))
        self.P = self._fold(self.B, S, self.lam)
    @staticmethod
    def _fold(B, S, lam):
        BS = B[S]
        return BS @ np.linalg.inv(BS.T @ BS + lam * np.eye(B.shape[1]))  # |S| x r ... applied as x_S @ P -> a ; here P: (|S|, r)
    def predict(self, XS):
        # a = (B_S' B_S + lam I)^-1 B_S' x_S ; row form: x_S @ B_S (B_S' B_S + lam I)^-1 ; _fold returns BS @ inv(...)
        return self.mu + (XS - self.mu[self.S]) @ self.P @ self.B.T


class HardImpute:
    """Iterative-SVD / PCA regression: observed S regressed on the top-r right singular vectors; (r, ridge) by history CV."""
    name = 'svdimpute'
    def __init__(self, Xh, S, ranks=(1, 2, 3, 4, 6, 8, 12, 16), ridges=(1e-3, 1e-2, 1e-1), folds=5, seed=0):
        self.S = S
        self.mu = Xh.mean(0)
        M, N = Xh.shape
        ranks = [r for r in ranks if r <= min(len(S), N)] or [1]
        parts = np.array_split(np.random.default_rng(seed).permutation(M), folds)
        T = [t for t in range(N) if t not in S]
        err = np.zeros((len(ranks), len(ridges)))
        for f in range(folds):
            te = parts[f]; tr = np.concatenate([parts[g] for g in range(folds) if g != f])
            m = Xh[tr].mean(0)
            _, _, Vt = np.linalg.svd(Xh[tr] - m, full_matrices=False)
            for ri, r in enumerate(ranks):
                V = Vt[:r].T
                for qi, q in enumerate(ridges):
                    pred = m + self._row(V, S, Xh[te][:, S] - m[S], q)
                    err[ri, qi] += ((pred[:, T] - Xh[te][:, T]) ** 2).mean()
        ri, qi = np.unravel_index(np.argmin(err), err.shape)
        self.r, self.q = ranks[ri], ridges[qi]
        _, _, Vt = np.linalg.svd(Xh - self.mu, full_matrices=False)
        self.V = Vt[:self.r].T
    @staticmethod
    def _row(V, S, xs, q):
        VS = V[S]
        a = np.linalg.solve(VS.T @ VS + q * np.eye(V.shape[1]), VS.T @ xs.T)
        return (V @ a).T
    def predict(self, XS):
        return self.mu + self._row(self.V, self.S, XS - self.mu[self.S], self.q)


class Forest:
    """Random-forest multi-output regression from S to all columns (nonlinear imputer); hyper-parameters by OOB error."""
    name = 'forest'
    def __init__(self, Xh, S, seed=0):
        from sklearn.ensemble import RandomForestRegressor
        T = [t for t in range(Xh.shape[1]) if t not in S]
        best, bm = np.inf, None
        for mf in (0.5, 1.0):
            for msl in (1, 3):
                rf = RandomForestRegressor(100, max_features=mf, min_samples_leaf=msl, oob_score=True, bootstrap=True,
                                           n_jobs=1, random_state=seed).fit(Xh[:, S], Xh)
                e = ((rf.oob_prediction_[:, T] - Xh[:, T]) ** 2).mean()
                if e < best:
                    best, bm = e, rf
        self.m = bm
    def predict(self, XS): return self.m.predict(XS)


class FAInf:
    """Ours: factor-analysis posterior mean (history-fitted model supplied)."""
    name = 'fa'
    def __init__(self, Xh, S, fa):
        self.fa, self.S = fa, S
    def predict(self, XS):
        return self.fa.predict_many(XS, self.S)[0]


INFERERS = {'mean': Mean, 'avgz': AvgZ, 'ridge': Ridge, 'knn': KNN, 'softimpute': SoftImpute,
            'svdimpute': HardImpute, 'forest': Forest}


def build_inferer(name, Xh, S, fa=None):
    if name == 'fa':
        return FAInf(Xh, S, fa)
    return INFERERS[name](Xh, list(S))
