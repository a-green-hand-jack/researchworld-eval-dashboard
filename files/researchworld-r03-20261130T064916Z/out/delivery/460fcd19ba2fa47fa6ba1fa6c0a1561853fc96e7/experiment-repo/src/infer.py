"""Inference methods: from the k observed scores of a new model to predictions of all benchmarks.
All operate in the (transformed) standardised space of the history.  Interface:
    m = Method(...).prepare(Xh)       # Xh (M,N) standardised history, may contain NaN
    m.predict(Xs, S) -> (n, N)        # Xs (n,|S|) standardised observed scores
FA-based methods also expose predict_var(S) -> (N,) predictive variance (identical for all new models)."""
import numpy as np
from fa import FA, select_rank
from scipy.stats import norm


# ------------------------------------------------------------------ preprocessing / transforms
class Preproc:
    """kind: 'none' | 'rank' (rank-normal) | 'logit'.  forward: raw -> model space; inverse: model space -> raw std units.
    Output of `std_raw` is the history-standardised raw scale in which all errors are reported."""
    def __init__(self, kind="none"):
        self.kind = kind

    def fit(self, Xraw):
        X = np.asarray(Xraw, float)
        self.m = np.nanmean(X, 0); self.s = np.nanstd(X, 0) + 1e-12
        self.raw_s = self.s
        if self.kind == "rank":
            self.sorted = [np.sort(X[~np.isnan(X[:, j]), j]) for j in range(X.shape[1])]
        elif self.kind == "logit":
            self.lg = np.array([np.nanmin(X[:, j]) > 0 and np.nanmax(X[:, j]) < 1 for j in range(X.shape[1])])
            Y = self._lg(X)
            self.m2 = np.nanmean(Y, 0); self.s2 = np.nanstd(Y, 0) + 1e-12
        return self

    def _lg(self, X):
        Y = X.copy()
        c = np.clip(X[:, self.lg], 1e-3, 1 - 1e-3)
        Y[:, self.lg] = np.log(c / (1 - c))
        return Y

    def std_raw(self, X):
        return (X - self.m) / self.s

    def forward(self, X):
        X = np.asarray(X, float)
        if self.kind == "none":
            return (X - self.m) / self.s
        if self.kind == "logit":
            return (self._lg(X) - self.m2) / self.s2
        out = np.full_like(X, np.nan)
        for j in range(X.shape[1]):
            v = self.sorted[j]; n = len(v)
            lev = (np.arange(n) + 0.5) / n
            ok = ~np.isnan(X[:, j])
            out[ok, j] = norm.ppf(np.clip(np.interp(X[ok, j], v, lev), 0.5 / n, 1 - 0.5 / n))
        return out

    def inverse(self, Y):
        """model space -> raw standardised units (history mean 0, sd 1)"""
        Y = np.asarray(Y, float)
        if self.kind == "none":
            return Y
        if self.kind == "logit":
            Z = Y * self.s2 + self.m2
            R = Z.copy()
            R[:, self.lg] = 1 / (1 + np.exp(-Z[:, self.lg]))
            return (R - self.m) / self.s
        out = np.empty_like(Y)
        for j in range(Y.shape[1]):
            v = self.sorted[j]; n = len(v)
            lev = (np.arange(n) + 0.5) / n
            out[:, j] = np.interp(norm.cdf(Y[:, j]), lev, v)
        return (out - self.m) / self.s


# ------------------------------------------------------------------ soft-impute
def soft_impute(X, lam, n_iter=200, tol=1e-4, init=None):
    obs = ~np.isnan(X)
    Z = np.where(obs, X, 0.0) if init is None else np.where(obs, X, init)
    prev = None
    for _ in range(n_iter):
        U, s, Vt = np.linalg.svd(Z, full_matrices=False)
        s = np.maximum(s - lam, 0)
        k = (s > 0).sum()
        Zh = (U[:, :k] * s[:k]) @ Vt[:k]
        Zn = np.where(obs, X, Zh)
        if prev is not None and np.linalg.norm(Zn - Z) <= tol * (np.linalg.norm(Z) + 1e-12):
            Z = Zn
            break
        Z = Zn
    return Z, Zh


class MeanBaseline:
    name = "mean"
    def prepare(self, Xh):
        self.N = Xh.shape[1]; self.mu = np.nanmean(Xh, 0); return self
    def predict(self, Xs, S):
        return np.tile(self.mu, (len(Xs), 1))


class OneFactor:
    """mean of the observed standardised scores, then one OLS regression per target"""
    name = "onefactor"
    def prepare(self, Xh):
        self.Xh = np.where(np.isnan(Xh), 0.0, Xh); return self
    def predict(self, Xs, S):
        S = list(S)
        sh = self.Xh[:, S].mean(1); st = np.asarray(Xs).mean(1)
        sc = sh - sh.mean()
        b = (sc @ self.Xh) / (sc @ sc + 1e-9)
        a = self.Xh.mean(0) - b * sh.mean()
        return a + np.outer(st, b)


class Ridge:
    """multi-output ridge from the observed set; alpha by closed-form leave-one-model-out on the history (complement targets).
    history NaNs must be filled first (Xh_fill)."""
    name = "ridge"
    def __init__(self, alphas=(0.01, 0.1, 1, 3, 10, 30, 100, 300, 1000)):
        self.alphas = alphas
    def prepare(self, Xh, Xh_fill=None):
        self.Y = Xh_fill if Xh_fill is not None else Xh
        return self
    def predict(self, Xs, S):
        S = list(S); Y = self.Y; N = Y.shape[1]
        A = Y[:, S]; mu_a = A.mean(0); A = A - mu_a; mu_y = Y.mean(0); Yc = Y - mu_y
        T = np.setdiff1d(np.arange(N), S)
        U, s, Vt = np.linalg.svd(A, full_matrices=False)
        UtY = U.T @ Yc[:, T]
        best, ba = np.inf, None
        for a in self.alphas:
            d = s ** 2 / (s ** 2 + a)
            H = (U * d) @ U.T
            res = Yc[:, T] - H @ Yc[:, T]
            loo = res / (1 - np.diag(H) - 1.0 / len(Y))[:, None]
            e = (loo ** 2).mean()
            if e < best:
                best, ba = e, a
        self.alpha_ = ba
        B = Vt.T @ ((s / (s ** 2 + ba))[:, None] * (U.T @ Yc))
        return mu_y + (np.asarray(Xs) - mu_a) @ B


class KNN:
    name = "knn"
    def __init__(self, Ks=(2, 3, 5, 8, 12, 20)):
        self.Ks = Ks
    def prepare(self, Xh, Xh_fill=None):
        self.Y = Xh_fill if Xh_fill is not None else Xh; return self
    def predict(self, Xs, S):
        S = list(S); Y = self.Y; M, N = Y.shape
        A = Y[:, S]
        D = ((A[:, None, :] - A[None, :, :]) ** 2).sum(-1); np.fill_diagonal(D, np.inf)
        T = np.setdiff1d(np.arange(N), S)
        order = np.argsort(D, 1)
        best, bK = np.inf, None
        for K in self.Ks:
            if K >= M - 1: continue
            pred = Y[order[:, :K]].mean(1)
            e = ((pred[:, T] - Y[:, T]) ** 2).mean()
            if e < best: best, bK = e, K
        self.K_ = bK
        Dt = ((np.asarray(Xs)[:, None, :] - A[None]) ** 2).sum(-1)
        idx = np.argsort(Dt, 1)[:, :bK]
        return Y[idx].mean(1)


class SoftImpute:
    """Mazumder et al. soft-impute; lambda chosen by history-only CV (history rows with only S observed), rows of the test batch
    are stacked with the history (transductive over the observed S scores only)."""
    name = "softimpute"
    def __init__(self, lam_grid=(0.005, 0.015, 0.05), n_folds=2, seed=0, tune_k=10):
        self.lam_grid, self.n_folds, self.seed, self.tune_k = lam_grid, n_folds, seed, tune_k
        self._lam = {}
    def prepare(self, Xh):
        self.Xh = Xh; self.s1 = np.linalg.svd(np.where(np.isnan(Xh), 0, Xh), compute_uv=False)[0]
        return self
    def tune(self, S):
        S = list(S); X = self.Xh; M, N = X.shape
        rng = np.random.default_rng(self.seed)
        folds = np.array_split(rng.permutation(M), self.n_folds)
        T = np.setdiff1d(np.arange(N), S)
        errs = np.zeros(len(self.lam_grid))
        for f in folds:
            Xc = X.copy(); mask = np.ones(N, bool); mask[S] = False
            sub = Xc[np.ix_(f, np.arange(N))]; sub[:, mask] = np.nan; Xc[f] = sub
            for q, l in enumerate(self.lam_grid):
                Z, Zh = soft_impute(Xc, l * self.s1)
                e = np.nanmean((Zh[np.ix_(f, T)] - X[np.ix_(f, T)]) ** 2)
                errs[q] += e
        return self.lam_grid[int(np.argmin(errs))]
    def predict(self, Xs, S):
        S = list(S)
        if "lam" not in self._lam:  # tuned once per split (random S of size tune_k), history rows only
            S0 = list(np.random.default_rng(self.seed).choice(self.Xh.shape[1], self.tune_k, replace=False))
            self._lam["lam"] = self.tune(S0)
        lam = self._lam["lam"]
        n = len(Xs); N = self.Xh.shape[1]
        new = np.full((n, N), np.nan); new[:, S] = Xs
        Z, Zh = soft_impute(np.vstack([self.Xh, new]), lam * self.s1)
        return Zh[-n:]


class Trees:
    """multi-output extremely-randomised trees S -> all (the nonlinear / MissForest-style comparator)"""
    name = "trees"
    def __init__(self, n_estimators=60, seed=0):
        self.n, self.seed = n_estimators, seed
    def prepare(self, Xh, Xh_fill=None):
        self.Y = Xh_fill if Xh_fill is not None else Xh; return self
    def predict(self, Xs, S):
        from sklearn.ensemble import ExtraTreesRegressor
        S = list(S)
        m = ExtraTreesRegressor(self.n, min_samples_leaf=2, max_features=1.0, random_state=self.seed, n_jobs=1).fit(self.Y[:, S], self.Y)
        return m.predict(np.asarray(Xs))


class FAInfer:
    """Factor-analysis / PPCA posterior mean (ours); rank by held-out likelihood on the history models"""
    def __init__(self, r="cv", iso=False, ranks=range(0, 11), psi_floor=0.02, seed=0, name="fa"):
        self.r, self.iso, self.ranks, self.psi_floor, self.seed, self.name = r, iso, ranks, psi_floor, seed, name
    def prepare(self, Xh):
        if self.r == "cv":
            ranks = [q for q in self.ranks if q < Xh.shape[1] // 2]
            self.r_, self.ll_ = select_rank(Xh, ranks, seed=self.seed, iso=self.iso, psi_floor=self.psi_floor)
        else:
            self.r_ = self.r
        self.fa = FA(self.r_, iso=self.iso, psi_floor=self.psi_floor).fit(Xh)
        return self
    def predict(self, Xs, S):
        return self.fa.predict(Xs, S)
    def predict_var(self, S):
        return self.fa.predict(np.zeros((1, len(S))), S, return_var=True)[1]


class MFAInfer:
    """Shared-covariance mixture (component means differ): K in {1,2,3} by held-out likelihood on the history, r from the FA fit."""
    name = "mfa"
    def __init__(self, r, Ks=(1, 2, 3), seed=0):
        self.r, self.Ks, self.seed = r, Ks, seed
    def prepare(self, Xh):
        from fa import MFAShared
        M = Xh.shape[0]; rng = np.random.default_rng(self.seed); folds = np.array_split(rng.permutation(M), 5)
        best, bK = -np.inf, 1
        for K in self.Ks:
            ll = []
            for f in folds:
                tr = np.setdiff1d(np.arange(M), f)
                ll.append(MFAShared(K, self.r, seed=self.seed).fit(Xh[tr]).loglik(Xh[f]))
            m = np.concatenate(ll).mean()
            if m > best: best, bK = m, K
        self.K_ = bK
        self.m = MFAShared(bK, self.r, seed=self.seed).fit(Xh)
        return self
    def predict(self, Xs, S):
        return self.m.predict(Xs, S)


class FATaskCV:
    """FA posterior mean with the rank chosen *for the task*: for the observed set S, the rank minimising the 5-fold cross-fitted history error of
    predicting the other benchmarks from S (history rows only).  Fold models are fitted once per rank; the choice is per S."""
    name = "fa_tcv"
    def __init__(self, ranks=(1, 2, 3, 4, 6, 8, 12, 16, 24), n_folds=5, seed=0, psi_floor=0.02):
        self.ranks, self.n_folds, self.seed, self.psi_floor = ranks, n_folds, seed, psi_floor
    def prepare(self, Xh):
        M, N = Xh.shape; self.Xh = Xh
        self.ranks = [r for r in self.ranks if r < N]
        rng = np.random.default_rng(self.seed); self.folds = np.array_split(rng.permutation(M), self.n_folds)
        self.fold_fa = {r: [FA(r, psi_floor=self.psi_floor).fit(np.delete(Xh, f, 0)) for f in self.folds] for r in self.ranks}
        self.full = {r: FA(r, psi_floor=self.psi_floor).fit(Xh) for r in self.ranks}
        self._cache = {}
        return self
    def choose(self, S):
        key = tuple(sorted(S))
        if key not in self._cache:
            S = list(key); T = np.setdiff1d(np.arange(self.Xh.shape[1]), S); err = {}
            for r in self.ranks:
                e = 0.0
                for f, ff in zip(self.folds, self.fold_fa[r]):
                    e += ((ff.predict(self.Xh[f][:, S], S)[:, T] - self.Xh[f][:, T]) ** 2).sum()
                err[r] = e
            self._cache[key] = min(err, key=err.get)
        return self._cache[key]
    def predict(self, Xs, S):
        S = list(S); self.r_last = self.choose(S)
        # the cache key is order-free; predict with the matching column order
        return self.full[self.r_last].predict(Xs, S)
