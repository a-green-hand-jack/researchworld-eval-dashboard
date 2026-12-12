"""Conformal (and one non-conformal control) region methods on the simplex.

Every method defines a region R(yhat) = {y : score(y, yhat) <= thr(yhat)} with
  fit(Yh_fit, Y_fit)        extra information, fitted on the *fit* set (disjoint from calibration)
  score(Y, Yh)              broadcasting nonconformity score
  group(Yh)                 Mondrian group ids (all 0 for plain split CP)
  calibrate(Yh_cal, Y_cal, alpha)   finite-sample conformal threshold per group
  thr(Yh)                   threshold per point
"""
import numpy as np
from scipy.optimize import minimize_scalar
from . import scores as S
from .simplex import entropy, zero_replace, dirichlet_logpdf, sample_dirichlet

def conformal_quantile(s, alpha):
    """(ceil((n+1)(1-alpha)))-th smallest of n scores; +inf if that rank exceeds n."""
    n = len(s)
    k = int(np.ceil((n + 1) * (1 - alpha)))
    if k > n:
        return np.inf
    return np.partition(s, k - 1)[k - 1]

class SplitScore:
    """Split CP with a plain distance-type score from scores.SCORES."""
    conformal = True
    def __init__(self, score, eps=1e-3, name=None):
        self.sname, self.eps = score, eps
        self.name = name or f"split-{score}"
        self._f = S.SCORES[score]
    def fit(self, Yh, Y): return self
    def score(self, Y, Yh): return self._f(Y, Yh, eps=self.eps)
    def group(self, Yh): return np.zeros(Yh.shape[:-1], int)
    def calibrate(self, Yh, Y, alpha):
        s = self.score(Y, Yh); g = self.group(Yh)
        self._q = {int(k): conformal_quantile(s[g == k], alpha) for k in np.unique(g)}
        self._ng = {int(k): int((g == k).sum()) for k in np.unique(g)}
        return self
    def thr(self, Yh):
        g = self.group(Yh)
        out = np.full(g.shape, np.nan)
        for k, q in self._q.items(): out[g == k] = q
        # a group unseen at calibration cannot be covered -> infinite threshold
        out[np.isnan(out)] = np.inf
        return out

class LocalL2(SplitScore):
    """Locally normalised L2: ||y-yhat|| / sigma(yhat), log sigma linear in log yhat, fitted on the fit set."""
    def __init__(self, eps=1e-3, name="split-LNL2"):
        super().__init__("L2", eps, name)
    def _feat(self, Yh):
        return np.concatenate([np.ones(Yh.shape[:-1] + (1,)), np.log(np.clip(Yh, 1e-6, None))], -1)
    def fit(self, Yh, Y):
        r = np.log(S.l2(Y, Yh) + 1e-4); F = self._feat(Yh)
        A = F.T @ F + 1e-3 * np.eye(F.shape[1])
        self.beta = np.linalg.solve(A, F.T @ r); return self
    def sigma(self, Yh): return np.exp(np.clip(self._feat(Yh) @ self.beta, -9, 2))
    def score(self, Y, Yh): return S.l2(Y, Yh) / self.sigma(Yh)

class MondrianL2(SplitScore):
    """Mondrian split CP with L2 score; groups = terciles (cutoffs fixed on the fit set) of 'entropy' (S1) or 'min' (S2) of yhat."""
    def __init__(self, by="entropy", score="L2", eps=1e-3, ngroups=3):
        super().__init__(score, eps, f"mond-{'S1' if by=='entropy' else 'S2'}-{score}")
        self.by, self.ng = by, ngroups
    def _stat(self, Yh): return entropy(Yh) if self.by == "entropy" else Yh.min(-1)
    def fit(self, Yh, Y):
        self.cuts = np.quantile(self._stat(Yh), np.linspace(0, 1, self.ng + 1)[1:-1]); return self
    def group(self, Yh): return np.searchsorted(self.cuts, self._stat(Yh))

class Ellipsoid(SplitScore):
    """Multi-output ellipsoid: Mahalanobis distance of the residual y-yhat with the global residual covariance (fit set), pseudo-inverse on the simplex tangent space."""
    def __init__(self, name="ellipsoid"):
        super().__init__("L2", name=name)
    def fit(self, Yh, Y):
        R = Y - Yh; D = R.shape[-1]
        C = np.cov(R.T) + 1e-10 * np.eye(D)
        P = np.eye(D) - np.ones((D, D)) / D          # project to sum-zero subspace
        w, V = np.linalg.eigh(P @ C @ P)
        keep = w > 1e-9 * w.max()
        self.W = V[:, keep] / np.sqrt(w[keep]); return self
    def score(self, Y, Yh):
        return np.sqrt((((Y - Yh) @ self.W) ** 2).sum(-1))

class DirichletHPD(SplitScore):
    """Conformal HPD: score = -log Dir(y | kappa_hat * yhat), kappa_hat = MLE on the fit set (y zero-replaced)."""
    def __init__(self, eps=1e-3, name="HPD-Dir"):
        super().__init__("L2", eps, name)
    def fit(self, Yh, Y):
        Ye = zero_replace(Y, self.eps)
        f = lambda lk: -dirichlet_logpdf(Ye, np.exp(lk) * Yh).mean()
        self.kappa = float(np.exp(minimize_scalar(f, bounds=(-3, 12), method="bounded").x)); return self
    def score(self, Y, Yh):
        return -dirichlet_logpdf(zero_replace(Y, self.eps), self.kappa * Yh)

class DirichletCredible(DirichletHPD):
    """NON-conformal control: the (1-alpha) HPD credible region of the fitted Dirichlet, threshold taken from the fitted model by Monte Carlo (no calibration)."""
    conformal = False
    def __init__(self, eps=1e-3, M=300, seed=0, name="Dir-credible"):
        super().__init__(eps, name); self.M, self.seed = M, seed
    def calibrate(self, Yh, Y, alpha): self.alpha = alpha; return self
    def thr(self, Yh):
        rng = np.random.default_rng(self.seed)
        n, D = Yh.shape; out = np.empty(n)
        for i0 in range(0, n, 2000):
            sl = slice(i0, i0 + 2000); a = self.kappa * Yh[sl]
            Z = sample_dirichlet(rng, np.repeat(a, self.M, 0)).reshape(-1, self.M, D)
            lp = -dirichlet_logpdf(zero_replace(Z, self.eps), a[:, None, :])
            out[sl] = np.quantile(lp, 1 - self.alpha, axis=1)
        return out

def default_methods(eps=1e-3, scores=("L2", "TV", "Hel", "KL", "Ait")):
    ms = [SplitScore(s, eps) for s in scores]
    ms += [LocalL2(eps), MondrianL2("entropy"), MondrianL2("min"), DirichletHPD(eps), Ellipsoid(), DirichletCredible(eps)]
    return ms
