"""Interval estimators for a population mean from n labelled and N unlabelled points.

Everything here takes (Y, ZL, ZU): labels Y (n,), features of labelled points ZL (n,d) and of unlabelled
points ZU (N,d).  Column 0 of Z is always the fixed predictor's output f; further columns (if any) are side
features X observed for every unit.  All intervals are two-sided 95%.

Notation: the generic estimator is a control-variate / prediction-powered estimator
    theta(beta) = mean_L(Y) - beta' (mean_L(phi) - mean_U(phi)),
with phi a basis of the features.  It equals mean_L(Y - g) + mean_U(g) for g = beta'phi.
"""
from functools import lru_cache

import numpy as np
from scipy import stats
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.isotonic import IsotonicRegression

ZQ = stats.norm.ppf(0.975)


@lru_cache(maxsize=None)
def tq(df):
    return float(stats.t.ppf(0.975, max(df, 1)))


# --------------------------------------------------------------------------------------------------
# bases (all label-free: knots / edges come from the pooled features of L and U)
# --------------------------------------------------------------------------------------------------
def ncs_basis(x, knots):
    """Natural cubic spline basis without intercept (ESL 5.2.1): columns x, d_k - d_{K-1}, k=1..K-2."""
    K = len(knots)
    if K < 3:
        return x[:, None]
    def d(k):
        return (np.maximum(x - knots[k], 0) ** 3 - np.maximum(x - knots[-1], 0) ** 3) / (knots[-1] - knots[k])
    cols = [x] + [d(k) - d(K - 2) for k in range(K - 2)]
    return np.column_stack(cols)


def spline_features(ZL, ZU, df, with_X=False):
    """Natural cubic spline of f with `df` degrees of freedom (df=1 is linear), optionally plus linear X."""
    f_all = np.concatenate([ZL[:, 0], ZU[:, 0]])
    f_all_s = (f_all - f_all.mean()) / (f_all.std() + 1e-300)
    knots = np.unique(np.quantile(f_all_s, np.linspace(0, 1, df + 1)))
    n = len(ZL)
    B = ncs_basis(f_all_s, knots) if df > 1 else f_all_s[:, None]
    if with_X and ZL.shape[1] > 1:
        B = np.column_stack([B, np.concatenate([ZL[:, 1:], ZU[:, 1:]])])
    return B[:n], B[n:]


def bin_features(ZL, ZU, nbins):
    f_all = np.concatenate([ZL[:, 0], ZU[:, 0]])
    edges = np.unique(np.quantile(f_all, np.linspace(0, 1, nbins + 1)[1:-1]))
    def ind(f):
        b = np.searchsorted(edges, f, side="left")  # ties at an edge go to the lower bin (binary f -> one indicator)
        out = np.zeros((len(f), len(edges) + 1))
        out[np.arange(len(f)), b] = 1.0
        return out[:, 1:]
    return ind(ZL[:, 0]), ind(ZU[:, 0])


def linear_features(ZL, ZU):
    return ZL, ZU


# --------------------------------------------------------------------------------------------------
# core estimator
# --------------------------------------------------------------------------------------------------
def control_variate(Y, PL, PU, mode="ppi++", dfcorr=True, k_eff=None):  # modes: ppi++, ols, ols_shrunk, one
    """Estimate E[Y] with control variates PL (n,K), PU (N,K).

    mode 'ppi++' : beta minimises the estimated asymptotic variance (PPI++ generalised to K columns);
    mode 'ols'   : beta = OLS slope of Y on phi in the labelled data (so g is the fitted regression, lambda=1);
    mode 'one'   : beta = (1,...,1)  (PPI with g = sum of columns; used for classic PPI, K=1).
    dfcorr=True  : residual variance divided by n-1-K_eff and t_{n-1-K_eff} quantile (small-sample version);
    dfcorr=False : variances with ddof=0 and normal quantile (mirrors ppi_py.ppi_mean_ci).
    Returns theta, lo, hi, K_eff.
    """
    n, N = len(Y), len(PU)
    r = n / N
    PL = np.asarray(PL, float).reshape(n, -1)
    PU = np.asarray(PU, float).reshape(N, -1)
    # scale columns by pooled sd; drop constant columns
    allP = np.vstack([PL, PU])
    sd = allP.std(0)
    keep = sd > 1e-12 * (1 + np.abs(allP).max(0))
    if not keep.any():  # predictor carries no information: classical interval
        return _classical(Y, dfcorr)
    PL, PU, allP, sd = PL[:, keep], PU[:, keep], allP[:, keep], sd[keep]
    PL, PU, allP = PL / sd, PU / sd, allP / sd
    mL, mU = PL.mean(0), PU.mean(0)
    Yc = Y - Y.mean()
    cL = (PL - mL).T @ Yc / n
    if mode == "ppi++":
        S = np.atleast_2d(np.cov(allP.T)) * (1 + r)
    elif mode == "ols":
        S = np.atleast_2d(np.cov(PL.T, ddof=0))
    elif mode == "ols_shrunk":   # labelled-sample covariance (OLS), shrunk by 1/(1+n/N): LS-PPI (post hoc, see DESIGN addendum E)
        S = np.atleast_2d(np.cov(PL.T, ddof=0)) * (1 + r)
    elif mode == "one":
        S = None
    if mode == "one":
        beta = sd.copy()  # columns were divided by sd, so this is lambda=1 on the raw scale
    else:
        ev, V = np.linalg.eigh(S)
        ok = ev > 1e-9 * ev.max()
        beta = (V[:, ok] / ev[ok]) @ (V[:, ok].T @ cL)
    theta = Y.mean() - (mL - mU) @ beta
    resid = Y - PL @ beta
    u = PU @ beta
    if k_eff is None:
        k_eff = int(np.linalg.matrix_rank(np.cov(allP.T).reshape(allP.shape[1], -1), tol=1e-9)) if mode != "one" else 0
    if dfcorr:
        s2 = ((resid - resid.mean()) ** 2).sum() / max(n - 1 - k_eff, 1)
        v = s2 / n + u.var(ddof=1) / N
        h = tq(n - 1 - k_eff) * np.sqrt(v)
    else:
        v = resid.var() / n + u.var() / N
        h = ZQ * np.sqrt(v)
    return theta, theta - h, theta + h, k_eff


def _classical(Y, dfcorr=True):
    n = len(Y)
    m, s = Y.mean(), Y.std(ddof=1)
    h = tq(n - 1) * s / np.sqrt(n)
    return m, m - h, m + h, 0


def classical_t(Y, ZL, ZU):
    return _classical(Y)[:3]


def ppi_z(Y, ZL, ZU):
    """PPI with lambda=1, normal interval, ddof=0 (mirrors ppi_py.ppi_mean_ci(lam=1))."""
    return control_variate(Y, ZL[:, :1], ZU[:, :1], mode="one", dfcorr=False)[:3]


def ppipp_z(Y, ZL, ZU):
    """PPI++ as in ppi_py (lambda estimated, clipped to [0,1], normal interval, ddof=0)."""
    n, N = len(Y), len(ZU)
    f_all = np.concatenate([ZL[:, 0], ZU[:, 0]])
    # ppi_py: lam = clip( cov(Y,f)_L / ((1+n/N) var_pooled(f)), 0, 1 ); estimate with the raw (unscaled) predictor
    fc = ZL[:, 0] - ZL[:, 0].mean()
    lam = np.clip((fc @ (Y - Y.mean()) / n) / ((1 + n / N) * np.var(f_all, ddof=1)), 0.0, 1.0)
    theta = Y.mean() - lam * (ZL[:, 0].mean() - ZU[:, 0].mean())
    v = (Y - lam * ZL[:, 0]).var() / n + (lam * ZU[:, 0]).var() / N
    h = ZQ * np.sqrt(v)
    return theta, theta - h, theta + h


def ppipp_t(Y, ZL, ZU):
    """Same estimator as PPI++ (unclipped lambda), small-sample variance (n-1-1 df) and t quantile."""
    return control_variate(Y, ZL[:, :1], ZU[:, :1], mode="ppi++")[:3]


def basis_ppi(kind, **kw):
    """Factory: returns a method(Y,ZL,ZU) using a basis of f (and optionally X)."""
    def method(Y, ZL, ZU):
        if kind == "spline":
            PL, PU = spline_features(ZL, ZU, kw["df"], with_X=kw.get("with_X", False))
        elif kind == "bins":
            PL, PU = bin_features(ZL, ZU, kw["nbins"])
        elif kind == "linear":
            PL, PU = linear_features(ZL, ZU)
        return control_variate(Y, PL, PU, mode=kw.get("mode", "ppi++"))[:3]
    return method


# --------------------------------------------------------------------------------------------------
# cross-fitted recalibration
# --------------------------------------------------------------------------------------------------
def _fit_iso(Ztr, Ytr):
    x = Ztr[:, 0]
    inc = bool(((x - x.mean()) * (Ytr - Ytr.mean())).sum() >= 0)   # direction from the sign of the labelled covariance
    m = IsotonicRegression(increasing=inc, out_of_bounds="clip").fit(x, Ytr)
    return lambda Z: m.predict(Z[:, 0])


def _fit_gbm(Ztr, Ytr):
    m = HistGradientBoostingRegressor(max_iter=60, learning_rate=0.1, max_depth=3, early_stopping=False,
                                      min_samples_leaf=max(5, len(Ytr) // 20), random_state=0).fit(Ztr, Ytr)
    return m.predict


def cross_fit_ppi(fit, nfold=5):
    """PPI++ applied to a cross-fitted recalibrated predictor g(Z) learnt from the labelled data only."""
    def method(Y, ZL, ZU, rng=None):
        n = len(Y)
        perm = (rng if rng is not None else np.random.default_rng(0)).permutation(n)
        gL = np.empty(n)
        gU = np.zeros(len(ZU))
        for k in range(nfold):
            te = perm[k::nfold]
            tr = np.setdiff1d(perm, te)
            g = fit(ZL[tr], Y[tr])
            gL[te] = g(ZL[te])
            gU += g(ZU) / nfold
        return control_variate(Y, gL[:, None], gU[:, None], mode="ppi++", k_eff=1)[:3]
    method.needs_rng = True
    return method


# --------------------------------------------------------------------------------------------------
# data-driven choice among bases, by cross-validated residual variance (labelled data only)
# --------------------------------------------------------------------------------------------------
SELECT_CANDIDATES = (("spline", 1), ("spline", 3), ("spline", 5), ("spline", 8), ("bins", 10))


def _features(kind, par, ZL, ZU):
    return spline_features(ZL, ZU, par) if kind == "spline" else bin_features(ZL, ZU, par)


def _cv_score(Y, PL, PU, nfold, perm):
    n = len(Y)
    sse = 0.0
    for k in range(nfold):
        te = perm[k::nfold]
        tr = np.setdiff1d(perm, te)
        beta = _beta(Y[tr], PL[tr], PU)
        res_tr = Y[tr] - PL[tr] @ beta
        res_te = Y[te] - PL[te] @ beta - res_tr.mean()
        sse += (res_te ** 2).sum()
    return sse / n


def _beta(Y, PL, PU):
    n, N = len(Y), len(PU)
    allP = np.vstack([PL, PU])
    sd = allP.std(0)
    keep = sd > 1e-12 * (1 + np.abs(allP).max(0))
    if not keep.any():
        return np.zeros(PL.shape[1])
    PLs, allPs = PL[:, keep] / sd[keep], allP[:, keep] / sd[keep]
    cL = (PLs - PLs.mean(0)).T @ (Y - Y.mean()) / n
    S = np.atleast_2d(np.cov(allPs.T)) * (1 + n / N)
    ev, V = np.linalg.eigh(S)
    ok = ev > 1e-9 * ev.max()
    b = (V[:, ok] / ev[ok]) @ (V[:, ok].T @ cL)
    out = np.zeros(PL.shape[1])
    out[keep] = b / sd[keep]
    return out


def select_ppi(nfold=5):
    def method(Y, ZL, ZU, rng=None):
        n = len(Y)
        perm = (rng if rng is not None else np.random.default_rng(0)).permutation(n)
        best, best_s = None, np.inf
        for kind, par in SELECT_CANDIDATES:
            PL, PU = _features(kind, par, ZL, ZU)
            s = _cv_score(Y, PL, PU, nfold, perm)
            if s < best_s:
                best, best_s = (PL, PU), s
        return control_variate(Y, best[0], best[1], mode="ppi++")[:3]
    method.needs_rng = True
    return method


# --------------------------------------------------------------------------------------------------
# Wilson-type (score / test-inversion) PPI++ interval for a binary label
# --------------------------------------------------------------------------------------------------
def wilson_ppipp(Y, ZL, ZU):
    n, N = len(Y), len(ZU)
    theta, _, _ = ppipp_z(Y, ZL, ZU)
    f_all = np.concatenate([ZL[:, 0], ZU[:, 0]])
    fc = ZL[:, 0] - ZL[:, 0].mean()
    lam = np.clip((fc @ (Y - Y.mean()) / n) / ((1 + n / N) * np.var(f_all, ddof=1)), 0.0, 1.0)
    c = fc @ (Y - Y.mean()) / n
    A = (-2 * lam * c + lam ** 2 * ZL[:, 0].var()) / n + lam ** 2 * ZU[:, 0].var() / N
    z2 = ZQ ** 2
    a = 1 + z2 / n
    b = -(2 * theta + z2 / n)
    cc = theta ** 2 - z2 * A
    disc = b * b - 4 * a * cc
    if disc < 0:
        return theta, theta, theta
    s = np.sqrt(disc)
    lo, hi = (-b - s) / (2 * a), (-b + s) / (2 * a)
    return theta, min(lo, theta), max(hi, theta)
