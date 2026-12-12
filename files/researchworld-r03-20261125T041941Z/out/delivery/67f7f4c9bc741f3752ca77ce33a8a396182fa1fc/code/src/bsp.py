"""Core library: probabilistic factor model with missing data, selectors, imputers, metrics.

Conventions
-----------
* A board is a matrix X (rows = models, columns = benchmarks) with NaN for missing cells.
* All models are fit on a *history* matrix (rows may be partial) and applied to a *new row* of which only the
  k selected cells are revealed.
* Errors are reported in "z-units": native error divided by the history standard deviation of the benchmark.
"""
import numpy as np
from scipy.special import expit, logit
from scipy.stats import norm

# ----------------------------------------------------------------------------------------------------------------
# Score transforms (declared axis). All fit on history only.
# ----------------------------------------------------------------------------------------------------------------


class Transform:
    """kind in {'z','logit','rank'}; maps native scores to roughly-standardised z space and back.
    The *native* mean/std (history) are kept for z-unit error reporting regardless of kind."""

    def __init__(self, kind="z"):
        self.kind = kind

    def fit(self, X):
        self.nat_mu = np.nanmean(X, 0)
        self.nat_sd = np.nanstd(X, 0) + 1e-9
        if self.kind == "logit":
            self.lo, self.hi = 0.005, 0.995
            Y = self._logit(X)
        elif self.kind == "rank":
            self.sorted = [np.sort(X[~np.isnan(X[:, j]), j]) for j in range(X.shape[1])]
            Y = self.forward_rank(X)
        else:
            Y = X
        self.mu = np.nanmean(Y, 0)
        self.sd = np.nanstd(Y, 0) + 1e-9
        return self

    def _logit(self, X):
        return logit(np.clip(X, self.lo, self.hi))

    def forward_rank(self, X):
        Y = np.full(X.shape, np.nan)
        for j in range(X.shape[1]):
            s = self.sorted[j]
            ok = ~np.isnan(X[:, j])
            lo = np.searchsorted(s, X[ok, j], "left")
            hi = np.searchsorted(s, X[ok, j], "right")
            p = ((lo + hi + 1) / 2) / (len(s) + 1)          # 1-indexed mid-rank / (n+1)
            Y[ok, j] = norm.ppf(np.clip(p, 1e-4, 1 - 1e-4))
        return Y

    def forward(self, X):
        if self.kind == "logit":
            Y = self._logit(X)
        elif self.kind == "rank":
            Y = self.forward_rank(X)
        else:
            Y = X
        return (Y - self.mu) / self.sd

    def inverse(self, Z):
        Y = Z * self.sd + self.mu
        if self.kind == "logit":
            return expit(Y)
        if self.kind == "rank":
            out = np.empty_like(Y)
            for j in range(Y.shape[1]):
                s = self.sorted[j]
                q = norm.cdf(Y[:, j]) * (len(s) + 1) - 1.0
                out[:, j] = np.interp(q, np.arange(len(s)), s)
            return out
        return Y


# ----------------------------------------------------------------------------------------------------------------
# Factor model fitted by EM on an incomplete matrix
# ----------------------------------------------------------------------------------------------------------------


class FA:
    """x_ij = mu_j + lam_j^T z_i + eps_ij, z_i ~ N(0, I_r), eps_ij ~ N(0, psi_j); EM with missing cells.
    `kappa` is a ridge penalty on the loadings (stabilises small-M fits); `psi_min` floors idiosyncratic variance."""

    def __init__(self, r, kappa=1.0, psi_min=1e-3, iters=150, tol=1e-5, seed=0):
        self.r, self.kappa, self.psi_min, self.iters, self.tol, self.seed = r, kappa, psi_min, iters, tol, seed

    def fit(self, Z, init=None, w=None):
        """w: optional row weights (recency weighting, H6); rows enter the column means, the M step and psi with weight w_i / mean(w); w=None is the unweighted fit."""
        M, N = Z.shape
        r = self.r
        m = ~np.isnan(Z)
        Zf = np.where(m, Z, 0.0)
        if w is None:
            mu = np.nanmean(Z, 0)
            wr = np.ones(M)
        else:
            wr = np.asarray(w, float) / np.mean(w)
            mu = (np.where(m, Z, 0.0) * wr[:, None]).sum(0) / np.maximum((m * wr[:, None]).sum(0), 1e-12)
        Zc = np.where(m, Z - mu, 0.0)
        if init is None:
            U, S, Vt = np.linalg.svd(Zc * np.sqrt(wr)[:, None], full_matrices=False)
            U = U / np.sqrt(wr)[:, None]
            L = (Vt[:r].T * (S[:r] / np.sqrt(max(M, 1))))
            psi = np.maximum(((Zc - (U[:, :r] * S[:r]) @ Vt[:r]) ** 2).sum(0) / np.maximum(m.sum(0), 1), 0.05)
        else:
            mu, L, psi = [a.copy() for a in init]
            Zc = np.where(m, Z - mu, 0.0)
        mf = m.astype(float)
        wf = mf * wr[:, None]                                     # cell weights of the M step
        prev = None
        for it in range(self.iters):
            # E step: z posterior per row, r x r system with observed pattern
            W = L / psi[:, None]                                  # N x r
            LL = np.einsum("ja,jb->jab", L, W)                    # N x r x r  (lam lam^T / psi)
            P = np.eye(r)[None] + np.einsum("ij,jab->iab", mf, LL)
            B = Zc @ W                                            # M x r
            Pinv = np.linalg.inv(P)
            Ez = np.einsum("iab,ib->ia", Pinv, B)
            Ezz = Pinv + np.einsum("ia,ib->iab", Ez, Ez)
            # M step per feature (with intercept re-estimated through centred data: keep mu fixed at observed mean)
            Sj = np.einsum("ij,iab->jab", wf, Ezz) + self.kappa * np.eye(r)[None]
            Tj = np.einsum("ij,ij,ia->ja", wf, Zc, Ez)
            L = np.linalg.solve(Sj, Tj[:, :, None])[:, :, 0]
            res = Zc - Ez @ L.T
            e2 = res ** 2 * wf + wf * np.einsum("ja,iab,jb->ij", L, Pinv, L)
            psi = np.maximum(e2.sum(0) / np.maximum(wf.sum(0), 1e-12), self.psi_min)
            obj = float(np.sum(psi))
            if prev is not None and abs(prev - obj) < self.tol * max(1.0, abs(prev)):
                break
            prev = obj
        self.mu, self.L, self.psi = mu, L, psi
        return self

    # posterior of z given observed set S (shared by all rows in X_S)
    def post_static(self, S, XS):
        """XS: n x |S| z-space values. Returns mean z (n x r) and covariance P^{-1} (r x r)."""
        S = list(S)
        LS = self.L[S]
        P = np.eye(self.r) + (LS / self.psi[S, None]).T @ LS
        Pinv = np.linalg.inv(P)
        zm = ((XS - self.mu[S]) / self.psi[S]) @ LS @ Pinv
        return zm, Pinv

    def predict_static(self, S, XS):
        zm, Pinv = self.post_static(S, XS)
        mean = self.mu + zm @ self.L.T
        var = np.einsum("ja,ab,jb->j", self.L, Pinv, self.L) + self.psi
        return mean, var

    def heldout_rows(self, Z, mask_eval, mask_obs):
        """Predict cells in mask_eval from cells in mask_obs, per row. Returns n x N predictions."""
        M, N = Z.shape
        out = np.zeros((M, N))
        W = self.L / self.psi[:, None]
        LL = np.einsum("ja,jb->jab", self.L, W)
        mo = mask_obs.astype(float)
        P = np.eye(self.r)[None] + np.einsum("ij,jab->iab", mo, LL)
        B = np.where(mask_obs, Z - self.mu, 0.0) @ W
        zm = np.einsum("iab,ib->ia", np.linalg.inv(P), B)
        return self.mu + zm @ self.L.T


def cv_rank(Z, ranks, kappa=1.0, frac=0.1, reps=2, seed=0, iters=100):
    """Cell-wise held-out CV: hide `frac` of the observed cells, refit, predict them from the remaining cells of
    their row. Returns mean squared error (z-units^2) per rank (rank 0 = column-mean prediction)."""
    rng = np.random.default_rng(seed)
    m = ~np.isnan(Z)
    errs = {r: [] for r in ranks}
    for rep in range(reps):
        hide = m & (rng.random(Z.shape) < frac)
        Zt = np.where(hide, np.nan, Z)
        for r in ranks:
            if r == 0:
                mu = np.nanmean(Zt, 0)
                e = ((Z - mu) ** 2)[hide]
            else:
                f = FA(r, kappa=kappa, iters=iters, seed=seed).fit(Zt)
                pred = f.heldout_rows(Zt, hide, ~np.isnan(Zt))
                e = ((Z - pred) ** 2)[hide]
            errs[r].append(e.mean())
    return {r: float(np.mean(v)) for r, v in errs.items()}


def choose_rank(Z, grid=(1, 2, 3, 4, 5, 6, 8, 10, 12), kappa=1.0, seed=0, reps=2):
    N = Z.shape[1]
    grid = [r for r in grid if r < N]
    cv = cv_rank(Z, grid, kappa=kappa, seed=seed, reps=reps)
    best = min(cv, key=cv.get)
    return best, cv


# ----------------------------------------------------------------------------------------------------------------
# Selectors. Each returns an ordered list (greedy nested sets) of candidate indices, length kmax.
# `stats` holds history-derived quantities in z-space.
# ----------------------------------------------------------------------------------------------------------------


def greedy_D(fa, cand, kmax):
    """Maximise log det P_S (exactly submodular). Rank-one updates."""
    r = fa.r
    Pinv = np.eye(r)
    chosen = []
    cand = list(cand)
    for _ in range(min(kmax, len(cand))):
        best, bv = None, -1
        for j in cand:
            if j in chosen:
                continue
            q = fa.L[j] @ Pinv @ fa.L[j] / fa.psi[j]
            if q > bv:
                best, bv = j, q
        chosen.append(best)
        l = fa.L[best]
        v = Pinv @ l
        Pinv = Pinv - np.outer(v, v) / (fa.psi[best] + l @ v)
    return chosen


def greedy_A(fa, cand, kmax, targets=None):
    """Greedy reduction of sum_{j in targets} lam_j^T P_S^{-1} lam_j (target-focused A-type)."""
    r = fa.r
    targets = list(cand) if targets is None else list(targets)
    G = fa.L[targets].T @ fa.L[targets]
    Pinv = np.eye(r)
    chosen = []
    cand = list(cand)
    for _ in range(min(kmax, len(cand))):
        best, bv = None, -1
        for j in cand:
            if j in chosen:
                continue
            l = fa.L[j]
            v = Pinv @ l
            gain = (v @ G @ v) / (fa.psi[j] + l @ v)
            if gain > bv:
                best, bv = j, gain
        chosen.append(best)
        l = fa.L[best]
        v = Pinv @ l
        Pinv = Pinv - np.outer(v, v) / (fa.psi[best] + l @ v)
    return chosen


def greedy_Aout(fa, cand, kmax):
    """Leave-out-aware A-type: minimise the *total* expected squared error over the benchmarks that are NOT run,
    f(S) = sum_{j in C\\S} (psi_j + lam_j^T P_S^{-1} lam_j). Not submodular, and the target set changes with S (revealing a noisy benchmark removes its
    irreducible variance from the target set). No approximation guarantee (see THEORY.md); greedy with exact one-step
    evaluation via rank-one updates."""
    r = fa.r
    cand = list(cand)
    Gc = fa.L[cand].T @ fa.L[cand]
    Pinv = np.eye(r)
    chosen = []
    for _ in range(min(kmax, len(cand))):
        best, bv = None, np.inf
        for j in cand:
            if j in chosen:
                continue
            l = fa.L[j]
            v = Pinv @ l
            Pn = Pinv - np.outer(v, v) / (fa.psi[j] + l @ v)
            S2 = chosen + [j]
            G = Gc - fa.L[S2].T @ fa.L[S2]
            rest_psi = fa.psi[cand].sum() - fa.psi[S2].sum()
            val = rest_psi + np.trace(Pn @ G)
            if val < bv:
                best, bv = j, val
        chosen.append(best)
        l = fa.L[best]
        v = Pinv @ l
        Pinv = Pinv - np.outer(v, v) / (fa.psi[best] + l @ v)
    return chosen


def greedy_Aout_drift(fa, cand, kmax, tau2):
    """A-out design with the loading-drift floor (Brief rev. 4 P1).  If the test loadings are Lambda + Delta (entries of row i of Delta ~ N(0, tau2_i)),
    the expected error summed over the unrevealed benchmarks is  sum_{j not in S} [psi_j + l_j' P_S^-1 l_j + r (tau2_j + sum_{s in S} c_sj^2 tau2_s)],  c_j = K_S' l_j,
    K_S = P_S^-1 L_S' Psi_S^-1.  Greedy with exact evaluation (no rank-one update for the K term).  tau2: scalar or vector over the benchmarks."""
    r = fa.r
    cand = list(cand)
    tau = np.full(fa.L.shape[0], float(tau2)) if np.ndim(tau2) == 0 else np.asarray(tau2, float)
    chosen = []
    Gc = fa.L[cand].T @ fa.L[cand]
    for _ in range(min(kmax, len(cand))):
        best, bv = None, np.inf
        for j in cand:
            if j in chosen:
                continue
            S = chosen + [j]
            rest = [i for i in cand if i not in S]
            LS = fa.L[S]
            Pinv = np.linalg.inv(np.eye(r) + (LS / fa.psi[S, None]).T @ LS)
            K = Pinv @ (LS / fa.psi[S, None]).T                       # r x |S|
            C = K.T @ fa.L[rest].T                                   # |S| x |rest|
            val = fa.psi[rest].sum() + np.einsum("ja,ab,jb->", fa.L[rest], Pinv, fa.L[rest]) \
                + r * (tau[rest].sum() + ((C ** 2) * tau[S][:, None]).sum())
            if val < bv:
                best, bv = j, val
        chosen.append(best)
    return chosen


def sel_most_observed(cov, cand, kmax, rng):
    cand = np.array(cand)
    order = sorted(range(len(cand)), key=lambda i: (-cov[cand[i]], rng.random()))
    return [int(cand[i]) for i in order[:kmax]]


def sel_high_variance(sd_nat, cand, kmax):
    cand = np.array(cand)
    return [int(j) for j in cand[np.argsort(-sd_nat[cand])][:kmax]]


def sel_kmedoids(C, cand, k, rng, iters=30):
    """k-medoids on d = 1 - |corr|. Returns medoids (one run per k, not nested)."""
    cand = np.array(cand)
    D = 1 - np.abs(C[np.ix_(cand, cand)])
    n = len(cand)
    if k >= n:
        return list(cand)
    # greedy (farthest-first on D) initialisation, then Voronoi iterations
    med = [int(np.argmin(D.sum(1)))]
    while len(med) < k:
        med.append(int(np.argmax(D[:, med].min(1))))
    for _ in range(iters):
        lab = np.argmin(D[:, med], 1)
        new = []
        for c in range(k):
            idx = np.where(lab == c)[0]
            if len(idx) == 0:
                new.append(med[c])
            else:
                new.append(int(idx[np.argmin(D[np.ix_(idx, idx)].sum(1))]))
        if new == med:
            break
        med = new
    return [int(cand[i]) for i in med]


def sel_pivqr(Zc, cand, kmax):
    """Pivoted-QR column subset selection on the completed, standardised history matrix (restricted to cand)."""
    from scipy.linalg import qr
    A = Zc[:, cand]
    _, _, piv = qr(A, mode="economic", pivoting=True)
    return [int(cand[i]) for i in piv[:kmax]]


def sel_leverage(Zc, cand, kmax, r):
    """Deterministic top-leverage scores at rank r (nested in k)."""
    A = Zc[:, cand]
    _, _, Vt = np.linalg.svd(A, full_matrices=False)
    lev = (Vt[:r] ** 2).sum(0)
    return [int(cand[i]) for i in np.argsort(-lev)[:kmax]]


def sel_greedy_regression(Sigma, cand, kmax, targets=None, ridge=1e-3):
    """Greedy forward selection minimising the trace of the residual covariance of the remaining benchmarks
    under a full-covariance Gaussian (nonparametric counterpart of A-type)."""
    cand = list(cand)
    targets = cand if targets is None else list(targets)
    chosen = []
    for _ in range(min(kmax, len(cand))):
        best, bv = None, np.inf
        for j in cand:
            if j in chosen:
                continue
            S = chosen + [j]
            A = Sigma[np.ix_(S, S)] + ridge * np.eye(len(S))
            Bm = Sigma[np.ix_(S, targets)]
            red = np.trace(Sigma[np.ix_(targets, targets)]) - np.einsum("ij,ij->", Bm, np.linalg.solve(A, Bm))
            if red < bv:
                best, bv = j, red
        chosen.append(best)
    return chosen


# ----------------------------------------------------------------------------------------------------------------
# Imputers: all take z-space history Zh (M x N, NaN missing), a selection S, revealed values XS (n x |S|, z-space)
# and return n x N predictions in z-space.
# ----------------------------------------------------------------------------------------------------------------


def pairwise_cov(Zh, floor=1e-3):
    """Pairwise-complete covariance, projected onto the PSD cone (eigenvalues floored) so ridge solves are stable."""
    m = ~np.isnan(Zh)
    Zc = np.where(m, Zh - np.nanmean(Zh, 0), 0.0)
    mf = m.astype(float)
    num = Zc.T @ Zc
    n = mf.T @ mf
    C = num / np.maximum(n - 1, 1)
    if m.all():
        return C
    w, V = np.linalg.eigh((C + C.T) / 2)
    return (V * np.maximum(w, floor * max(w.max(), 1e-12))) @ V.T


class MeanImp:
    name = "mean"

    def __init__(self, Zh):
        self.mu = np.nanmean(Zh, 0)

    def predict(self, S, XS):
        return np.tile(self.mu, (len(XS), 1))


class RidgeImp:
    """Ridge from the selected benchmarks to every target using pairwise-complete covariance;
    lambda chosen on history (hold out 20% of rows, S as given)."""
    name = "ridge"

    def __init__(self, Zh, lams=(1e-3, 1e-2, 1e-1, 1, 10), seed=0):
        self.Sig = pairwise_cov(Zh)
        self.mu = np.nanmean(Zh, 0)
        self.Zh = Zh
        self.lams = lams
        self.seed = seed
        self._cache = {}

    def _beta(self, S, lam):
        A = self.Sig[np.ix_(S, S)] + lam * np.eye(len(S))
        return np.linalg.solve(A, self.Sig[S])

    def predict(self, S, XS):
        S = list(S)
        key = tuple(S)
        if key not in self._cache:
            self._cache[key] = self._choose(S)
        lam = self._cache[key]
        B = self._beta(S, lam)
        return self.mu + (XS - self.mu[S]) @ B

    def _choose(self, S):
        rng = np.random.default_rng(self.seed)
        Zh = self.Zh
        rows = np.where(~np.isnan(Zh[:, S]).any(1))[0]
        if len(rows) < 20:
            return 1.0
        rng.shuffle(rows)
        nv = max(5, len(rows) // 5)
        va, tr = rows[:nv], rows[nv:]
        Sigt = pairwise_cov(Zh[tr])
        best, be = self.lams[0], np.inf
        for lam in self.lams:
            A = Sigt[np.ix_(S, S)] + lam * np.eye(len(S))
            B = np.linalg.solve(A, Sigt[S])
            P = np.nanmean(Zh[tr], 0) + (Zh[va][:, S] - np.nanmean(Zh[tr], 0)[S]) @ B
            e = np.nanmean((P - Zh[va]) ** 2)
            if e < be:
                best, be = lam, e
        return best


class KNNImp:
    """k-NN over history models on the revealed benchmarks (Euclidean in z-space), K by 5-fold-free rule: K=min(10,..)."""
    name = "knn"

    def __init__(self, Zh, K=10, w=None):
        self.Zh, self.K, self.w = Zh, K, w                  # w: recency weights in (0, 1] (H6): neighbours chosen by d / w and averaged with weight w
        self.mu = np.nanmean(Zh, 0)

    def predict(self, S, XS):
        S = list(S)
        Zh = self.Zh
        ok = ~np.isnan(Zh[:, S]).any(1)
        H = Zh[ok]
        d = ((XS[:, None, :] - H[None, :, S]) ** 2).sum(2)
        wh = None if self.w is None else self.w[ok]
        if wh is not None:
            d = d / wh[None]
        K = min(self.K, len(H))
        idx = np.argpartition(d, K - 1, axis=1)[:, :K]
        out = np.empty((len(XS), Zh.shape[1]))
        for i in range(len(XS)):
            nb = H[idx[i]]
            if wh is None:
                out[i] = np.where(np.isnan(nb).all(0), self.mu, np.nanmean(nb, 0))
            else:
                ww = wh[idx[i]][:, None] * ~np.isnan(nb)
                out[i] = np.where(ww.sum(0) > 0, (np.where(np.isnan(nb), 0, nb) * ww).sum(0) / np.maximum(ww.sum(0), 1e-12), self.mu)
        return out


class SoftImputeImp:
    """Iterative-SVD fold-in: history completed once by soft-thresholded SVD (rank-penalised, lambda by held-out CV),
    the new row is completed with the history's right singular space (iterated, shrunk)."""
    name = "softimpute"

    def __init__(self, Zh, lam=None, iters=100, seed=0):
        self.Zh = Zh
        m = ~np.isnan(Zh)
        self.mu = np.nanmean(Zh, 0)
        Zc = np.where(m, Zh - self.mu, 0.0)
        if lam is None:
            lam = self._choose_lambda(Zh, seed)
        self.lam = lam
        X = self._fit(Zc, m, lam, iters)
        U, s, Vt = np.linalg.svd(X, full_matrices=False)
        self.Vt, self.s = Vt, np.maximum(s - lam, 0)
        self.shrink = self.s / np.maximum(s, 1e-9)

    @staticmethod
    def _fit(Zc, m, lam, iters, X0=None):
        X = np.zeros_like(Zc) if X0 is None else X0
        for _ in range(iters):
            F = np.where(m, Zc, X)
            U, s, Vt = np.linalg.svd(F, full_matrices=False)
            s = np.maximum(s - lam, 0)
            Xn = (U * s) @ Vt
            if np.linalg.norm(Xn - X) < 1e-4 * (np.linalg.norm(X) + 1e-9):
                X = Xn
                break
            X = Xn
        return X

    def _choose_lambda(self, Zh, seed):
        rng = np.random.default_rng(seed)
        m = ~np.isnan(Zh)
        hide = m & (rng.random(Zh.shape) < 0.1)
        Zt = np.where(hide, np.nan, Zh)
        mu = np.nanmean(Zt, 0)
        mt = ~np.isnan(Zt)
        Zc = np.where(mt, Zt - mu, 0.0)
        smax = np.linalg.svd(Zc, compute_uv=False)[0]
        best, be = None, np.inf
        for f in (0.01, 0.03, 0.1, 0.2, 0.4):
            X = self._fit(Zc, mt, f * smax, 60)
            e = ((X + mu - Zh)[hide] ** 2).mean()
            if e < be:
                best, be = f * smax, e
        return best

    def predict(self, S, XS, iters=100):
        S = list(S)
        n, N = len(XS), self.Zh.shape[1]
        V = self.Vt.T                                       # N x p
        # shrunken projection P = V diag(shrink) V^T
        Pm = (V * self.shrink) @ V.T
        out = np.zeros((n, N))
        xs = XS - self.mu[S]
        x = np.zeros((n, N))
        x[:, S] = xs
        for _ in range(iters):
            xn = x @ Pm
            xn[:, S] = xs
            if np.abs(xn - x).max() < 1e-5:
                x = xn
                break
            x = xn
        out = self.mu + x @ Pm
        out[:, S] = XS
        return out


class FAImp:
    name = "fa"

    def __init__(self, fa):
        self.fa = fa

    def predict(self, S, XS):
        return self.fa.predict_static(S, XS)[0]


class KernelImp:
    """Non-linear imputer: RBF + linear kernel ridge from the revealed benchmarks, fitted on the FA-completed
    history (rows complete on S use observed values, others are completed by the factor model)."""
    name = "kernel"

    def __init__(self, Zh, fa, gammas=(0.02, 0.05, 0.2), lams=(0.1, 1.0), seed=0, w=None):
        self.Zh, self.fa, self.gammas, self.lams, self.seed = Zh, fa, gammas, lams, seed
        self.w = None if w is None else np.asarray(w, float) / np.mean(w)       # recency weights (H6): weighted ridge and weighted validation
        if len(Zh) > 600:                                    # cap training rows for tractability
            sub = np.random.default_rng(seed).choice(len(Zh), 600, replace=False)
            Zh = Zh[sub]
            self.Zh = Zh
            if self.w is not None:
                self.w = self.w[sub] / np.mean(self.w[sub])
        m = ~np.isnan(Zh)
        # complete history with the factor model's posterior given all observed cells
        self.Zc = np.where(m, Zh, fa.heldout_rows(Zh, ~m, m))
        self.mu = np.nanmean(Zh, 0)
        self.m = m
        self._cache = {}

    def predict(self, S, XS):
        S = list(S)
        key = tuple(S)
        if key not in self._cache:
            if len(self._cache) >= 1500:          # bounded (a single-fold run, e.g. the temporal split of a wide board, would hold one fit per distinct S); _fit(S) is deterministic, so results do not change
                self._cache.pop(next(iter(self._cache)))
            self._cache[key] = self._fit(S)
        return self._cache[key](XS)

    def _fit(self, S):
        X, Y = self.Zc[:, S], self.Zc
        n = len(X)
        rng = np.random.default_rng(self.seed)
        idx = rng.permutation(n)
        nv = max(10, n // 5)
        va, tr = idx[:nv], idx[nv:]
        w = np.ones(n) if self.w is None else self.w
        wtr = w[tr] / w[tr].mean()
        ym_tr = (Y[tr] * wtr[:, None]).mean(0)

        def K(A, B, g):
            d = (A ** 2).sum(1)[:, None] + (B ** 2).sum(1)[None] - 2 * A @ B.T
            return np.exp(-g * np.maximum(d, 0) / max(len(S), 1)) + A @ B.T / max(len(S), 1)

        best, be = None, np.inf
        for g in self.gammas:
            for lam in self.lams:
                Kt = K(X[tr], X[tr], g)
                a = np.linalg.solve(Kt + lam * np.diag(1.0 / wtr), Y[tr] - ym_tr)
                e = (((K(X[va], X[tr], g) @ a + ym_tr - Y[va]) ** 2).mean(1) * w[va]).sum() / w[va].sum()
                if e < be:
                    best, be = (g, lam), e
        g, lam = best
        Km = K(X, X, g)
        ym = (Y * w[:, None]).sum(0) / w.sum()
        a = np.linalg.solve(Km + lam * np.diag(1.0 / w), Y - ym)

        def f(XS):
            return K(XS, X, g) @ a + ym
        return f


class EnsImp:
    """Equal-weight average (z-space) of the predictions of several imputers (pre-declared, no tuning)."""
    name = "ens"

    def __init__(self, parts):
        self.parts = parts

    def predict(self, S, XS):
        return np.mean([p.predict(S, XS) for p in self.parts], axis=0)


def greedy_wrap(Zc, cand, kmax, targets=None, g=0.05, lam=0.3, nfold=4, seed=0, max_rows=500):
    """Wrapper greedy selector for a non-linear imputer: forward selection of the benchmark that minimises the
    out-of-fold squared error (history completed by the factor model) of RBF+linear kernel ridge on the targets
    (all benchmarks not yet selected, or `targets`).  Fixed hyper-parameters; the strongest model-free competitor."""
    rng = np.random.default_rng(seed)
    Z = Zc if len(Zc) <= max_rows else Zc[rng.choice(len(Zc), max_rows, replace=False)]
    n, N = Z.shape
    folds = np.array_split(rng.permutation(n), nfold)
    cand = list(cand)
    chosen = []

    def cvsse(S):
        X = Z[:, S]
        sq = (X ** 2).sum(1)
        d = np.maximum(sq[:, None] + sq[None] - 2 * X @ X.T, 0)
        K = np.exp(-g * d / len(S)) + X @ X.T / len(S)
        tg = [j for j in cand if j not in S] if targets is None else list(targets)
        Y = Z[:, tg]
        err = 0.0
        for f in folds:
            tr = np.setdiff1d(np.arange(n), f)
            ym = Y[tr].mean(0)
            a = np.linalg.solve(K[np.ix_(tr, tr)] + lam * np.eye(len(tr)), Y[tr] - ym)
            err += ((K[np.ix_(f, tr)] @ a + ym - Y[f]) ** 2).sum()
        return err

    for _ in range(min(kmax, len(cand))):
        best, bv = None, np.inf
        for j in cand:
            if j in chosen:
                continue
            v = cvsse(chosen + [j])
            if v < bv:
                best, bv = j, v
        chosen.append(best)
    return chosen


# ----------------------------------------------------------------------------------------------------------------
# Helpers for experiments
# ----------------------------------------------------------------------------------------------------------------


def complete_history(Zh, fa):
    m = ~np.isnan(Zh)
    return np.where(m, Zh, fa.heldout_rows(Zh, ~m, m))


def zunit_sse(pred_nat, true_nat, nat_sd, mask=None):
    """Sum of squared errors in z-units over cells (mask True = evaluated), per row."""
    e = ((pred_nat - true_nat) / nat_sd) ** 2
    if mask is not None:
        e = np.where(mask, e, 0.0)
    return e.sum(1)
