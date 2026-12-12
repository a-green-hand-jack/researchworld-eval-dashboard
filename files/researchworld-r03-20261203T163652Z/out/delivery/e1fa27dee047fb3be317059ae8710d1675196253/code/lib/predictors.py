"""Predictors of a new model's standardised scores on all benchmarks from its scores on S.
Every predictor takes (ctx, S, ZS) with ZS (n_new x |S|) and returns (n_new x N) predictions (z-scale)."""
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from . import fa as FA

RIDGE_GRID = [1e-2, 1e-1, 1.0, 10.0, 100.0]
KNN_GRID = [3, 5, 10, 20, 40]


def _sqdist(A, B):
    return (A ** 2).sum(1)[:, None] + (B ** 2).sum(1)[None] - 2 * A @ B.T


def p_mean(ctx, S, ZS):
    return np.zeros((ZS.shape[0], ctx.N))


def p_avg(ctx, S, ZS):
    """Per-target slope on the mean of the observed standardised scores (a one-feature 'general factor' regression)."""
    a = ctx.Zhat[:, S].mean(1); a = a - a.mean()
    beta = (a[:, None] * ctx.Zhat).sum(0) / max((a ** 2).sum(), 1e-9)
    return (ZS.mean(1) - ctx.Zhat[:, S].mean(1).mean())[:, None] * beta[None]


def p_ridge(ctx, S, ZS):
    F = ctx.Zhat[:, S]; Y = ctx.Zhat
    U, s, Vt = np.linalg.svd(F, full_matrices=False)
    best = (np.inf, None)
    for lam in RIDGE_GRID:
        d = s ** 2 / (s ** 2 + lam)
        H = (U * d) @ U.T
        loo = (Y - H @ Y) / (1 - np.diag(H))[:, None]
        e = np.mean(loo ** 2)
        if e < best[0]:
            best = (e, lam)
    lam = best[1]
    B = Vt.T @ ((s / (s ** 2 + lam))[:, None] * (U.T @ Y))
    return ZS @ B


def p_knn(ctx, S, ZS):
    F = ctx.Zhat[:, S]; Y = ctx.Zhat
    n = F.shape[0]
    D = _sqdist(F, F); np.fill_diagonal(D, np.inf)
    order = np.argsort(D, 1)
    best = (np.inf, None)
    for K in KNN_GRID:
        K = min(K, n - 1)
        P = Y[order[:, :K]].mean(1)
        e = np.mean((P - Y) ** 2)
        if e < best[0]:
            best = (e, K)
    K = best[1]
    Dt = _sqdist(ZS, F)
    nn = np.argsort(Dt, 1)[:, :K]
    return Y[nn].mean(1)


def p_rf(ctx, S, ZS):
    m = RandomForestRegressor(n_estimators=100, min_samples_leaf=2, max_features=0.5, n_jobs=1, random_state=0)
    m.fit(ctx.Zhat[:, S], ctx.Zhat)
    return m.predict(ZS)


def p_fa(ctx, S, ZS, r=None):
    fa = ctx.fa_for(r)
    return FA.predict(fa, S, ZS)


def p_ens(preds):
    """Equal-weight average of the factor-model, ridge, kNN and random-forest predictions (no fitted weights)."""
    return np.mean([preds[k] for k in ("fa", "ridge", "knn", "rf")], axis=0)


PREDICTORS = dict(mean=p_mean, avg=p_avg, ridge=p_ridge, knn=p_knn, rf=p_rf)
