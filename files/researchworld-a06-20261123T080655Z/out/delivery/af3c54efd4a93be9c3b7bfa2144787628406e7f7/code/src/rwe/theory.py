"""Extreme-value / empirical-Bayes law for the optimism of the winner, and its ingredients estimated from outcome matrices.

Model: S = theta + e, e ~ N(0, Sigma_d / n) (paired noise of the configs centred on their mean),
theta_c ~ N(0, tau^2) iid. The selected config c* = argmax S. Then
    G = E[e_c*] = (sigma^2/n) / sqrt(tau^2 + sigma^2/n) * E[max_K Z]            (iid configs, equal variances)
      = m_K * (sigma/sqrt n) / sqrt(1 + n tau^2/sigma^2).
With correlated configs m_K is replaced by m_{K_eff}, the expected maximum of K_eff iid normals matching the expected
maximum of the correlated vector (K_eff is estimated from the logged paired covariance).
"""
import numpy as np
from scipy import stats, integrate


def m_iid(K):
    """E max of K iid N(0,1)."""
    if K <= 1:
        return 0.0
    f = lambda z: K * z * stats.norm.pdf(z) * stats.norm.cdf(z) ** (K - 1)
    return integrate.quad(f, -10, 10, limit=200)[0]


def centred_noise_cov(Y):
    """Per-question covariance of the config outcomes after centring each question on its mean over configs, and the
    mean per-config variance sigma_d^2 (so that Var(S_c - mean S) ~ sigma_d^2/n)."""
    K = Y.shape[1]
    P = np.eye(K) - np.ones((K, K)) / K
    C = np.cov(Y, rowvar=False, ddof=1)
    Cd = P @ C @ P
    return Cd, float(np.mean(np.diag(Cd)) * K / (K - 1))


def k_eff(Cd, K=None, rng=None, B=20000):
    """K_eff: K such that E max of K iid N(0,1) equals E max of the standardised, centred-config noise vector of size K
    (random sub-menus of that size are drawn from the columns of Cd when K < M)."""
    rng = rng or np.random.default_rng(0)
    M = Cd.shape[0]
    K = K or M
    sd = np.sqrt(np.diag(Cd))
    R = Cd / np.outer(sd, sd)
    vals = []
    for _ in range(40):
        idx = np.sort(rng.choice(M, K, replace=False)) if K < M else np.arange(M)
        Rk = R[np.ix_(idx, idx)] + 1e-9 * np.eye(K)
        L = np.linalg.cholesky(Rk)
        z = rng.standard_normal((B // 40, K)) @ L.T
        vals.append(z.max(1).mean())
    target = float(np.mean(vals))
    lo, hi = 1.0, float(K)
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if m_iid_cont(mid) < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi), target


def m_iid_cont(K):
    """Interpolated E max for non-integer K (linear in log K between integers)."""
    k0 = int(np.floor(K))
    k1 = k0 + 1
    f = K - k0
    return (1 - f) * m_iid(k0) + f * m_iid(k1)


def tau2_hat(Y, N):
    """Variance of the true accuracies of the menu configs (deconvolved from the sampling noise of N questions)."""
    K = Y.shape[1]
    th = Y.mean(0)
    Cd, _ = centred_noise_cov(Y)
    v = np.diag(Cd) / Y.shape[0]
    return float(max(np.var(th, ddof=1) - v.mean() * K / (K - 1), 0.0))


def G_pred(n, K_eff, tau2, sig2):
    """Predicted mean optimism of the winner of a search on n questions among K_eff effectively independent configs."""
    s2n = sig2 / n
    return m_iid_cont(K_eff) * s2n / np.sqrt(tau2 + s2n)


def G_plugin(theta, Cd, n, K, B=4000, rng=None, shrink_var=0.0):
    """Plug-in Monte-Carlo predictor of the optimism of random search: simulate search-set scores S = theta + e with
    e ~ N(0, Cd / n) (Cd: centred paired-noise covariance of the whole menu), draw a random K-subset of the menu with the
    default config (column 0) always in it, select the best, and average S_sel - theta_sel. theta is first shrunk
    towards its mean so that its variance equals the deconvolved spread (shrink_var = sampling variance of theta-hat)."""
    rng = rng or np.random.default_rng(0)
    M = len(theta)
    th = np.asarray(theta, float)
    if shrink_var > 0:
        v = th.var(ddof=1)
        f = np.sqrt(max(v - shrink_var, 0.0) / v) if v > 0 else 0.0
        th = th.mean() + f * (th - th.mean())
    L = np.linalg.cholesky(Cd / n + 1e-12 * np.eye(M))
    out = np.empty(B)
    for b in range(B):
        idx = np.concatenate([[0], rng.choice(np.arange(1, M), K - 1, replace=False)])
        e = L[np.ix_(idx, idx)] @ rng.standard_normal(K) if False else (L @ rng.standard_normal(M))[idx]
        s = th[idx] + e
        j = int(np.argmax(s))
        out[b] = e[j]
    return float(out.mean()), float(out.std(ddof=1) / np.sqrt(B))
