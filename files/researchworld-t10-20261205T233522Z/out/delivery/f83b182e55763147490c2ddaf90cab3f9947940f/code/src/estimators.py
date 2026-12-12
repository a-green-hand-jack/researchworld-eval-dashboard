"""Interval estimators for the mean of Y with labeled (Y, Z) and unlabeled (Z) rows.

Every estimator is a member of one family
    theta = lam * mean_U(g_u) + mean_L(Y - lam * g_l),
    var   = var_L(Y - lam * g_l) / n + lam^2 * var_U(g_u) / N,
with g a predictor (the frozen f, or a cross-fitted learner of E[Y|Z]).  The intervals differ only in
(g, lam) and in the interval layer:
    layer 'z': normal quantile, ddof=0 variances (identical to ppi_py's `ppi_mean_ci`);
    layer 't': Student-t quantile with n-1 d.o.f., ddof=1 variances (same treatment for every method).
"""
import numpy as np
from scipy import stats

Z975 = stats.norm.ppf(0.975)


def tq(n):
    return stats.t.ppf(0.975, n - 1)


def family(Y, g_l, g_u, lam, ddof):
    n, N = len(Y), len(g_u)
    theta = lam * g_u.mean() + (Y - lam * g_l).mean()
    var = (Y - lam * g_l).var(ddof=ddof) / n + lam**2 * g_u.var(ddof=ddof) / N
    return theta, var


def lam_ppipp(Y, g_l, g_u, clip=True):
    """Power-tuning lambda of PPI++ for the mean (ppi_py `_calc_lam_glm`, clip to [0,1]); clip=False: the same plug-in
    lambda without the [0,1] restriction (the unrestricted optimum is beta*N/(n+N), which exceeds 1 when beta > 1+n/N)."""
    n, N = len(Y), len(g_u)
    pt = g_u.mean() + (Y - g_l).mean()
    gr, gh, ghu = Y - pt, g_l - pt, g_u - pt
    cov = 2.0 * np.mean((gr - gr.mean()) * (gh - gh.mean()))
    vh = np.cov(np.concatenate([gh, ghu]))
    lam = cov / (2 * (1 + n / N) * vh) if vh > 0 else 0.0
    return float(np.clip(lam, 0, 1)) if clip else float(lam)


def interval(theta, var, n, layer):
    q = Z975 if layer == "z" else tq(n)
    h = q * np.sqrt(var)
    return theta - h, theta + h


def lam_pool(n, N):
    """lambda = N/(n+N): the pooled (AIPW over all n+N covariate rows) estimator in the family."""
    return N / (n + N)


def stratppi(Y, fl, fu, K=10, min_lab=5):
    """Stratified PPI for the mean (Fisch et al. 2024; eq. 8 with per-stratum power tuning, mean loss).
    Strata: K equal-mass quantile bins of f computed on the unlabeled rows (as in their real-data experiments); stratum
    weights w_k = share of unlabeled rows (the labeled rows are an iid draw, so n_k is random: proportional allocation).
    Deviation for small n (ours): adjacent strata are merged until every stratum has >= min_lab labeled rows and >= 2
    unlabeled rows.  Per-stratum lambda_k = PPI++ rule on that stratum (clip [0,1]).
    Returns (theta, var0, var1, var0_fixedw, var1_fixedw).
    var_fixedw = sum_k w_k^2 (var(Y-lam f)_k/n_k + lam^2 var(f_u)_k/N_k): the published form, in which the stratum weights are
    known population fractions.  Here the weights are the shares of the N unlabeled rows (and the edges their quantiles), so they
    carry sampling noise that var_fixedw leaves out; with N ~ n and strongly predictive f the intervals then cover at ~0.4
    (RC6).  var = var_fixedw + sum_k w_k (theta_k - theta)^2 / N (delta method for the weights, plug-in theta_k) is the variance
    used for the method 'stratppi'; 'stratppi_fixedw' reports the published form."""
    edges = np.quantile(fu, np.linspace(0, 1, K + 1)[1:-1])
    su, sl = np.searchsorted(edges, fu, side="right"), np.searchsorted(edges, fl, side="right")
    # merge strata (left to right) until each has enough labeled rows
    groups, cur = [], []
    for k in range(K):
        cur.append(k)
        nl = np.isin(sl, cur).sum(); nu = np.isin(su, cur).sum()
        if nl >= min_lab and nu >= 2:
            groups.append(cur); cur = []
    if cur:
        if groups: groups[-1] += cur
        else: groups = [cur]
    N = len(fu)
    ths, ws, a0s, a1s = [], [], [], []
    for gset in groups:
        ml, mu_ = np.isin(sl, gset), np.isin(su, gset)
        yl, f_l, f_u = Y[ml], fl[ml], fu[mu_]
        lam = lam_ppipp(yl, f_l, f_u) if len(yl) > 2 and len(f_u) > 2 else 0.0
        t, a0 = family(yl, f_l, f_u, lam, 0)
        _, a1 = family(yl, f_l, f_u, lam, 1)
        ths.append(t); ws.append(mu_.sum() / N); a0s.append(a0); a1s.append(a1)
    ths, ws, a0s, a1s = map(np.array, (ths, ws, a0s, a1s))
    th = float((ws * ths).sum())
    v0f, v1f = float((ws**2 * a0s).sum()), float((ws**2 * a1s).sum())
    between = float((ws * (ths - th) ** 2).sum() / N)
    return th, v0f + between, v1f + between, v0f, v1f
