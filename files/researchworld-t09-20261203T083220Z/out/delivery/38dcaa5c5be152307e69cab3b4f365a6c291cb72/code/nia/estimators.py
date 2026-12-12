"""GATE estimators: difference in means, exposure-based HT/Hajek, regression-based family.

Every function takes the World, a batch Z (n x R), outcomes Y (n x R) and returns an array
of R estimates (plus standard errors for the linear regression estimators).

Regression estimators fit  Y ~ phi(Z_i, exposure_i)  on the one experiment and predict
with all units treated vs all units control, i.e.  mean_i [m(phi(1,..)) - m(phi(0,..))].
"""
import numpy as np
from scipy.stats import binom


def bank_from(z, rho1, K, rho2, deg, dbar):
    """All candidate regressors from own treatment z, 1-hop mean rho1, 1-hop count K, 2-hop mean rho2."""
    ones = np.ones_like(z)
    ld = np.log(deg) * ones
    return dict(Z=z, rho=rho1, K=K / dbar, rho2=rho2, rho_sq=rho1 ** 2, rho_cu=rho1 ** 3, Zrho=z * rho1,
                Zrho_sq=z * rho1 ** 2, rho2_sq=rho2 ** 2, Zrho2=z * rho2, logd=ld, rho_logd=rho1 * ld,
                deg=deg * ones)


def feature_bank(w, Z):
    """Candidate regressors for a batch of assignments Z (n x R)."""
    rho1, K, rho2 = w.feats(Z)
    return bank_from(Z, rho1, K, rho2, w.deg[:, None], w.dbar)


def corner_bank(w, v):
    """Feature bank at the all-treated (v=1) or all-control (v=0) assignment (n x 1 columns)."""
    return feature_bank(w, v * np.ones((w.n, 1)))


LINEAR_SETS = {
    "ols_rho": ["Z", "rho"],                       # Chin-style linear model in own treatment + mean neighbour exposure
    "ols_cnt": ["Z", "K"],                         # linear in neighbour count (scaled by mean degree)
    "ols_2hop": ["Z", "rho", "rho2"],              # adds 2-hop mean exposure
    "ols_quad": ["Z", "rho", "rho_sq", "Zrho"],    # curvature and synergy in the 1-hop exposure
    "ols_rich": ["Z", "rho", "rho_sq", "Zrho", "rho2", "rho2_sq", "K", "logd", "rho_logd"],
}
LASSO_LIB = ["Z", "rho", "rho_sq", "rho_cu", "Zrho", "Zrho_sq", "rho2", "rho2_sq", "Zrho2", "K", "logd", "rho_logd"]
GBM_FEATS = ["Z", "rho", "rho2", "deg"]


def ols_gate(F, Y, names, corner1, corner0, cluster_ids=None):
    """Linear regression estimator c'beta with HC1 (and optional cluster-robust) standard errors.

    c = mean_i[phi(1)_i - phi(0)_i] is the contrast of the corner feature means.
    """
    n, R = Y.shape
    k = len(names) + 1
    c = np.array([corner1[nm].mean() - corner0[nm].mean() for nm in names])
    cc = np.concatenate([[0.0], c])
    est, se, se_cr = np.empty(R), np.empty(R), np.full(R, np.nan)
    X = np.ones((n, k))
    for r in range(R):
        for j, nm in enumerate(names):
            X[:, j + 1] = F[nm][:, r]
        y = Y[:, r]
        XtX = X.T @ X
        try:
            Xi = np.linalg.inv(XtX)
        except np.linalg.LinAlgError:  # degenerate assignment (e.g. one arm empty)
            Xi = np.linalg.pinv(XtX)
        beta = Xi @ (X.T @ y)
        e = y - X @ beta
        est[r] = c @ beta[1:]
        meat = (X * e[:, None] ** 2).T @ X
        se[r] = np.sqrt(max(cc @ (Xi @ meat @ Xi) @ cc, 0) * n / (n - k))
        if cluster_ids is not None:
            G = cluster_ids.max() + 1
            S = np.zeros((G, k))
            np.add.at(S, cluster_ids, X * e[:, None])
            se_cr[r] = np.sqrt(max(cc @ (Xi @ (S.T @ S) @ Xi) @ cc, 0) * (G / (G - 1)) * ((n - 1) / (n - k)))
    return est, se, se_cr


def diff_means(Z, Y):
    t = Z.sum(0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return (Y * Z).sum(0) / t - (Y * (1 - Z)).sum(0) / (Z.shape[0] - t)


def _thresholds(w, q):
    d = w.deg
    return np.ceil(q * d - 1e-9), np.floor((1 - q) * d + 1e-9)


def exposure_probs(w, p, q, design="bernoulli", sampler=None, M=3000):
    """P(unit i is treated-exposed) and P(control-exposed) under a design.

    Treated exposure: Z_i=1 and K_i >= ceil(q d_i); control exposure: Z_i=0 and K_i <= floor((1-q) d_i).
    Bernoulli: exact (binomial). Otherwise Monte Carlo with M assignments from `sampler(b)` (smoothed).
    """
    m1, m0 = _thresholds(w, q)
    if design == "bernoulli":
        d = w.deg.astype(int)
        return p * binom.sf(m1 - 1, d, p), (1 - p) * binom.cdf(m0, d, p)
    cT, cC = np.zeros(w.n), np.zeros(w.n)
    done = 0
    while done < M:
        b = min(500, M - done)
        Z = sampler(b)
        K = w.A @ Z
        cT += ((Z == 1) & (K >= m1[:, None])).sum(1)
        cC += ((Z == 0) & (K <= m0[:, None])).sum(1)
        done += b
    return (cT + 1) / (M + 1), (cC + 1) / (M + 1)


def exposure_estimators(w, Z, Y, q, pT, pC):
    """Horvitz-Thompson and Hajek GATE estimators on the all-treated / all-control exposures.

    Returns (ht, hajek, fail). If no unit of an arm is exposed the estimate is undefined; it falls
    back to the difference in means and `fail` flags it (reported alongside every table).
    """
    m1, m0 = _thresholds(w, q)
    K = w.A @ Z
    T = (Z == 1) & (K >= m1[:, None])
    C = (Z == 0) & (K <= m0[:, None])
    wT = np.where(T, 1.0 / np.maximum(pT, 1e-300)[:, None], 0.0)
    wC = np.where(C, 1.0 / np.maximum(pC, 1e-300)[:, None], 0.0)
    ht = ((Y * wT).sum(0) - (Y * wC).sum(0)) / w.n
    ok = (T.sum(0) > 0) & (C.sum(0) > 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        haj = (Y * wT).sum(0) / wT.sum(0) - (Y * wC).sum(0) / wC.sum(0)
    dm = diff_means(Z, Y)
    return np.where(ok, ht, dm), np.where(ok, haj, dm), ~ok


def learner_gate(F, Y, names, corner1, corner0, kind, seed=0):
    """Regression estimator with a learned outcome model: L1 library (`lasso`) or gradient boosting (`gbm`)."""
    from sklearn.linear_model import LassoCV
    from sklearn.ensemble import HistGradientBoostingRegressor
    n, R = Y.shape
    est = np.empty(R)
    X1 = np.column_stack([np.broadcast_to(corner1[nm], (n, 1)).ravel() for nm in names])
    X0 = np.column_stack([np.broadcast_to(corner0[nm], (n, 1)).ravel() for nm in names])
    for r in range(R):
        X = np.column_stack([F[nm][:, r] for nm in names])
        if kind == "lasso":
            mu, sd = X.mean(0), X.std(0) + 1e-12
            m = LassoCV(cv=5, max_iter=5000, random_state=seed).fit((X - mu) / sd, Y[:, r])
            est[r] = (m.predict((X1 - mu) / sd) - m.predict((X0 - mu) / sd)).mean()
        else:
            m = HistGradientBoostingRegressor(max_iter=150, learning_rate=0.1, random_state=seed).fit(X, Y[:, r])
            est[r] = (m.predict(X1) - m.predict(X0)).mean()
    return est
