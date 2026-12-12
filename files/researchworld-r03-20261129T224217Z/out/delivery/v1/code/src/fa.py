"""Factor analysis with missing data (EM), posterior prediction for a new row, and the closed forms
used by the greedy selectors.  x = mu + Lambda z + eps, z ~ N(0,I_r), eps ~ N(0, diag(psi)).
All arrays are numpy; X has NaN for missing entries and is assumed standardised on the history.
"""
import numpy as np


class FA:
    def __init__(self, r, psi_floor=0.05, iters=300, tol=1e-6, seed=0):
        self.r, self.psi_floor, self.iters, self.tol, self.seed = r, psi_floor, iters, tol, seed

    # ---------------------------------------------------------------- fit
    def fit(self, X, w=None):
        """w: optional non-negative row weights (recency weighting, round 5); None = the unweighted fit of the first results."""
        M, N = X.shape
        r = self.r
        obs = ~np.isnan(X)
        if w is None:
            self.mu = np.nanmean(X, axis=0)
        else:
            w = np.asarray(w, float) / np.mean(w)
            ow = obs * w[:, None]
            self.mu = np.where(ow.sum(0) > 0, np.where(obs, X, 0.0).T @ w / np.maximum(ow.sum(0), 1e-12), 0.0)
        Xc = np.where(obs, X - self.mu, 0.0)
        rng = np.random.default_rng(self.seed)
        if r > 0:
            # init from SVD of mean-imputed data
            U, s, Vt = np.linalg.svd(Xc, full_matrices=False)
            L = (Vt[:r].T * (s[:r] / np.sqrt(max(M - 1, 1))))
            L = L + 1e-3 * rng.standard_normal(L.shape)
        else:
            L = np.zeros((N, 0))
        var = np.nanvar(X, axis=0) if M > 1 else np.ones(N)
        psi = np.maximum(self.psi_floor, var - (L ** 2).sum(1))
        full = obs.all()
        prev = -np.inf
        for it in range(self.iters):
            if r == 0:
                break
            m, P_list, ll = self._estep(Xc, obs, L, psi, full)
            # M-step (per column; rows where column observed)
            Lnew = np.empty_like(L)
            psinew = np.empty_like(psi)
            mu_shift = np.zeros(N)
            for j in range(N):
                rows = obs[:, j]
                if rows.sum() == 0:
                    Lnew[j] = L[j]; psinew[j] = psi[j]; continue
                mj = m[rows]
                xj = Xc[rows, j]
                if w is None:
                    if full:
                        Szz = M * P_list + mj.T @ mj
                    else:
                        Szz = P_list[rows].sum(0) + mj.T @ mj
                    lj = np.linalg.solve(Szz + 1e-9 * np.eye(r), mj.T @ xj)
                    Lnew[j] = lj
                    res = xj - mj @ lj
                    trterm = float(lj @ (Szz - mj.T @ mj) @ lj)  # sum_i l' P_i l
                    psinew[j] = max(self.psi_floor, (res @ res + trterm) / rows.sum())
                else:
                    wj = w[rows]; mw = mj * wj[:, None]
                    Szz = (P_list * wj.sum() if full else (P_list[rows] * wj[:, None, None]).sum(0)) + mw.T @ mj
                    lj = np.linalg.solve(Szz + 1e-9 * np.eye(r), mw.T @ xj)
                    Lnew[j] = lj
                    res = xj - mj @ lj
                    trterm = float(lj @ (Szz - mw.T @ mj) @ lj)
                    psinew[j] = max(self.psi_floor, ((wj * res) @ res + trterm) / max(wj.sum(), 1e-12))
            L, psi = Lnew, psinew
            if abs(ll - prev) < self.tol * max(1.0, abs(ll)):
                break
            prev = ll
        self.Lam, self.psi = L, psi
        self.n_iter = it + 1
        return self

    def _estep(self, Xc, obs, L, psi, full):
        M, N = Xc.shape
        r = L.shape[1]
        if full:
            Pinv = np.eye(r) + (L / psi[:, None]).T @ L
            P = np.linalg.inv(Pinv)
            m = (Xc / psi) @ L @ P
            ld = np.linalg.slogdet(Pinv)[1] + np.log(psi).sum()
            # marginal loglik for full rows
            Cinv_quad = ((Xc / psi) * Xc).sum(1) - np.einsum('ij,jk,ik->i', (Xc / psi) @ L, P, (Xc / psi) @ L)
            ll = -0.5 * (M * ld + Cinv_quad.sum() + M * N * np.log(2 * np.pi))
            return m, P, ll
        m = np.zeros((M, r)); Ps = np.zeros((M, r, r)); ll = 0.0
        for i in range(M):
            o = obs[i]
            Lo, po = L[o], psi[o]
            Pinv = np.eye(r) + (Lo / po[:, None]).T @ Lo
            P = np.linalg.inv(Pinv)
            b = (Lo / po[:, None]).T @ Xc[i, o]
            m[i] = P @ b; Ps[i] = P
            ll += -0.5 * (np.linalg.slogdet(Pinv)[1] + np.log(po).sum() + (Xc[i, o] ** 2 / po).sum() - b @ P @ b
                          + o.sum() * np.log(2 * np.pi))
        return m, Ps, ll

    # ---------------------------------------------------------------- inference
    def loglik(self, X):
        """Per-row marginal log-likelihood of observed entries under the fitted model."""
        out = np.zeros(X.shape[0])
        if not np.isnan(X).any():
            C = self.Lam @ self.Lam.T + np.diag(self.psi)
            Xc = X - self.mu
            ld = np.linalg.slogdet(C)[1]
            q = np.einsum('ij,ij->i', Xc, np.linalg.solve(C, Xc.T).T)
            return -0.5 * (ld + q + X.shape[1] * np.log(2 * np.pi))
        for i in range(X.shape[0]):
            o = ~np.isnan(X[i])
            if o.sum() == 0:
                continue
            xo = X[i, o] - self.mu[o]
            C = self.Lam[o] @ self.Lam[o].T + np.diag(self.psi[o])
            sgn, ld = np.linalg.slogdet(C)
            out[i] = -0.5 * (ld + xo @ np.linalg.solve(C, xo) + o.sum() * np.log(2 * np.pi))
        return out

    def posterior(self, x_S, S):
        """Posterior mean and covariance of z given observed values x_S (standardised) at indices S."""
        r = self.r
        if len(S) == 0 or r == 0:
            return np.zeros(r), np.eye(r)
        Ls, ps = self.Lam[S], self.psi[S]
        P = np.linalg.inv(np.eye(r) + (Ls / ps[:, None]).T @ Ls)
        m = P @ ((Ls / ps[:, None]).T @ (x_S - self.mu[S]))
        return m, P

    def predict(self, x_S, S, T=None):
        m, P = self.posterior(x_S, S)
        T = np.arange(len(self.mu)) if T is None else np.asarray(T)
        mean = self.mu[T] + self.Lam[T] @ m
        var = self.psi[T] + np.einsum('ij,jk,ik->i', self.Lam[T], P, self.Lam[T])
        return mean, var

    def predict_many(self, Xs, S, T=None):
        """Vectorised over rows: Xs (n, len(S))."""
        r = self.r
        T = np.arange(len(self.mu)) if T is None else np.asarray(T)
        if len(S) == 0 or r == 0:
            mean = np.tile(self.mu[T], (Xs.shape[0], 1))
            var = np.tile(self.psi[T] + (self.Lam[T] ** 2).sum(1), (Xs.shape[0], 1)) if r else np.tile(self.psi[T], (Xs.shape[0], 1))
            return mean, var
        Ls, ps = self.Lam[S], self.psi[S]
        P = np.linalg.inv(np.eye(r) + (Ls / ps[:, None]).T @ Ls)
        Mz = (Xs - self.mu[S]) @ (Ls / ps[:, None]) @ P
        mean = self.mu[T] + Mz @ self.Lam[T].T
        var = self.psi[T] + np.einsum('ij,jk,ik->i', self.Lam[T], P, self.Lam[T])
        return mean, np.tile(var, (Xs.shape[0], 1))

    def expected_sq_error(self, S, T=None):
        """Bayes expected squared error summed over T for observed set S (closed form, no data)."""
        r = self.r
        T = np.arange(len(self.mu)) if T is None else np.asarray(T)
        if r == 0:
            return float(self.psi[T].sum())
        Ls, ps = self.Lam[S], self.psi[S]
        P = np.linalg.inv(np.eye(r) + (Ls / ps[:, None]).T @ Ls) if len(S) else np.eye(r)
        return float(self.psi[T].sum() + np.einsum('ij,jk,ik->', self.Lam[T], P, self.Lam[T]))


# ------------------------------------------------------------------ selectors under the FA model
def greedy_fa(Lam, psi, k, cand=None, W=None, cost=None, criterion='A', exclude_targets_from=None):
    """Greedy selection of k benchmarks.

    criterion 'A'      : maximise the reduction of tr(W P_S), W = Lam'Lam (default; all-benchmark target) or Lam_T'Lam_T.
    criterion 'D'      : maximise 1/2 log det(I + Lam_S' Psi_S^-1 Lam_S)  (mutual information I(z; x_S)).
    criterion 'exact'  : minimise the Bayes error summed over the *complement* of S+j (what is evaluated).
    cost: per-benchmark cost; the greedy score is gain / cost.
    Returns the ordered list of selected indices.
    """
    N, r = Lam.shape
    cand = list(range(N)) if cand is None else list(cand)
    if W is None:
        W = Lam.T @ Lam
    P = np.eye(r)
    S = []
    for _ in range(min(k, len(cand))):
        best, bj = -np.inf, None
        for j in cand:
            if j in S:
                continue
            l = Lam[j]
            den = psi[j] + l @ P @ l
            if criterion == 'A':
                g = (l @ P @ W @ P @ l) / den
            elif criterion == 'D':
                g = 0.5 * np.log1p(l @ P @ l / psi[j])
            elif criterion == 'exact':
                Pn = P - np.outer(P @ l, P @ l) / den
                rest = [t for t in range(N) if t not in S and t != j]
                Lt = Lam[rest]
                g = -(np.einsum('ij,jk,ik->', Lt, Pn, Lt) + psi[rest].sum())
            else:
                raise ValueError(criterion)
            if cost is not None:
                g = g / cost[j] if criterion != 'exact' else g
            if g > best:
                best, bj = g, j
        l = Lam[bj]
        den = psi[bj] + l @ P @ l
        P = P - np.outer(P @ l, P @ l) / den
        S.append(bj)
    return S
