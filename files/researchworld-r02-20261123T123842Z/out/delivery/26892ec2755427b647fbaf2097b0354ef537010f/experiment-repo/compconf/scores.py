"""Nonconformity scores on the simplex. Every score is a callable s(y, ph) -> (n,) with ph the predicted composition.
Fitted quantities (Sigma-hat, scale model, Dirichlet concentration, beta-hat) use the diagnostic split only."""
import numpy as np
from scipy.special import gammaln
from scipy.optimize import minimize_scalar

DELTA = 1e-4


def _rep(y, delta):
    return (y + delta) / (1 + y.shape[1] * delta)


def T(y, gamma, delta=DELTA):
    """Power transform; gamma=0 -> clr of the delta-replaced composition. (y^g - 1)/g up to constants."""
    if gamma == 0:
        l = np.log(_rep(y, delta))
        return l - l.mean(-1, keepdims=True)
    return (np.maximum(y, 0) ** gamma - 1.0) / gamma


def power_score(gamma, delta=DELTA):
    def s(y, ph):
        return np.linalg.norm(T(y, gamma, delta) - T(ph, gamma, delta), axis=-1)
    return s


def maha_score(gamma, yd, phd, delta=DELTA, ridge=1e-3):
    R = T(yd, gamma, delta) - T(phd, gamma, delta)
    S = np.cov(R.T)
    K = S.shape[0]
    S = S + ridge * np.trace(S) / K * np.eye(K)
    P = np.linalg.inv(S)

    def s(y, ph):
        r = T(y, gamma, delta) - T(ph, gamma, delta)
        return np.sqrt(np.einsum("...i,ij,...j->...", r, P, r))
    s.P = P
    return s


def _lfeat(ph):
    lm = np.log(ph.min(1))
    ent = -(ph * np.log(ph + 1e-300)).sum(1)
    q = np.log((ph ** 2).sum(1))
    return np.stack([np.ones(len(ph)), lm, lm ** 2, ent, ent ** 2, q], 1)


def local_score(yd, phd, lam=1e-3):
    r = np.log(np.linalg.norm(yd - phd, axis=1) + 1e-12)
    F = _lfeat(phd)
    w = np.linalg.solve(F.T @ F + lam * len(F) * np.eye(F.shape[1]), F.T @ r)

    def s(y, ph):
        sig = np.exp(_lfeat(np.broadcast_to(ph, y.shape) if ph.ndim == 1 else ph) @ w)
        return np.linalg.norm(y - ph, axis=-1) / sig
    return s


def dir_logpdf(y, a):
    return gammaln(a.sum(-1)) - gammaln(a).sum(-1) + ((a - 1) * np.log(y)).sum(-1)


def fit_conc(yd, phd, delta=1e-6):
    yy = _rep(yd, delta)

    def nll(lc):
        return -dir_logpdf(yy, np.exp(lc) * phd).mean()
    r = minimize_scalar(nll, bounds=(np.log(0.5), np.log(1e6)), method="bounded")
    return float(np.exp(r.x))


def dirnll_score(c, delta=1e-6):
    def s(y, ph):
        return -dir_logpdf(_rep(y, delta), c * ph)
    return s


def gamma_from_beta(beta, lo=0.1, hi=1.0):
    return float(np.clip(1.0 - beta, lo, hi))


def beta_hat(yd, phd, eps=1e-3, nbins=20, pmax=1.0, nboot=0, rng=None):
    """Variance-power exponent: slope of log RMS(y_i - p_i) on log mean p over equal-count bins of p."""
    n, K = yd.shape
    P = phd.ravel()
    R2 = ((yd - phd) ** 2).ravel()
    img = np.repeat(np.arange(n), K)
    keep = (P >= eps) & (P <= pmax)
    share_dropped = 1 - keep.mean()
    P, R2, img = P[keep], R2[keep], img[keep]
    order = np.argsort(P)
    edges = np.array_split(order, nbins)
    bin_id = np.empty(len(P), int)
    for b, idx in enumerate(edges):
        bin_id[idx] = b

    def slope(w_img=None):
        w = np.ones(len(P)) if w_img is None else w_img[img]
        cnt = np.bincount(bin_id, w, nbins)
        pm = np.bincount(bin_id, w * P, nbins) / np.maximum(cnt, 1e-12)
        s = np.sqrt(np.bincount(bin_id, w * R2, nbins) / np.maximum(cnt, 1e-12))
        ok = (cnt > 0) & (s > 0)
        X, Y, W = np.log(pm[ok]), np.log(s[ok]), cnt[ok]
        xm, ym = np.average(X, weights=W), np.average(Y, weights=W)
        return np.sum(W * (X - xm) * (Y - ym)) / np.sum(W * (X - xm) ** 2)

    b0 = slope()
    ci = None
    if nboot:
        rng = rng or np.random.default_rng(0)
        bs = [slope(np.bincount(rng.integers(0, n, n), minlength=n).astype(float)) for _ in range(nboot)]
        ci = (float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5)))
    return float(b0), ci, float(share_dropped)


def conf_threshold(s_cal, alpha):
    n = len(s_cal)
    k = int(np.ceil((n + 1) * (1 - alpha)))
    if k > n:
        return np.inf
    return np.partition(s_cal, k - 1)[k - 1]
