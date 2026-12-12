"""Factor analysis with missing data (EM, vectorised) and Gaussian conditional prediction.

Model (standardised score space): x = mu + W z + eps, z ~ N(0, I_r), eps ~ N(0, diag(psi)).
Missing cells are NaN in X. mu is learned jointly with W (augmented regression on u = [1, z]).
"""
import numpy as np


def fa_em(X, r, iters=150, psi_floor=0.02, ridge=1e-2, seed=0, tol=1e-5, W0=None):
    M, N = X.shape
    mask = ~np.isnan(X)
    Xz = np.where(mask, X, 0.0)
    n_j = np.maximum(mask.sum(0), 1)
    mu = Xz.sum(0) / n_j
    if r == 0:
        v = (np.where(mask, (X - mu) ** 2, 0).sum(0)) / n_j
        return dict(mu=mu, W=np.zeros((N, 0)), psi=np.maximum(v, psi_floor))
    if W0 is None:
        Xc = np.where(mask, X - mu, 0.0)
        U, s, Vt = np.linalg.svd(Xc, full_matrices=False)
        W = Vt[:r].T * (s[:r] / np.sqrt(max(M, 1)))[None, :]
        W = W + 1e-3 * np.random.default_rng(seed).standard_normal(W.shape)
    else:
        W = W0.copy()
    psi = np.full(N, 0.3)
    ll_old = -np.inf
    I = np.eye(r)
    for it in range(iters):
        ip = mask / psi[None, :]                               # M x N
        A = I[None] + np.einsum('in,nr,ns->irs', ip, W, W)
        P = np.linalg.inv(A)
        R = np.where(mask, X - mu[None, :], 0.0)
        b = np.einsum('in,nr->ir', R / psi[None, :] * mask, W)
        m = np.einsum('irs,is->ir', P, b)                      # posterior mean of z (given current mu)
        # M-step with augmented u = [1, z]
        Ezz = P + np.einsum('ir,is->irs', m, m)
        mz = m + 0 * m
        # E[u] with mu absorbed: regress x on [1, z]; use current-mu-centred m, so mean shift handled by mu update
        # Sufficient stats per column j over observed rows
        Eu = np.concatenate([np.ones((M, 1)), m], 1)           # M x (r+1)
        Euu = np.zeros((M, r + 1, r + 1))
        Euu[:, 0, 0] = 1
        Euu[:, 0, 1:] = m
        Euu[:, 1:, 0] = m
        Euu[:, 1:, 1:] = Ezz
        S = np.einsum('ij,irs->jrs', mask.astype(float), Euu) + ridge * np.diag([0] + [1] * r)[None]
        T = np.einsum('ij,ir->jr', Xz * mask, Eu)              # N x (r+1)  ; note x - mu_old used in m, adjust below
        # m was computed for residual x - mu_old, so E[z | x] = m ; regression of x on [1,z] uses z-moments of x
        # (z posterior mean m is for centred data; treat consistently: x = mu + W z).
        # Cross moment E[x z] = x * m (m already conditions on x); fine for EM.
        Wt = np.linalg.solve(S, T[:, :, None])[:, :, 0]        # N x (r+1)
        mu, W = Wt[:, 0], Wt[:, 1:]
        # psi
        quad = np.einsum('jr,irs,js->ij', Wt, Euu, Wt)
        cross = np.einsum('jr,ir->ij', Wt, Eu) * Xz
        resid = (Xz ** 2 - 2 * cross + quad) * mask
        psi = np.maximum(resid.sum(0) / n_j, psi_floor)
        if it % 10 == 9:
            Rn = np.where(mask, X - mu[None, :], 0)
            ll = -0.5 * (np.where(mask, (Rn) ** 2, 0) / psi[None, :]).sum() / mask.sum()
            if abs(ll - ll_old) < tol:
                break
            ll_old = ll
    return dict(mu=mu, W=W, psi=psi)


def fa_cov(fit):
    W, psi = fit["W"], fit["psi"]
    return W @ W.T + np.diag(psi)


def fa_impute(X, fit):
    """Posterior-mean imputation of missing cells (observed cells kept)."""
    mu, W, psi = fit["mu"], fit["W"], fit["psi"]
    mask = ~np.isnan(X)
    if W.shape[1] == 0:
        return np.where(mask, X, mu[None, :])
    r = W.shape[1]
    ip = mask / psi[None, :]
    A = np.eye(r)[None] + np.einsum('in,nr,ns->irs', ip, W, W)
    P = np.linalg.inv(A)
    R = np.where(mask, X - mu[None, :], 0.0)
    m = np.einsum('irs,is->ir', P, np.einsum('in,nr->ir', R / psi[None, :] * mask, W))
    return np.where(mask, X, mu[None, :] + m @ W.T)
