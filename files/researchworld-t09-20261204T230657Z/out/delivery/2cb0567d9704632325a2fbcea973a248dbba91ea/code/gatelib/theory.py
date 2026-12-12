"""Exact population (large-n) theory for OLS regression GATE estimators under Bernoulli(p).

For unit i with degree D_i, (T_i, K_i) with K_i ~ Binomial(D_i, p) independent of T_i, F = K/D, Z = K.
Enumerating the joint law gives, per unit, exact moments of any one-hop feature map phi. With
M = (1/n) sum_i E[phi_aug phi_aug'],  g = (1/n) sum_i E[phi_aug y_i]:

  beta* = M^-1 g           (population OLS fit; the estimator converges to c'beta*)
  bias  = c'beta* - GATE   (exact projection bias, H2)
  Var   = sigma^2/n c'M^-1 c                              (iid-noise null: H1 closed-form leverage)
  Var_sw = (1/n) c' M^-1 S M^-1 c, S = (1/n) sum_i { E[phi_aug phi_aug' e_i^2] - m_i m_i' + sigma^2 E[phi_aug phi_aug'] },
          m_i = E[phi_aug e_i]  (sandwich: sum of per-unit covariances of the score phi_aug e_i; ignores assignment
          dependence between units sharing neighbours. The score of a unit has mean m_i != 0 whenever the unit's
          baseline or the working model is off for it; sum_i m_i = 0 at beta*, so m_i m_i' must be subtracted
          (a second-moment version overstates the heterogeneity variance, by about a factor 2 for the count feature))
"""
import numpy as np
from scipy.stats import binom

from . import features as ft


def _rows(d, p, a, mech, dbar, fmap, mult, chunk_units=4000, p_mix=None):
    """Yield (weights, Phi_aug, y_signal) blocks enumerating each (grouped) unit's exposure law;
    `mult` is the multiplicity of each group (units sharing degree and baseline)."""
    n = len(d)
    ld = np.log(d)
    for s in range(0, n, chunk_units):
        sl = slice(s, min(n, s + chunk_units))
        Ws, Ps, Ys, Us = [], [], [], []
        for i in range(sl.start, sl.stop):
            D = int(d[i])
            k = np.arange(D + 1, dtype=float)
            for q in (p_mix if p_mix is not None else [p]):   # exposure law: Bernoulli(q), equal weight over q in p_mix
                pk = binom.pmf(k, D, q) / (len(p_mix) if p_mix is not None else 1)
                for t, pt in ((0.0, 1 - q), (1.0, q)):
                    T = np.full_like(k, t)
                    F = k / D
                    Z = k
                    cols = [ft.col(c, T, F, Z, F, D, p, dbar, ld[i]) for c in ft.FEATURES[fmap]]
                    Phi = np.column_stack([np.ones_like(k)] + cols)
                    y = mech.signal(a[i], T, F, Z, F, np.full_like(k, D), dbar)
                    Ws.append(pk * pt * mult[i])
                    Ps.append(Phi)
                    Ys.append(y)
                    Us.append(np.full(len(k), i - s))
        yield np.concatenate(Ws), np.vstack(Ps), np.concatenate(Ys), np.concatenate(Us), s, sl.stop - s


def population(A_d, p, mech, a, fmap, sigma=1.0, p_mix=None):
    """`p` centres the count_dm feature and the contrast; `p_mix` (list of Bernoulli probabilities, equal weights) replaces the
    exposure law by a mixture, e.g. the pooled periods of a staggered rollout (p_k = .5 k/K). Variance outputs assume iid units."""
    d_all = np.asarray(A_d, float)
    a_all = np.asarray(a, float) * np.ones_like(d_all)
    n = len(d_all)
    dbar = d_all.mean()
    ld_all = np.log(d_all)[:, None]
    c = ft.contrast(fmap, d_all, p, dbar, ld_all)
    key = np.round(np.column_stack([d_all, a_all]), 10)
    uk, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    d, a, mult = uk[:, 0], uk[:, 1], cnt.astype(float)
    k = len(c)
    M = np.zeros((k + 1, k + 1))
    g = np.zeros(k + 1)
    blocks = list(_rows(d, p, a, mech, dbar, fmap, mult, p_mix=p_mix))
    for w, Phi, y, _, _, _ in blocks:
        M += (Phi * w[:, None]).T @ Phi
        g += (Phi * (w * y)[:, None]).sum(0)
    M /= n
    g /= n
    Minv = np.linalg.inv(M)
    beta = Minv @ g
    gate = mech.gate_exact(a_all, d_all, dbar)
    bias = float(c @ beta[1:] - gate)
    S = np.zeros_like(M)
    for w, Phi, y, uid, s0, nu in blocks:
        e = y - Phi @ beta
        S += (Phi * (w * (e ** 2 + sigma ** 2))[:, None]).T @ Phi
        V = np.zeros((nu, k + 1))                      # per group: sum_k w phi e = mult * m
        np.add.at(V, uid, Phi * (w * e)[:, None])
        S -= (V / mult[s0:s0 + nu, None]).T @ V        # - sum_groups mult * m m'
    S /= n
    cc = np.concatenate([[0.0], c])
    v_iid = float(sigma ** 2 / n * cc @ Minv @ cc)
    v_sw = float(cc @ Minv @ S @ Minv @ cc / n)
    return dict(beta=beta, bias=bias, gate=gate, var_iid=v_iid, var_sandwich=v_sw, leverage=float(cc @ Minv @ cc))


def var_fraction_closed(d, p, sigma):
    """H1: sigma^2 (1 + d_H) / (n v)."""
    d = np.asarray(d, float)
    v = p * (1 - p)
    dH = 1.0 / np.mean(1.0 / d)
    return sigma ** 2 * (1 + dH) / (len(d) * v)


def var_count_closed(d, p, sigma):
    """H1: sigma^2/n [1/v + dbar^2 / (v dbar + p^2 Var(d))]."""
    d = np.asarray(d, float)
    v = p * (1 - p)
    db = d.mean()
    return sigma ** 2 / len(d) * (1 / v + db ** 2 / (v * db + p ** 2 * d.var()))


def kappa_s(mech, p):
    """Signed curvature summary: spillover GATE minus local slope at p, h(1)-h(0) - h'(p) (equals
    int_p^1 h''(t)(1-t) dt - int_p^0 h''(t)(-t) dt, the linear-extrapolation remainder from p).
    nan for mechanisms whose exposure-response is not a function of F alone."""
    if mech.shape in ("twohop", "interact"):
        return float("nan")
    one = np.ones(1)
    def h(t):
        t = np.asarray([t], float)
        return float(mech.h(t, t * 10.0, t, 0 * t, 10.0 * one, 10.0)[0])
    eps = 1e-4
    slope = (h(p + eps) - h(p - eps)) / (2 * eps)
    return (h(1.0) - h(0.0)) - slope


def endpoint_coverage(d, p, delta):
    """Mean over units of the mass of F_i within delta of an endpoint: (P(F>=1-delta)+P(F<=delta))/2."""
    d = np.asarray(d, int)
    ud, cnt = np.unique(d, return_counts=True)
    tot = 0.0
    for D, c in zip(ud, cnt):
        hi = binom.sf(np.ceil((1 - delta) * D) - 1, D, p)       # P(K >= ceil((1-delta) D))
        lo = binom.cdf(np.floor(delta * D), D, p)
        tot += c * 0.5 * (hi + lo)
    return float(tot / len(d))
