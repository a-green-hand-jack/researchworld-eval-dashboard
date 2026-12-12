"""Factor analysis / PPCA by EM with missing entries, Gaussian posterior prediction, held-out likelihood.

Model: x = mu + L z + eps, z~N(0,I_r), eps~N(0,diag(psi)).  X is (M, N) with NaN for missing."""
import numpy as np


class FA:
    def __init__(self, r, psi_floor=0.02, iso=False, n_iter=200, tol=1e-6, ridge_L=0.0, seed=0):
        self.r, self.psi_floor, self.iso, self.n_iter, self.tol, self.ridge_L, self.seed = r, psi_floor, iso, n_iter, tol, ridge_L, seed

    # ---------------------------------------------------------------- fitting
    def fit(self, X):
        X = np.asarray(X, float)
        M, N = X.shape
        obs = ~np.isnan(X)
        r = self.r
        mu = np.nanmean(X, 0)
        Xc0 = np.where(obs, X - mu, 0.0)
        if r == 0:
            self.mu, self.L, self.psi = mu, np.zeros((N, 0)), np.maximum(np.nanvar(X, 0), self.psi_floor)
            if self.iso:
                self.psi[:] = self.psi.mean()
            return self
        # init: PCA on mean-imputed data
        u, s, vt = np.linalg.svd(Xc0, full_matrices=False)
        sig2 = (s ** 2) / M
        rr = min(r, len(s))
        psi0 = max(sig2[rr:].mean() if len(sig2) > rr else 0.1, self.psi_floor)
        L = vt[:rr].T * np.sqrt(np.maximum(sig2[:rr] - psi0, 1e-3))
        if rr < r:
            L = np.hstack([L, np.zeros((N, r - rr))])
        psi = np.full(N, psi0) if self.iso else np.maximum(np.nanvar(X, 0) - (L ** 2).sum(1), self.psi_floor)
        complete = obs.all()
        prev = -np.inf
        for it in range(self.n_iter):
            Ez, Ezz_sum_rows = self._estep(X, obs, mu, L, psi, complete)  # Ez (M,r); per-row Ezz handled below
            # M-step
            Ezz = Ezz_sum_rows  # list/array (M, r, r)
            # update mu and L jointly, row by row of L (observed rows only)
            Xc = np.where(obs, X - mu, 0.0)
            newL = np.zeros_like(L)
            newpsi = np.zeros(N)
            if complete:
                S_zz = Ezz.sum(0) if Ezz.ndim == 3 else Ezz
                A = Xc.T @ Ez  # (N, r)
                newL = np.linalg.solve(S_zz + self.ridge_L * np.eye(r), A.T).T
                resid = (Xc ** 2).sum(0) - 2 * (newL * A).sum(1) + np.einsum("jr,rs,js->j", newL, S_zz, newL)
                newpsi = resid / M
            else:
                for j in range(N):
                    o = obs[:, j]
                    S_zz = Ezz[o].sum(0)
                    a = Xc[o, j] @ Ez[o]
                    lj = np.linalg.solve(S_zz + self.ridge_L * np.eye(r), a)
                    newL[j] = lj
                    newpsi[j] = ((Xc[o, j] ** 2).sum() - 2 * lj @ a + lj @ S_zz @ lj) / o.sum()
            if self.iso:
                newpsi = np.full(N, np.average(newpsi, weights=obs.sum(0)))
            L, psi = newL, np.maximum(newpsi, self.psi_floor)
            # mu update: mean of x - L Ez over observed
            if not complete:
                mu = mu + np.array([((X[:, j] - mu[j] - Ez @ L[j])[obs[:, j]]).mean() for j in range(N)])
            if it % 5 == 4 or it == self.n_iter - 1:
                ll = self.loglik_rows(X, mu, L, psi).sum()
                if abs(ll - prev) < self.tol * max(1.0, abs(ll)):
                    break
                prev = ll
        self.mu, self.L, self.psi = mu, L, psi
        self.n_iter_ = it + 1
        return self

    @staticmethod
    def _estep(X, obs, mu, L, psi, complete):
        M, N = X.shape
        r = L.shape[1]
        Xc = np.where(obs, X - mu, 0.0)
        if complete:
            Lp = L / psi[:, None]
            P = np.linalg.inv(np.eye(r) + L.T @ Lp)
            Ez = Xc @ Lp @ P
            Ezz = P * M + Ez.T @ Ez
            return Ez, Ezz  # note: summed form, handled in fit when complete
        Ez = np.zeros((M, r))
        Ezz = np.zeros((M, r, r))
        cache = {}
        for i in range(M):
            o = obs[i]
            key = o.tobytes()
            if key not in cache:
                Lo = L[o]
                Lp = Lo / psi[o][:, None]
                P = np.linalg.inv(np.eye(r) + Lo.T @ Lp)
                cache[key] = (P, Lp @ P)
            P, G = cache[key]
            ez = Xc[i, o] @ G
            Ez[i] = ez
            Ezz[i] = P + np.outer(ez, ez)
        return Ez, Ezz

    # ---------------------------------------------------------------- likelihood
    def cov(self):
        return self.L @ self.L.T + np.diag(self.psi)

    @staticmethod
    def loglik_rows(X, mu, L, psi):
        """Marginal Gaussian log-likelihood of each row (over its observed entries)."""
        M, N = X.shape
        obs = ~np.isnan(X)
        out = np.zeros(M)
        cache = {}
        for i in range(M):
            o = obs[i]
            key = o.tobytes()
            if key not in cache:
                Lo = L[o]
                C = Lo @ Lo.T + np.diag(psi[o])
                sign, logdet = np.linalg.slogdet(C)
                cache[key] = (np.linalg.inv(C), logdet)
            Ci, logdet = cache[key]
            d = X[i, o] - mu[o]
            out[i] = -0.5 * (d @ Ci @ d + logdet + o.sum() * np.log(2 * np.pi))
        return out

    def loglik(self, X):
        return self.loglik_rows(np.asarray(X, float), self.mu, self.L, self.psi)

    # ---------------------------------------------------------------- prediction
    def posterior_P(self, S):
        Ls = self.L[S]
        return np.linalg.inv(np.eye(self.r) + Ls.T @ (Ls / self.psi[S][:, None]))

    def predict(self, Xs, S, return_var=False):
        """Xs (n, |S|) observed (standardised) scores of new models on columns S -> (n, N) predictions."""
        S = np.asarray(S, int)
        if self.r == 0 or len(S) == 0:
            pred = np.tile(self.mu, (np.atleast_2d(Xs).shape[0], 1))
            return (pred, self.psi.copy() * np.ones(self.mu.shape)) if return_var else pred
        P = self.posterior_P(S)
        Ls = self.L[S]
        Ez = (np.asarray(Xs) - self.mu[S]) @ (Ls / self.psi[S][:, None]) @ P
        pred = self.mu + Ez @ self.L.T
        if return_var:
            var = self.psi + np.einsum("jr,rs,js->j", self.L, P, self.L)
            return pred, var
        return pred


def select_rank(X, ranks, n_folds=5, seed=0, **kw):
    """Rank by held-out (history-model) marginal log-likelihood; returns (best_r, {r: mean ll per model})."""
    X = np.asarray(X, float)
    M = X.shape[0]
    rng = np.random.default_rng(seed)
    folds = np.array_split(rng.permutation(M), n_folds)
    res = {}
    for r in ranks:
        lls = []
        for f in folds:
            tr = np.setdiff1d(np.arange(M), f)
            m = FA(r, **kw).fit(X[tr])
            lls.append(m.loglik(X[f]))
        res[r] = float(np.concatenate(lls).mean())
    best = max(res, key=res.get)
    return best, res


class MFAShared:
    """Mixture of K Gaussians with component-specific means and a shared factor-analytic covariance
    Sigma = L L' + diag(psi) (complete data).  Estimable from ~100 history rows where a full mixture of factor analysers is not."""
    def __init__(self, K=2, r=3, psi_floor=0.02, n_iter=100, seed=0, tol=1e-5):
        self.K, self.r, self.psi_floor, self.n_iter, self.seed, self.tol = K, r, psi_floor, n_iter, seed, tol

    def fit(self, X):
        X = np.asarray(X, float); M, N = X.shape; K, r = self.K, self.r
        rng = np.random.default_rng(self.seed)
        # init: k-means++-like on the leading PCs
        fa0 = FA(r, psi_floor=self.psi_floor).fit(X)
        L, psi = fa0.L.copy(), fa0.psi.copy()
        if K == 1:
            self.mus = fa0.mu[None]; self.w = np.ones(1); self.L, self.psi = L, psi; self.n_iter_ = 0; return self
        from sklearn.cluster import KMeans
        lab = KMeans(K, n_init=5, random_state=self.seed).fit_predict(X)
        g = np.eye(K)[lab] * 0.9 + 0.1 / K
        prev = -np.inf
        for it in range(self.n_iter):
            nk = g.sum(0); w = nk / M
            mus = (g.T @ X) / nk[:, None]
            Sg = np.zeros((N, N))
            for c in range(K):
                Xc = X - mus[c]; Sg += (Xc * g[:, [c]]).T @ Xc
            Sg /= M
            for _ in range(5):  # FA EM on the pooled within-component covariance
                Sig = L @ L.T + np.diag(psi)
                beta = L.T @ np.linalg.inv(Sig)
                Ezz = np.eye(r) - beta @ L + beta @ Sg @ beta.T
                L = Sg @ beta.T @ np.linalg.inv(Ezz)
                psi = np.maximum(np.diag(Sg - L @ beta @ Sg), self.psi_floor)
            Sig = L @ L.T + np.diag(psi)
            Si = np.linalg.inv(Sig); sign, logdet = np.linalg.slogdet(Sig)
            ll = np.zeros((M, K))
            for c in range(K):
                d = X - mus[c]
                ll[:, c] = np.log(w[c] + 1e-12) - 0.5 * (np.einsum("ij,jk,ik->i", d, Si, d) + logdet + N * np.log(2 * np.pi))
            mx = ll.max(1, keepdims=True)
            lse = mx[:, 0] + np.log(np.exp(ll - mx).sum(1))
            g = np.exp(ll - lse[:, None])
            tot = lse.sum()
            if abs(tot - prev) < self.tol * abs(tot): break
            prev = tot
        self.mus, self.w, self.L, self.psi = mus, w, L, psi
        self.n_iter_ = it + 1
        return self

    def loglik(self, X):
        X = np.asarray(X, float); N = X.shape[1]
        Sig = self.L @ self.L.T + np.diag(self.psi); Si = np.linalg.inv(Sig); logdet = np.linalg.slogdet(Sig)[1]
        ll = np.stack([np.log(self.w[c] + 1e-12) - 0.5 * (np.einsum("ij,jk,ik->i", X - self.mus[c], Si, X - self.mus[c]) + logdet + N * np.log(2 * np.pi))
                       for c in range(len(self.w))], 1)
        mx = ll.max(1, keepdims=True)
        return mx[:, 0] + np.log(np.exp(ll - mx).sum(1))

    def predict(self, Xs, S):
        S = np.asarray(S, int); Xs = np.atleast_2d(Xs)
        N = self.L.shape[0]; T = np.setdiff1d(np.arange(N), S)
        Sig = self.L @ self.L.T + np.diag(self.psi)
        Sss = Sig[np.ix_(S, S)]; Si = np.linalg.inv(Sss); logdet = np.linalg.slogdet(Sss)[1]
        G = Sig[np.ix_(S, T)].T @ Si  # (T,S)
        K = len(self.w)
        ll = np.stack([np.log(self.w[c] + 1e-12) - 0.5 * (np.einsum("ij,jk,ik->i", Xs - self.mus[c][S], Si, Xs - self.mus[c][S])) for c in range(K)], 1)
        g = np.exp(ll - ll.max(1, keepdims=True)); g /= g.sum(1, keepdims=True)
        out = np.zeros((len(Xs), N))
        out[:, S] = Xs
        for c in range(K):
            out[:, T] += g[:, [c]] * (self.mus[c][T] + (Xs - self.mus[c][S]) @ G.T)
        return out
