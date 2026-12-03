"""Closed-form predictions used as pre-specified benchmarks (Bernoulli(p) design, independent z, sa-independent)."""
import numpy as np
from scipy.stats import binom


def h_harm(d):
    return 1.0 / np.mean(1.0 / d)


def h1_rmse(n, d, p, sigma_eff):
    """H1: SD(tau_hat) of OLS(y ~ 1 + z + f) under y = a + delta z + beta f + eps, Bernoulli(p):
    sigma sqrt((1 + d_H)/(n p (1-p)))."""
    return sigma_eff * np.sqrt((1.0 + h_harm(d)) / (n * p * (1 - p)))


def pooled_fit_prediction(deg, p, xfun, hfun, delta=1.0):
    """Population (n -> infinity) pooled OLS slope of y on x(f, d) (z independent of f) when the spillover term is
    h(f, d), plus predicted per-end biases at the all-treated / all-control points for a linear-in-x fit.
    deg: array of unit degrees. xfun(f, d), hfun(f, d): vectorised. Returns dict(slope, bias1, bias0, bias)."""
    deg = np.asarray(deg).astype(int)
    ud, cnt = np.unique(deg, return_counts=True)
    w = cnt / cnt.sum()
    Ex = Eh = Exh = Exx = 0.0
    for d, wi in zip(ud, w):
        k = np.arange(d + 1)
        pm = binom.pmf(k, d, p)
        f = k / d
        x, h = xfun(f, d), hfun(f, d)
        Ex += wi * (pm * x).sum()
        Eh += wi * (pm * h).sum()
        Exh += wi * (pm * x * h).sum()
        Exx += wi * (pm * x * x).sum()
    slope = (Exh - Ex * Eh) / (Exx - Ex ** 2)
    # at all-treated f=1 -> x1; all-control f=0 -> x0 (pooled means over units)
    x1 = np.mean([xfun(np.array([1.0]), d)[0] for d in deg]) if len(ud) < 50 else _mean_x(xfun, deg, 1.0)
    x0 = _mean_x(xfun, deg, 0.0)
    h1 = _mean_x(hfun, deg, 1.0)
    h0 = _mean_x(hfun, deg, 0.0)
    # fitted line passes through the pooled means: yhat(x) = Eh + slope (x - Ex)
    fit1 = Eh + slope * (x1 - Ex)
    fit0 = Eh + slope * (x0 - Ex)
    return dict(slope=slope, bias1=fit1 - h1, bias0=fit0 - h0, bias=(fit1 - fit0) - (h1 - h0))


def _mean_x(fun, deg, fval):
    ud, cnt = np.unique(deg, return_counts=True)
    return sum(c * fun(np.array([fval]), d)[0] for d, c in zip(ud, cnt)) / cnt.sum()


def deletion_prediction(deg, q, beta=1.0):
    """H6 (random edge deletion, prob q per edge, Bernoulli, iid z): exact finite-degree attenuation of the
    OLS(y ~ 1 + z + f') estimate of the spillover total, f' = treated fraction among OBSERVED neighbours
    (f' := 0 if none observed). With d' ~ Bin(d, 1-q):  Cov(f', f) = p(1-p) P(d'>0)/d,
    Var f' = p(1-p) E[1/d'; d'>0]  (pooled over units), and the counterfactual contrast mean(Delta f') = P(d'>0).
    Returns the predicted fraction of beta recovered: slope * mean P(d'>0)  (first-order approx: 1-q)."""
    deg = np.asarray(deg).astype(int)
    ud, cnt = np.unique(deg, return_counts=True)
    w = cnt / cnt.sum()
    cov = var = pos = 0.0
    for d, wi in zip(ud, w):
        k = np.arange(1, d + 1)
        pm = binom.pmf(k, d, 1 - q)
        ppos = pm.sum()
        cov += wi * ppos / d
        var += wi * (pm / k).sum()
        pos += wi * ppos
    return dict(slope_ratio=cov / var, pos=pos, recovered=cov / var * pos)
