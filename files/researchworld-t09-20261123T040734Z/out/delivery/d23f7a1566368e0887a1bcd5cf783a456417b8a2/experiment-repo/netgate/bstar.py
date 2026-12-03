"""Exact worst-case bias of the regression weights (PREREG amendment A2, from idea-repo#7 H10).

tau_hat = D'beta_hat = sum_i w_i y_i with w = X (X'X)^-1 D (X = feature matrix of REG-L: 1, z, g1).  For a response
y_i = a + b z_i + h(g_i) with h'' integrable and h(0) = 0, the line part of h is reproduced exactly and
    bias(h) = sum_i w_i h(g_i) - (h(1) - h(0)) = int_0^1 h''(t) K(t) dt,   K(t) = sum_i w_i (g_i - t)_+ - (1 - t)_+ ,
so that sup over |h''| <= M of |bias| = M * int_0^1 |K(t)| dt.  The weights use the realised assignment only (graph and design),
not the outcomes."""
import numpy as np

from . import estimators as E

TGRID = np.linspace(0.0, 1.0, 201)


def kernel(ctx, spec, st, feat="REG-L", tgrid=TGRID):
    f = E.FEATURES[feat]
    Phi = f(st, ctx, spec)
    D = (f(ctx.corner(1), ctx, spec) - f(ctx.corner(0), ctx, spec)).mean(0)
    a = np.linalg.pinv(Phi.T @ Phi) @ D
    w = Phi @ a
    g = st["g1"]
    # sum_i w_i (g_i - t)_+ on the grid, via sorting
    order = np.argsort(g)
    gs, ws = g[order], w[order]
    cw = np.concatenate([[0.0], np.cumsum(ws)])
    cwg = np.concatenate([[0.0], np.cumsum(ws * gs)])
    idx = np.searchsorted(gs, tgrid, side="right")           # units with g > t are gs[idx:]
    K = (cwg[-1] - cwg[idx]) - tgrid * (cw[-1] - cw[idx]) - (1 - tgrid)
    return K


def summary(ctx, spec, st):
    K = kernel(ctx, spec, st)
    kint = float(np.trapezoid(np.abs(K), TGRID))
    return dict(kint=kint, kmax=float(np.abs(K).max()), kmean_signed=float(np.trapezoid(K, TGRID)))
