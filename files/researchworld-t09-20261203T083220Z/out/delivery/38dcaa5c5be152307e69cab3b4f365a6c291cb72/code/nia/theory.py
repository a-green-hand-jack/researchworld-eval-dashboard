"""Population limits for the linear regression estimator under Bernoulli(p) designs (one-hop mechanisms).

Units are independent in (Z_i, K_i) marginally with Z_i ~ Bern(p), K_i ~ Bin(d_i, p), Z_i independent of K_i.
For a linear model with feature set `names`, the population OLS coefficients are
  beta* = A^{-1} b,  A = mean_i E[phi phi'],  b = mean_i E[phi y],
the estimator converges to c' beta*, so the *bias floor* is  c' beta* - GATE  (does not depend on n or sigma).
`var_naive` is the sandwich variance A^{-1} B A^{-1}/n that treats units as independent (exact for a
correctly specified model; it ignores the dependence among units through shared assignments otherwise).
"""
import numpy as np
from scipy.stats import binom

from . import estimators as E


def onehop_population(w, p, names):
    n, nm = w.n, len(names)
    k1 = len(names) + 1
    A = np.zeros((k1, k1))
    bvec = np.zeros(k1)
    c1, c0 = E.corner_bank(w, 1.0), E.corner_bank(w, 0.0)
    c = np.array([c1[x].mean() - c0[x].mean() for x in names])
    cc = np.concatenate([[0.0], c])
    degs = w.deg.astype(int)
    states = {}
    for d in np.unique(degs):
        kk = np.arange(d + 1)
        pm = binom.pmf(kk, d, p)
        z = np.repeat([0.0, 1.0], d + 1)
        k = np.tile(kk.astype(float), 2)
        pi = np.concatenate([(1 - p) * pm, p * pm])
        states[d] = (z, k, pi)

    def phi_y(d, idx):  # features (S x k1) and signal (units x S) for units idx with degree d
        z, k, pi = states[d]
        rho1 = k / d
        bank = E.bank_from(z, rho1, k, np.full_like(z, np.nan), float(d), w.dbar)
        Phi = np.column_stack([np.ones_like(z)] + [bank[x] for x in names])
        y = w.signal_from(z[None, :], rho1[None, :], k[None, :], None, w.a[idx][:, None])
        return Phi, y, pi

    # pass 1: A and b
    for d in np.unique(degs):
        idx = np.flatnonzero(degs == d)
        Phi, y, pi = phi_y(d, idx)
        A += (Phi * pi[:, None]).T @ Phi * len(idx)
        bvec += ((Phi * pi[:, None]).T @ y.T).sum(1)
    A /= n
    bvec /= n
    beta = np.linalg.solve(A, bvec)
    # pass 2: B = mean E[e^2 phi phi'] + sigma^2 A
    B = np.zeros((k1, k1))
    for d in np.unique(degs):
        idx = np.flatnonzero(degs == d)
        Phi, y, pi = phi_y(d, idx)
        res = y - (Phi @ beta)[None, :]  # units x S
        B += (Phi * (pi * (res ** 2).sum(0))[:, None]).T @ Phi
    B = B / n + w.sigma ** 2 * A
    Ai = np.linalg.inv(A)
    var = float(cc @ (Ai @ B @ Ai) @ cc) / n
    gate = w.gate()
    limit = float(c @ beta[1:])
    return dict(limit=limit, floor=limit - gate, var_naive=var, rmse_pred=float(np.sqrt((limit - gate) ** 2 + var)))
