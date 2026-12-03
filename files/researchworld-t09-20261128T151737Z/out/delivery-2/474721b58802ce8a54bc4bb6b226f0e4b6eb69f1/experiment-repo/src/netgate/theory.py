"""Population (design-level) quantities of the regression GATE estimator, computed WITHOUT fitting any data:
  theta* = (E Q)^-1 E[Phi'y]   least-squares projection over the randomisation distribution,
  B      = Dphi' theta* - tau  extrapolation bias,
  L      = Dphi' Q^-1 Dphi     corner leverage, Z0/Z1 Mahalanobis corner distances,
  V_sand = Dphi' Q^-1 Omega Q^-1 Dphi / n  design-level sandwich variance (Omega = Cov_design of n^-1/2 sum_i phi_i e_i).
Exact (Binomial) version for Bernoulli designs on homogeneous responses; Monte Carlo version for anything else."""
from __future__ import annotations
import numpy as np
from scipy.stats import binom
from . import estimators as E
from .outcomes import h_fun, h_prime


def _corner_stats(Q, dphi, mu_phi, phi1, phi0):
    """Q includes the intercept (first column).  Mahalanobis corner distances use the non-intercept covariance."""
    Qi = np.linalg.inv(Q)
    L = float(dphi @ Qi @ dphi)
    S = Q[1:, 1:] - np.outer(mu_phi[1:], mu_phi[1:])
    Si = np.linalg.inv(S)
    z1 = float(np.sqrt((phi1[1:] - mu_phi[1:]) @ Si @ (phi1[1:] - mu_phi[1:])))
    z0 = float(np.sqrt((phi0[1:] - mu_phi[1:]) @ Si @ (phi0[1:] - mu_phi[1:])))
    return L, z1, z0


def exact_bernoulli(deg, p, kind, par, beta, gamma, feature="L"):
    """Exact design projection for a Bernoulli(p) design, 1-hop response gamma*h(g1)+beta*z (homogeneous beta, gamma),
    features from E.FEATURES[feature] using only (z, g1).  Sums over the empirical degree distribution with
    Binomial(d,p) neighbour counts (z_i is independent of its neighbours' draws).  alpha_i and the frozen eps_i enter
    only the intercept (the model has one), so they do not change Dphi' theta*."""
    class _C:  # minimal context for the feature maps that need only z, e1
        pass
    ctx = _C()
    ds, cnt = np.unique(deg.astype(int), return_counts=True)
    rows, w, ys = [], [], []
    for d, m in zip(ds, cnt):
        k = np.arange(d + 1)
        pk = binom.pmf(k, d, p)
        g = k / d
        for zv, pz in ((0.0, 1 - p), (1.0, p)):
            x = dict(z=np.full_like(g, zv), e1=g)
            cols = [np.ones_like(g)] + E.FEATURES[feature](x, ctx)
            rows.append(np.column_stack(cols))
            w.append(m / deg.size * pk * pz)
            ys.append(beta * zv + gamma * h_fun(kind, par, g))
    Phi, w, y = np.vstack(rows), np.concatenate(w), np.concatenate(ys)
    Q = (Phi * w[:, None]).T @ Phi
    b = (Phi * w[:, None]).T @ y
    theta = np.linalg.solve(Q, b)
    x1 = dict(z=np.ones(1), e1=np.ones(1)); x0 = dict(z=np.zeros(1), e1=np.zeros(1))
    phi1 = np.column_stack([np.ones(1)] + E.FEATURES[feature](x1, ctx))[0]
    phi0 = np.column_stack([np.ones(1)] + E.FEATURES[feature](x0, ctx))[0]
    dphi = phi1 - phi0
    tau = beta + gamma
    mu_phi = Q[:, 0]
    L, z1, z0 = _corner_stats(Q, dphi, mu_phi, phi1, phi0)
    return dict(theta=theta, bias=float(dphi @ theta - tau), L=L, Z1=z1, Z0=z0, tau=tau)


def tangent_bias(kind, par, p, beta=0.0, gamma=1.0):
    """Large-degree limit: gamma [h'(p) - (h(1)-h(0))] (the secant of the normalised h is 1)."""
    return float(gamma * (h_prime(kind, par, np.array([p]))[0] - 1.0))


def mc_projection(ctx, om, feature, R=600, seed=1, chunk=None, fixed=None):
    """Monte Carlo projection and sandwich over the design for any response / design.
    `feature` is a key of E.FEATURES, 'O' (oracle map at the TRUE curvature) or a callable x,ctx -> columns.
    Two passes over the same R design draws: (1) Q, b; (2) Omega.  Returns dict(theta, bias, L, Z1, Z0, V_sand, V_iid,
    tau, resid_var)."""
    d = ctx.design
    n = ctx.n

    def phi_of(z):
        if feature == "O":
            return om.oracle_phi(z)
        return E.design_matrix(ctx, feature, ctx.expo(z))

    if feature == "O":
        phi1, phi0 = om.oracle_phi(ctx.ones), om.oracle_phi(ctx.zeros)
    else:
        phi1 = E.design_matrix(ctx, feature, ctx.corner(1)); phi0 = E.design_matrix(ctx, feature, ctx.corner(0))
    dphi = (phi1 - phi0).mean(0)
    q = phi1.shape[1]

    def draws():
        rng = np.random.default_rng(seed)
        for _ in range(R):
            yield d.draw(rng)

    Q = np.zeros((q, q)); b = np.zeros(q); sy = 0.0
    for z in draws():
        P = phi_of(z); y = om.y(z)
        Q += P.T @ P / n; b += P.T @ y / n
    Q /= R; b /= R
    theta = np.linalg.solve(Q, b)
    S = np.zeros((R, q)); rv = 0.0
    for r, z in enumerate(draws()):
        P = phi_of(z); e = om.y(z) - P @ theta
        S[r] = P.T @ e / np.sqrt(n); rv += (e ** 2).mean()
    rv /= R
    Om = np.cov(S.T) if q > 1 else np.array([[S.var(ddof=1)]])
    Qi = np.linalg.inv(Q)
    mu_phi = Q[:, 0]
    L, z1, z0 = _corner_stats(Q, dphi, mu_phi, phi1.mean(0), phi0.mean(0))
    return dict(theta=theta, bias=float(dphi @ theta - om.tau), L=L, Z1=z1, Z0=z0,
                V_sand=float(dphi @ Qi @ Om @ Qi @ dphi / n), V_iid=float(rv * L / n),
                V_noise=float(om.sigma_e ** 2 * L / n), resid_var=rv, tau=om.tau, mean_S=S.mean(0))
