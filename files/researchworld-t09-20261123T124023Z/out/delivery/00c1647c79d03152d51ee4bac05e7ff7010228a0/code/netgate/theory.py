"""Quantities computed from the design and graph, independent of the replicates' own assignments:
  - exact finite-d projection bias of an OLS regression estimator (design-weighted OLS projection of the
    noise-free response, Monte Carlo over the design only);
  - corner leverage L = D' Sigma^{-1} D (Var_iid = sigma^2 L / n)."""
import numpy as np

from .estimators import FEATURES
from .outcomes import potential


def projection(names, ctx, spec, fz, design, rng, M=40, obs=None):
    out = {}
    c1, c0 = ctx.corner(1), ctx.corner(0)
    tau = float(np.mean(potential(spec, fz, ctx, c1) - potential(spec, fz, ctx, c0)))
    acc = {nm: [0, 0] for nm in names}
    fz0 = dict(fz, alpha=np.zeros(ctx.n))
    for _ in range(M):
        z = design.draw(ctx.n, rng)
        st = ctx.state(z)
        f = potential(spec, fz0, ctx, st)
        ost = obs.state(z) if obs is not None else st
        for nm in names:
            Phi = FEATURES[nm](ost, obs or ctx, spec)
            a = acc[nm]
            a[0] = a[0] + Phi.T @ Phi / ctx.n
            a[1] = a[1] + Phi.T @ f / ctx.n
    for nm in names:
        Mm, v = acc[nm][0] / M, acc[nm][1] / M
        oc = obs or ctx
        D = (FEATURES[nm](oc.corner(1), oc, spec) - FEATURES[nm](oc.corner(0), oc, spec)).mean(0)
        beta = np.linalg.lstsq(Mm, v, rcond=None)[0]
        L = float(D @ np.linalg.lstsq(Mm, D, rcond=None)[0])
        out[nm] = dict(bias_pred=float(D @ beta) - tau, L=L)
    return out
