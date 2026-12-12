"""Split-conformal prediction on the simplex: scores/geometries, data generators, evaluation.

Every method is a *region* R(x) = {y in simplex : raw(y, yhat(x)) <= thr(x)} with a conformal threshold.
All methods share the same predictor yhat and the same calibration set; they differ only in the score.
"""
import numpy as np
from scipy.special import gammaln, digamma, polygamma, softmax as _softmax
from scipy.optimize import minimize, minimize_scalar

ALPHA = 0.1
EPS_DEFAULT = 1e-3


# ----------------------------------------------------------------------------- helpers
def smooth(Y, eps):
    """Additive smoothing that keeps the simplex: (y+eps)/(1+K eps)."""
    K = Y.shape[-1]
    return (Y + eps) / (1.0 + K * eps)


def clr(Y):
    L = np.log(Y)
    return L - L.mean(-1, keepdims=True)


def dir_logpdf(Y, A):
    """log density of Dirichlet(A) at Y (rows broadcast)."""
    return gammaln(A.sum(-1)) - gammaln(A).sum(-1) + ((A - 1.0) * np.log(Y)).sum(-1)


def conformal_k(n, alpha):
    return int(np.ceil((n + 1) * (1 - alpha)))


def conformal_quantile(s, alpha):
    n = len(s); k = conformal_k(n, alpha)
    if k > n:
        return np.inf
    return np.partition(s, k - 1)[k - 1]


def rand_cover(s_cal, s_test, alpha, rng):
    """Randomised (tie-broken) conformal coverage indicator; exactly 1-alpha under exchangeability."""
    srt = np.sort(s_cal); n = len(srt)
    lt = np.searchsorted(srt, s_test, "left"); le = np.searchsorted(srt, s_test, "right")
    g = n - le; eq = le - lt
    p = (g + rng.random(len(s_test)) * (eq + 1)) / (n + 1)
    return p > alpha


# ----------------------------------------------------------------------------- methods
class Method:
    name = "base"
    needs_aux = False

    def fit_aux(self, Yaux, Paux, Xaux):
        pass

    def raw(self, Y, P):  # Y,P broadcastable (...,K) -> (...)
        raise NotImplementedError

    def scale(self, P, X):
        return np.ones(P.shape[0])

    def calibrate(self, Ycal, Pcal, Xcal, alpha):
        s = self.raw(Ycal, Pcal) / self.scale(Pcal, Xcal)
        self.q = conformal_quantile(s, alpha)
        self.s_cal = s

    def score(self, Y, P, X):
        return self.raw(Y, P) / self.scale(P, X)

    def thr(self, P, X):  # per-point threshold on raw score
        return self.q * self.scale(P, X)


class L2(Method):
    name = "L2"
    def raw(self, Y, P): return np.sqrt(((Y - P) ** 2).sum(-1))

class L1(Method):
    name = "L1"
    def raw(self, Y, P): return np.abs(Y - P).sum(-1)

class Linf(Method):
    name = "Linf"
    def raw(self, Y, P): return np.abs(Y - P).max(-1)

class Hell(Method):
    name = "Hell"
    def raw(self, Y, P): return np.sqrt(((np.sqrt(Y) - np.sqrt(P)) ** 2).sum(-1))

class Ait(Method):
    def __init__(self, eps=EPS_DEFAULT):
        self.eps = eps
        self.name = "Ait" if eps == EPS_DEFAULT else f"Ait_e{eps:g}"
    def raw(self, Y, P):
        return np.sqrt(((clr(smooth(Y, self.eps)) - clr(smooth(P, self.eps))) ** 2).sum(-1))

class KL(Method):
    """Forward KL(y || yhat) with additive smoothing of both arguments."""
    def __init__(self, eps=EPS_DEFAULT):
        self.eps = eps
        self.name = "KL" if eps == EPS_DEFAULT else f"KL_e{eps:g}"
    def raw(self, Y, P):
        Ys, Ps = smooth(Y, self.eps), smooth(P, self.eps)
        return (Ys * (np.log(Ys) - np.log(Ps))).sum(-1)

class DirNLL(Method):
    """Parametric score: -log Dirichlet(y; kappa_hat * yhat), kappa_hat = MLE on the aux split."""
    name = "DirNLL"
    needs_aux = True
    def __init__(self, eps=EPS_DEFAULT):
        self.eps = eps
    def raw(self, Y, P):
        return -dir_logpdf(smooth(Y, self.eps), self.kappa * smooth(P, self.eps))
    def fit_aux(self, Yaux, Paux, Xaux):
        f = lambda lk: -dir_logpdf(smooth(Yaux, self.eps), np.exp(lk) * smooth(Paux, self.eps)).mean()
        self.kappa = float(np.exp(minimize_scalar(f, bounds=(np.log(0.5), np.log(1e5)), method="bounded").x))

class NominalDir(DirNLL):
    """Uncalibrated baseline: region = (1-alpha) HPD set of the fitted Dirichlet(kappa_hat*yhat) (no conformal step)."""
    name = "NominalDir"
    def __init__(self, eps=EPS_DEFAULT, nsim=200, seed=0):
        super().__init__(eps); self.nsim = nsim; self.seed = seed
    def calibrate(self, Ycal, Pcal, Xcal, alpha):
        self.alpha = alpha; self.q = np.nan; self.s_cal = None
    def thr(self, P, X):
        rng = np.random.default_rng(self.seed)
        A = self.kappa * smooth(P, self.eps)                     # (n,K)
        G = rng.gamma(np.broadcast_to(A[:, None, :], (len(A), self.nsim, A.shape[1])))
        Ysim = G / G.sum(-1, keepdims=True)
        s = -dir_logpdf(smooth(Ysim, self.eps), A[:, None, :])    # (n,nsim)
        return np.quantile(s, 1 - self.alpha, axis=1)
    def score(self, Y, P, X): return self.raw(Y, P)
    # raw() is already the NLL; membership uses raw <= thr(P)

class L2norm(Method):
    """Locally adaptive L2: ||y-yhat|| / sigma_hat(x); sigma_hat = exp(ridge fit of log residual norm on features)."""
    name = "L2norm"
    needs_aux = True
    def __init__(self, use_x=True, lam=1.0):
        self.use_x = use_x; self.lam = lam
    def feat(self, P, X):
        f = [np.ones((len(P), 1)), np.sqrt(P)]
        if self.use_x and X is not None:
            f.append(X)
        return np.concatenate(f, 1)
    def raw(self, Y, P): return np.sqrt(((Y - P) ** 2).sum(-1))
    def fit_aux(self, Yaux, Paux, Xaux):
        F = self.feat(Paux, Xaux); t = np.log(self.raw(Yaux, Paux) + 1e-4)
        R = self.lam * np.eye(F.shape[1]); R[0, 0] = 0
        self.w = np.linalg.solve(F.T @ F + R, F.T @ t)
    def scale(self, P, X):
        return np.exp(np.clip(self.feat(P, X) @ self.w, -8, 3))

class Maha(Method):
    """Ellipsoid in Hellinger (sqrt) coordinates with residual covariance estimated on the aux split."""
    name = "MahaSqrt"
    needs_aux = True
    def fit_aux(self, Yaux, Paux, Xaux):
        R = np.sqrt(Yaux) - np.sqrt(Paux)
        S = R.T @ R / len(R); K = S.shape[0]
        S = S + 1e-3 * np.trace(S) / K * np.eye(K)
        self.Sinv = np.linalg.inv(S)
    def raw(self, Y, P):
        R = np.sqrt(Y) - np.sqrt(P)
        return np.sqrt(np.einsum("...i,ij,...j->...", R, self.Sinv, R))

class BoxMax(Method):
    """Scaled sup-norm: max_i |y_i - yhat_i| / s_i, s_i = aux residual sd (joint box, exact calibration)."""
    name = "BoxMax"
    needs_aux = True
    def fit_aux(self, Yaux, Paux, Xaux):
        self.s = (Yaux - Paux).std(0) + 1e-6
    def raw(self, Y, P): return (np.abs(Y - P) / self.s).max(-1)

class BoxBonf(Method):
    """Per-component split-conformal intervals at level alpha/K (Bonferroni); region = product of the intervals."""
    name = "BoxBonf"
    def raw(self, Y, P): return (np.abs(Y - P) / self.qk).max(-1)
    def calibrate(self, Ycal, Pcal, Xcal, alpha):
        K = Ycal.shape[1]
        self.qk = np.array([conformal_quantile(np.abs(Ycal[:, k] - Pcal[:, k]), alpha / K) for k in range(K)])
        self.qk = np.where(np.isfinite(self.qk), self.qk, 1.0) + 1e-12
        self.q = 1.0
        self.s_cal = self.raw(Ycal, Pcal)


def default_methods(eps_ablation=True, use_x=True):
    ms = [L2(), L1(), Linf(), Hell(), Ait(), KL(), DirNLL(), L2norm(use_x=use_x), Maha(), BoxMax(), BoxBonf(), NominalDir()]
    if eps_ablation:
        for e in (1e-4, 1e-2, 1e-1):
            ms += [Ait(e), KL(e)]
    return ms


# ----------------------------------------------------------------------------- synthetic worlds
def make_world(rng, K, p=5, scale=0.4, gamma=0.0):
    return dict(K=K, p=p, gamma=gamma, B=rng.normal(0, scale, (K, p)), b0=rng.normal(0, 0.3, K),
                B2=rng.normal(0, 0.3, (K, p)))

def eta(w, X):
    e = X @ w["B"].T + w["b0"]
    if w["gamma"]:
        e = e + w["gamma"] * ((X ** 2 - 1) @ w["B2"].T)
    return e

def central(w, X):
    return _softmax(eta(w, X), axis=1)

def kappa_of(noise, level, X):
    if noise == "DirHet":
        return level * np.exp(0.8 * X[:, 0])
    return np.full(len(X), float(level))

def sample_y(rng, w, X, noise, level):
    mu = central(w, X); n, K = mu.shape
    if noise in ("Dir", "DirHet"):
        G = rng.gamma(np.maximum(kappa_of(noise, level, X)[:, None] * mu, 1e-3))
        Y = G / G.sum(1, keepdims=True)
        return np.maximum(Y, 1e-300) / np.maximum(Y, 1e-300).sum(1, keepdims=True)
    if noise == "LN":
        return _softmax(eta(w, X) + level * rng.standard_normal((n, K)), axis=1)
    if noise == "Mult":
        return rng.multinomial(int(level), mu) / float(level)
    raise ValueError(noise)

def fit_softmax_linear(X, Y, lam=1e-3):
    """Softmax-linear model fit by cross-entropy against (soft) targets."""
    n, p = X.shape; K = Y.shape[1]; Xb = np.c_[np.ones(n), X]
    def f(wv):
        W = wv.reshape(K, p + 1); Z = Xb @ W.T
        lse = np.log(np.exp(Z - Z.max(1, keepdims=True)).sum(1)) + Z.max(1)
        P = np.exp(Z - lse[:, None])
        loss = -(Y * (Z - lse[:, None])).sum(1).mean() + 0.5 * lam * (W[:, 1:] ** 2).sum()
        G = (P - Y).T @ Xb / n; G[:, 1:] += lam * W[:, 1:]
        return loss, G.ravel()
    r = minimize(f, np.zeros(K * (p + 1)), jac=True, method="L-BFGS-B", options=dict(maxiter=300))
    W = r.x.reshape(K, p + 1)
    return lambda Xn: _softmax(np.c_[np.ones(len(Xn)), Xn] @ W.T, axis=1)


# ----------------------------------------------------------------------------- evaluation
def slice_bins(P, nb=5):
    """Equal-mass bins of the max component of yhat (0 = most uncertain ... nb-1 = near a vertex)."""
    m = P.max(1); r = np.argsort(np.argsort(m)); return (r * nb // len(m)).astype(int)

def evaluate_methods(methods, Ycal, Pcal, Xcal, Yte, Pte, Xte, alpha, rng, n_mms=100, ref=None, n_vol=20, slice2=None):
    """Calibrate each method, return per-method dict of metrics on the test set.
    ref: optional dict a->(M,K) reference Dirichlet(a) samples for volume fractions (K=3 only)."""
    nb = 5; bins = slice_bins(Pte, nb); out = {}
    bins2 = None if slice2 is None else (np.argsort(np.argsort(slice2)) * nb // len(slice2)).astype(int)
    ntest = len(Yte); mi = np.arange(min(n_mms, ntest)); vi = np.arange(min(n_vol, ntest))
    for m in methods:
        m.calibrate(Ycal, Pcal, Xcal, alpha)
        if m.name == "NominalDir":
            thr = m.thr(Pte, Xte); s = m.raw(Yte, Pte); cov = s <= thr
            covr = cov  # no tie-breaking applicable
        else:
            s = m.score(Yte, Pte, Xte); cov = s <= m.q
            covr = rand_cover(m.s_cal, s, alpha, rng)
            thr = m.thr(Pte, Xte)
        r = dict(cov=cov.mean(), cov_rand=covr.mean(),
                 bins=np.array([cov[bins == b].mean() for b in range(nb)]),
                 q=m.q)
        if bins2 is not None:
            r["bins2"] = np.array([cov[bins2 == b].mean() for b in range(nb)])
        # marginal-mass size: fraction of *other* test targets inside R(x_i)
        inside = np.array([(m.raw(Yte, np.broadcast_to(Pte[i], Yte.shape)) <= thr[i]).mean() for i in mi])
        r["mms"] = inside.mean()
        if ref is not None:
            for a, Yref in ref.items():
                r[f"vol_{a}"] = np.mean([(m.raw(Yref, np.broadcast_to(Pte[i], Yref.shape)) <= thr[i]).mean() for i in vi])
        out[m.name] = r
    return out
