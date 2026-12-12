"""Estimators of E[Y] of the form  theta = mean_lab(Y - c) + mean_unl(u).

Every method here is represented by (c, u): per-labeled-point offset c_i and per-unlabeled-point value u_j.
  classical            c = 0                 (N unlabeled points ignored)
  PPI (lambda)         c = lam*f_i,          u = lam*f_j
  PPI++                same, lam tuned (ppi-python rule)
  AIPW / recalibrated  c = (1-rho)*g_i,      u = (1-rho)*gbar_j,   rho = n/(n+N)
       which equals mean_lab(Y-g)+mean_{lab+unl}(g) (pooled form), g_i cross-fitted (out-of-fold) or in-sample.
Pooled-linear and unpooled-linear are the same family (lam' = lam*(n+N)/N); see tests/.
"""
import numpy as np
from .calibrators import CALIBRATORS


def classical(y, f_lab, f_unl):
    return y, np.zeros_like(y), np.empty(0)


def ppi(y, f_lab, f_unl, lam=1.0):
    return y, lam * f_lab, lam * f_unl


def ppi_lambda(y, f_lab, f_unl):
    """Power-tuned lambda as in ppi-python 0.2.3 (overall mode, clipped to [0,1]); verified in tests/."""
    n, N = len(y), len(f_unl)
    if N == 0:
        return 0.0
    # PPI++ centres at the lam=1 point estimate
    th = np.mean(y - f_lab) + np.mean(f_unl)
    gy = y - th
    gf = f_lab - th
    gfu = f_unl - th
    cov = np.mean(gy * gf) - np.mean(gy) * np.mean(gf)
    allf = np.concatenate([gf, gfu])
    var = np.var(allf, ddof=1)
    if var <= 1e-300:
        return 0.0
    # ppi-python: lam = cov(grads, grads_hat) / ((1+n/N) var(grads_hat pooled)), see tests
    lam = cov / ((1 + n / N) * var)
    return float(np.clip(lam, 0, 1))


def ppi_pp(y, f_lab, f_unl):
    return ppi(y, f_lab, f_unl, lam=ppi_lambda(y, f_lab, f_unl))


def folds_for(n, K, rng):
    perm = rng.permutation(n)
    fold = np.empty(n, dtype=int)
    fold[perm] = np.arange(n) % K
    return fold


def aipw(y, f_lab, f_unl, cal="isotonic", K=5, rng=None, crossfit=True, X_lab=None, X_unl=None, cal_kwargs=None, pooled=True):
    """Cross-fitted (or in-sample) AIPW with calibrator `cal`. Returns (y, c, u).

    pooled=True : mean_lab(Y-g)+mean_{lab+unl}(g), the efficient form under i.i.d. labeling (the labeled features enter the g-average).
    pooled=False: mean_lab(Y-g)+mean_unl(g) (rho = 0), the unpooled form: it targets the unlabeled population also when labeling shifts the
                  features (the pooled form then targets a mixture of the two populations); used in E7 only.
    """
    n, N = len(y), len(f_unl)
    rho = n / (n + N) if pooled else 0.0
    mk = CALIBRATORS[cal] if isinstance(cal, str) else cal
    kw = cal_kwargs or {}
    if N == 0:
        return y, np.zeros_like(y), np.empty(0)
    if not crossfit:
        g = mk(**kw).fit(f_lab, y, X_lab)
        return y, (1 - rho) * g.predict(f_lab, X_lab), (1 - rho) * g.predict(f_unl, X_unl)
    rng = rng or np.random.default_rng(0)
    K = min(K, n)
    fold = folds_for(n, K, rng)
    g_lab = np.empty(n)
    g_unl = np.zeros(N)
    for k in range(K):
        tr, te = fold != k, fold == k
        g = mk(**kw).fit(f_lab[tr], y[tr], None if X_lab is None else X_lab[tr])
        g_lab[te] = g.predict(f_lab[te], None if X_lab is None else X_lab[te])
        g_unl += g.predict(f_unl, X_unl)
    g_unl /= K
    return y, (1 - rho) * g_lab, (1 - rho) * g_unl


def point_and_se(y, c, u, ddof=1):
    """ddof=1 throughout this package; ddof=0 reproduces ppi-python's standard errors (tests/)."""
    n, N = len(y), len(u)
    r = y - c
    th = r.mean() + (u.mean() if N else 0.0)
    v = r.var(ddof=ddof) / n + (u.var(ddof=ddof) / N if N > 1 else 0.0)
    return th, np.sqrt(v)
