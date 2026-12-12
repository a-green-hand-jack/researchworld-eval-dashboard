"""Regression-based GATE estimators and baselines. All use the OBSERVED graph only.
Linear-model estimators: tau_hat = c' beta_hat with c = mean_i [x_i(all treated) - x_i(all control)]."""
import numpy as np
import scipy.sparse as sp


class Features:
    """Per-world precomputation of feature maps z -> X and the counterfactual design rows."""

    def __init__(self, w):
        self.w = w
        n = w.n
        self.Wo, self.do, self.Ao = w.Wo, w.do, w.Aobs
        self.ld = w.ld_obs
        self.dbar = max(self.do.mean(), 1e-9)
        one = np.ones(n); zero = np.zeros(n)
        self.models = {}
        for name in ["frac", "count", "fracdeg", "hop2", "poly3"]:
            X1 = self.X(name, one, one, self.do.astype(float), one); X0 = self.X(name, zero, zero, zero, zero)
            self.models[name] = (X1.mean(0) - X0.mean(0))
        self.exposed_logpi = None

    def expo(self, z):
        g = self.Wo @ z
        return g, self.Ao @ z, self.Wo @ g

    def X(self, name, z, g, c, g2):
        n = len(z); one = np.ones(n); ld = self.ld
        if name == "frac": return np.column_stack([one, z, g])
        if name == "count": return np.column_stack([one, z, c])
        if name == "fracdeg": return np.column_stack([one, z, g, ld, z * ld, g * ld])
        if name == "hop2": return np.column_stack([one, z, g, g2])
        if name == "poly3":
            u = 2 * g - 1
            return np.column_stack([one, z, u, u ** 2, u ** 3])
        raise ValueError(name)

    def dictionary(self, z, g, c, g2):
        ld = self.ld; cb = c / self.dbar
        return np.column_stack([z, g, cb, g2, ld, g * g, z * g, g * ld, z * ld, g ** 3, z * ld * g])


OLS_NAMES = ["frac", "count", "fracdeg", "hop2", "poly3"]


def ols_all(X, Y, cvec, groups):
    """OLS of each column of Y on X; returns est, se_hc, se_cluster, c'(X'X)^{-1}c * n, resid sd.
    Columns are scaled for conditioning; est = c'beta is scale invariant."""
    n, k = X.shape
    sc = np.sqrt((X ** 2).mean(0)); sc[sc == 0] = 1
    Xs = X / sc; cs = cvec / sc
    Q, R = np.linalg.qr(Xs)
    Ri = np.linalg.inv(R)
    beta = Ri @ (Q.T @ Y)
    res = Y - Xs @ beta
    est = cs @ beta
    a = Ri.T @ cs               # c' (X'X)^{-1} = a' Ri^T ... : bread vector
    bread = Ri @ a               # (X'X)^{-1} c, k-vector
    lev = float(a @ a)           # c' (X'X)^{-1} c
    m = Y.shape[1]
    # HC1: var = sum_i (x_i' bread)^2 e_i^2  * n/(n-k)
    h = Xs @ bread                # n-vector: x_i'(X'X)^{-1}c
    v_hc = (h[:, None] ** 2 * res ** 2).sum(0) * n / (n - k)
    # cluster-robust: sum scores within groups then square
    G = groups  # sparse (ngroups x n) indicator
    S = G @ (h[:, None] * res)
    ng = G.shape[0]
    v_cl = (S ** 2).sum(0) * ng / (ng - 1) * (n - 1) / (n - k)
    sd_res = np.sqrt((res ** 2).sum(0) / (n - k))
    return est, np.sqrt(v_hc), np.sqrt(v_cl), lev * np.ones(m), sd_res


def hajek(Y, E1, E0, lp1, lp0):
    """Hajek (ratio) estimator for full-neighbourhood exposure contrasts. Y: n x m. E1,E0 boolean; lp = log exposure probs.
    Returns NaN where one arm has no exposed unit."""
    out = np.full(Y.shape[1], np.nan)
    if E1.sum() == 0 or E0.sum() == 0: return out
    w1 = -lp1[E1]; w1 = np.exp(w1 - w1.max()); w0 = -lp0[E0]; w0 = np.exp(w0 - w0.max())
    m1 = (w1[:, None] * Y[E1]).sum(0) / w1.sum()
    m0 = (w0[:, None] * Y[E0]).sum(0) / w0.sum()
    return m1 - m0
