"""Factor analysis (probabilistic low-rank) with missing cells, Soft-Impute, and new-row posteriors.
Scores are standardised per benchmark on the history (z). z_i = W u_i + eps, u ~ N(0, I), eps_j ~ N(0, psi_j)."""
import numpy as np


def standardise(X):
    """X: M x N array with NaN. Returns Z (0 at missing), mask (float), mu, sd (per column, from observed cells)."""
    mask = ~np.isnan(X)
    n = mask.sum(0)
    mu = np.where(n > 0, np.nansum(X, 0) / np.maximum(n, 1), 0.0)
    d = np.where(mask, X - mu, 0.0)
    sd = np.sqrt((d ** 2).sum(0) / np.maximum(n - 1, 1))
    sd = np.where(sd > 1e-9, sd, 1.0)
    Z = d / sd
    return Z, mask.astype(float), mu, sd


def fit_fa(Z, mask, r, n_iter=200, tol=1e-4, psi_min=0.02, lam=1e-3, W0=None, psi0=None):
    M, N = Z.shape
    r = min(r, M, N) if W0 is None else r   # a history with fewer rows than the rank (small temporal folds): the fit has min(M, N) factors
    if W0 is None:
        Zi = Z  # missing already 0 (= column mean)
        U, s, Vt = np.linalg.svd(Zi, full_matrices=False)
        W = (Vt[:r].T * s[:r] / np.sqrt(M)) * 0.8
        psi = np.maximum(((Z ** 2 * mask).sum(0) / np.maximum(mask.sum(0), 1)) - (W ** 2).sum(1), 0.1)
    else:
        W, psi = W0.copy(), psi0.copy()
    I = np.eye(r)
    nj = np.maximum(mask.sum(0), 1)
    Zm = Z * mask
    ss = (Zm * Z).sum(0)
    for it in range(n_iter):
        outer = (W[:, :, None] * W[:, None, :] / psi[:, None, None]).reshape(N, r * r)
        A = I + (mask @ outer).reshape(M, r, r)
        Ainv = np.linalg.inv(A)
        b = (Zm / psi) @ W
        Eu = np.einsum('mrs,ms->mr', Ainv, b)
        Euu = (Ainv + Eu[:, :, None] * Eu[:, None, :]).reshape(M, r * r)
        Sj = (mask.T @ Euu).reshape(N, r, r) + lam * I
        tj = Zm.T @ Eu
        Wn = np.linalg.solve(Sj, tj[:, :, None])[:, :, 0]
        psin = (ss - 2 * (Wn * tj).sum(1) + np.einsum('jr,jrs,js->j', Wn, Sj - lam * I, Wn)) / nj
        psin = np.maximum(psin, psi_min)
        delta = max(np.abs(Wn - W).max(), np.abs(psin - psi).max())
        W, psi = Wn, psin
        if delta < tol:
            break
    # rotate to principal axes of W (columns orthogonal, decreasing strength)
    U, s, Vt = np.linalg.svd(W, full_matrices=False)
    return U * s, psi


def posterior_new(W, psi, S, zS):
    """Posterior of the latent vector of new rows observed on columns S. zS: B x k. Returns mean B x r, A^-1 (r x r)."""
    WS = W[S]
    r = W.shape[1]
    A = np.eye(r) + (WS / psi[S, None]).T @ WS
    Ainv = np.linalg.inv(A)
    mean = (zS / psi[S]) @ WS @ Ainv
    return mean, Ainv


def predict_fa(W, psi, S, T, zS):
    """Posterior mean and predictive sd on T (B x |T|) for new rows observed on S."""
    mean, Ainv = posterior_new(W, psi, S, zS)
    WT = W[T]
    var = psi[T] + np.einsum('jr,rs,js->j', WT, Ainv, WT)
    return mean @ WT.T, np.sqrt(var)


def cell_folds(mask, n_folds=5, seed=0):
    rng = np.random.default_rng(seed)
    idx = np.argwhere(mask > 0)
    f = rng.integers(0, n_folds, len(idx))
    return idx, f


def cv_fa(Z, mask, ranks, n_folds=5, seed=0, n_iter=100):
    """Cell-masked CV RMSE (z units) of FA posterior-mean imputation for each rank."""
    idx, f = cell_folds(mask, n_folds, seed)
    err = np.zeros(len(ranks))
    cnt = 0
    for k in range(n_folds):
        te = idx[f == k]
        m2 = mask.copy(); m2[te[:, 0], te[:, 1]] = 0
        Z2 = Z * m2
        for a, r in enumerate(ranks):
            W, psi = fit_fa(Z2, m2, r, n_iter=n_iter)
            M, N = Z.shape
            outer = (W[:, :, None] * W[:, None, :] / psi[:, None, None]).reshape(N, r * r)
            A = np.linalg.inv(np.eye(r) + (m2 @ outer).reshape(M, r, r))
            Eu = np.einsum('mrs,ms->mr', A, (Z2 / psi) @ W)
            pred = (Eu @ W.T)[te[:, 0], te[:, 1]]
            err[a] += ((pred - Z[te[:, 0], te[:, 1]]) ** 2).sum()
        cnt += len(te)
    return np.sqrt(err / cnt)


def soft_impute(Z, mask, lam, n_iter=150, tol=1e-5, init=None):
    """Mazumder et al. Soft-Impute. Returns completed matrix and the shrunk factors (U, d, Vt) with d = (s-lam)+."""
    Zh = np.zeros_like(Z) if init is None else init
    for it in range(n_iter):
        Zf = Z * mask + Zh * (1 - mask)
        U, s, Vt = np.linalg.svd(Zf, full_matrices=False)
        d = np.maximum(s - lam, 0)
        Zn = (U * d) @ Vt
        if np.linalg.norm(Zn - Zh) <= tol * (np.linalg.norm(Zh) + 1e-12):
            Zh = Zn; break
        Zh = Zn
    Zf = Z * mask + Zh * (1 - mask)
    U, s, Vt = np.linalg.svd(Zf, full_matrices=False)
    d = np.maximum(s - lam, 0)
    return (U * d) @ Vt, (U, d, Vt)


def cv_soft_impute(Z, mask, lams, n_folds=5, seed=0):
    idx, f = cell_folds(mask, n_folds, seed)
    err = np.zeros(len(lams)); cnt = 0
    for k in range(n_folds):
        te = idx[f == k]
        m2 = mask.copy(); m2[te[:, 0], te[:, 1]] = 0
        Zh = None
        for a in range(len(lams) - 1, -1, -1):  # warm start from larger lambda
            Zh, _ = soft_impute(Z * m2, m2, lams[a], n_iter=60, init=Zh)
            err[a] += ((Zh[te[:, 0], te[:, 1]] - Z[te[:, 0], te[:, 1]]) ** 2).sum()
        cnt += len(te)
    return np.sqrt(err / cnt)


def group_folds(groups, n_folds, seed):
    """Assign every row to one of n_folds so that rows of one group (family) share a fold."""
    rng = np.random.default_rng(seed)
    u = np.unique(groups); rng.shuffle(u)
    fid = {g: i % n_folds for i, g in enumerate(u)}
    return np.array([fid[g] for g in groups])


def cv_new_row(Z, mask, ranks, lams, ks, groups=None, n_folds=5, seed=0, fa_iter=80, si_iter=60, n_rep=2):
    """Nested CV on the history that mimics the task: hold out rows; for each held-out row reveal k random observed
    columns and predict the remaining observed ones. Returns mse_fa[len(ks), len(ranks)], mse_si[len(ks), len(lams)]
    (z units), pooled over held-out rows and n_rep random reveals."""
    rng = np.random.default_rng(seed)
    M, N = Z.shape
    fold_of = rng.integers(0, n_folds, M) if groups is None else group_folds(groups, n_folds, seed)
    se_fa = np.zeros((len(ks), len(ranks))); se_si = np.zeros((len(ks), len(lams))); cnt = np.zeros(len(ks))
    for f in range(n_folds):
        te = np.where(fold_of == f)[0]; tr = np.where(fold_of != f)[0]
        if len(te) == 0: continue
        fits = [fit_fa(Z[tr], mask[tr], r, n_iter=fa_iter) for r in ranks]
        sis = []
        Zh = None
        for lam in lams[::-1]:
            Zh, (U, d, Vt) = soft_impute(Z[tr], mask[tr], lam, n_iter=si_iter, init=Zh)
            q = d > 1e-8
            sis.append((Vt.T[:, q] * np.sqrt(d[q]), lam))
        sis = sis[::-1]
        for i in te:
            obs = np.where(mask[i] > 0)[0]
            for ki, k in enumerate(ks):
                if len(obs) < k + 3: continue
                for _ in range(n_rep):
                    S = rng.choice(obs, k, replace=False)
                    Tt = np.setdiff1d(obs, S)
                    zS = Z[i, S][None]
                    for ri, (W, psi) in enumerate(fits):
                        mu_, _ = predict_fa(W, psi, S, Tt, zS)
                        se_fa[ki, ri] += ((mu_[0] - Z[i, Tt]) ** 2).mean()
                    for li, (B, lam) in enumerate(sis):
                        Bs = B[S]
                        a = np.linalg.solve(Bs.T @ Bs + lam * np.eye(Bs.shape[1]), Bs.T @ zS.T)
                        se_si[ki, li] += (((B[Tt] @ a)[:, 0] - Z[i, Tt]) ** 2).mean()
                    cnt[ki] += 1
    c = np.maximum(cnt, 1)[:, None]
    return se_fa / c, se_si / c, cnt
