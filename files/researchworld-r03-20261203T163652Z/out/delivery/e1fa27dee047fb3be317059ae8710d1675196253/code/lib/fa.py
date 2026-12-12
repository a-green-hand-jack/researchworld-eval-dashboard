"""Factor analysis  x = mu + W z + eps,  z ~ N(0, I_r),  eps_j ~ N(0, psi_j),  fitted by EM on a matrix with missing entries.

All matrices are standardised benchmark columns (train mean 0, sd 1) with NaN for missing cells.
"""
import numpy as np


def _patterns(mask):
    """Group rows of a boolean mask (n x N) by identical observed pattern -> list of (row_idx, col_idx)."""
    keys = {}
    for i in range(mask.shape[0]):
        keys.setdefault(mask[i].tobytes(), []).append(i)
    return [(np.array(rows), np.flatnonzero(mask[rows[0]])) for rows in keys.values()]


def fa_em(Z, r, n_iter=200, tol=1e-6, psi_floor=1e-2, seed=0):
    """Fit FA with r factors. Returns dict(mu, W, psi)."""
    n, N = Z.shape
    mask = ~np.isnan(Z)
    pats = _patterns(mask)
    Zf = np.where(mask, Z, 0.0)
    mu = np.nansum(Z, 0) / np.maximum(mask.sum(0), 1)
    # init from SVD of mean-imputed matrix
    Zc = np.where(mask, Z - mu, 0.0)
    U, s, Vt = np.linalg.svd(Zc, full_matrices=False)
    r = min(r, len(s))
    W = (Vt[:r].T * (s[:r] / np.sqrt(max(n, 1))))
    res = Zc - (U[:, :r] * s[:r]) @ Vt[:r]
    psi = np.maximum((np.where(mask, res, 0) ** 2).sum(0) / np.maximum(mask.sum(0), 1), psi_floor)
    if r == 0:
        return dict(mu=mu, W=np.zeros((N, 0)), psi=np.maximum(np.nanvar(Z, 0), psi_floor))
    prev = np.inf
    Mk = mask.astype(float)
    for it in range(n_iter):
        m = np.zeros((n, r)); Ezz = np.zeros((n, r, r))
        for rows, o in pats:
            Wo = W[o]; Wp = Wo / psi[o, None]
            P = np.eye(r) + Wo.T @ Wp
            S = np.linalg.inv(P)
            xo = Zf[np.ix_(rows, o)] - mu[o]
            mm = xo @ Wp @ S  # S symmetric
            m[rows] = mm
            Ezz[rows] = S[None] + mm[:, :, None] * mm[:, None, :]
        # M-step per column with intercept: theta_j = (mu_j, W_j)
        E = np.zeros((n, r + 1, r + 1))
        E[:, 0, 0] = 1; E[:, 0, 1:] = m; E[:, 1:, 0] = m; E[:, 1:, 1:] = Ezz
        A = np.einsum("ij,iab->jab", Mk, E)                    # N x (r+1) x (r+1)
        B = np.einsum("ij,ia->ja", Zf, np.concatenate([np.ones((n, 1)), m], 1))  # sum_i x_ij * zt_i
        A += 1e-8 * np.eye(r + 1)
        theta = np.linalg.solve(A, B[:, :, None])[:, :, 0]     # N x (r+1)
        mu, W = theta[:, 0], theta[:, 1:]
        cnt = np.maximum(mask.sum(0), 1)
        qf = np.einsum("ja,jab,jb->j", theta, A, theta)
        sse = (Zf ** 2).sum(0) - 2 * (theta * B).sum(1) + qf
        psi = np.maximum(sse / cnt, psi_floor)
        # approximate monitor: mean psi change
        cur = float(np.log(psi).mean())
        if abs(prev - cur) < tol:
            break
        prev = cur
    return dict(mu=mu, W=W, psi=psi)


def posterior(fa, S, ZS):
    """Posterior mean of z for rows ZS (n x |S|, complete), given observed columns S. Returns (m, cov)."""
    W = fa["W"]; r = W.shape[1]
    if r == 0:
        return np.zeros((ZS.shape[0], 0)), np.zeros((0, 0))
    Ws = W[S]; Wp = Ws / fa["psi"][S, None]
    P = np.eye(r) + Ws.T @ Wp
    cov = np.linalg.inv(P)
    m = (ZS - fa["mu"][S]) @ Wp @ cov
    return m, cov


def predict(fa, S, ZS):
    """Predict all columns (n x N) of rows observed at columns S."""
    m, _ = posterior(fa, S, ZS)
    return fa["mu"] + m @ fa["W"].T


def complete(fa, Z):
    """Fill NaN of Z by the FA posterior mean given each row's observed cells."""
    mask = ~np.isnan(Z); out = Z.copy(); r = fa["W"].shape[1]
    for rows, o in _patterns(mask):
        if len(o) == len(mask[0]):
            continue
        if len(o) == 0:
            out[rows] = fa["mu"]; continue
        m, _ = posterior(fa, o, Z[np.ix_(rows, o)])
        full = fa["mu"] + m @ fa["W"].T
        sub = out[rows]; sub[np.isnan(sub)] = full[np.isnan(sub)]; out[rows] = sub
    return out
