"""Label-only diagnostic D_hat_n (claim C4): cross-fitted estimate of the nonlinear miscalibration D from the n labeled pairs.

D_hat = CV-MSE(best linear in f) - CV-MSE(isotonic in f) on the same K folds (pairwise loss difference, so
the estimation noise of the isotonic fit makes D_hat biased *downward*, i.e. conservative); se from the paired differences.
Predicted width ratio of the ceiling (recalibrated / PPI++ at (n, N)) is  sqrt(V_eff / V_ppi++) with plug-ins
   EVar = CV-MSE(isotonic),  Var(m) = max(var(y) - EVar, 0),  D = max(D_hat, 0).
"""
import numpy as np
from .calibrators import FastIsotonic, Linear
from .estimators import folds_for


def dhat_n(y, f, K=5, rng=None):
    n = len(y)
    rng = rng or np.random.default_rng(0)
    K = min(K, n)
    fold = folds_for(n, K, rng)
    pl, pi = np.empty(n), np.empty(n)
    for k in range(K):
        tr, te = fold != k, fold == k
        pl[te] = Linear().fit(f[tr], y[tr]).predict(f[te])
        pi[te] = FastIsotonic().fit(f[tr], y[tr]).predict(f[te])
    ll, li = (y - pl) ** 2, (y - pi) ** 2
    d = ll - li
    return dict(dhat=d.mean(), dhat_se=d.std(ddof=1) / np.sqrt(n), evar=li.mean(), vary=y.var(ddof=1))


def predicted_ratio(dhat, evar, vary, n, N):
    D = max(dhat, 0.0)
    vm = max(vary - evar, 0.0)
    ve = evar / n + vm / (n + N)
    vp = ve + D * N / (n * (n + N))
    if vp <= 0:
        return 1.0
    return float(np.sqrt(ve / vp))
