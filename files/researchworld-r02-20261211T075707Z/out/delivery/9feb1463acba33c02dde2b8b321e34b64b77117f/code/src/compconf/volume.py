"""Importance-sampling volumes of regions on the simplex under the measures m_lam'."""
import numpy as np
from scipy.special import gammaln, logsumexp
from .geometry import log_measure, helmert
from .generators import dir_logpdf

KAPPAS = (3.0, 10.0, 40.0, 160.0)
LN_SIGMAS = (0.3, 1.0, 3.0)  # ilr-scale of logistic-normal proposal components
M0_FLOOR = 1e-3  # the Aitchison measure m_0 is truncated to {min p >= M0_FLOOR} (m_0 of a region touching the boundary is infinite)


class SimplexIS:
    """Stratified mixture proposal centred at yhat: Dirichlet(kappa*yhat+b) components, logistic-normal components
    (Gaussian in ilr coordinates around ilr(yhat)) and a defensive uniform; draws M points on the simplex
    with their proposal log density w.r.t. Lebesgue dp_1..dp_{K-1}."""

    def __init__(self, yhat, M, rng, kappas=KAPPAS, b=0.5, sigmas=LN_SIGMAS):
        K = len(yhat)
        H = helmert(K)
        mu = np.log(yhat) @ H.T
        ncomp = len(kappas) + len(sigmas) + 1
        counts = np.full(ncomp, M // ncomp)
        counts[0] += M - counts.sum()
        pts, comps = [], []
        for kap, c in zip(kappas, counts):
            a = kap * yhat + b
            g = rng.gamma(np.maximum(a, 1e-3), size=(c, K))
            pts.append(g / g.sum(1, keepdims=True))
            comps.append(("dir", a))
        for sg, c in zip(sigmas, counts[len(kappas):]):
            w = mu + sg * rng.normal(size=(c, K - 1))
            e = np.exp(w @ H - (w @ H).max(1, keepdims=True))
            pts.append(e / e.sum(1, keepdims=True))
            comps.append(("ln", sg))
        c = counts[-1]
        g = rng.gamma(1.0, size=(c, K))
        pts.append(g / g.sum(1, keepdims=True))
        comps.append(("dir", np.ones(K)))
        P = np.maximum(np.vstack(pts), 1e-12)
        self.P = P / P.sum(1, keepdims=True)
        self.M = M
        self.interior = self.P.min(1) >= M0_FLOOR
        lq = []
        lmeas0 = log_measure(self.P, 0.0) + (K - 1) * np.log(K)  # log |d ilr / dp|
        w_all = np.log(self.P) @ H.T
        for kind, par in comps:
            if kind == "dir":
                lq.append(dir_logpdf(self.P, np.broadcast_to(par, self.P.shape)))
            else:
                lg = -0.5 * ((w_all - mu) ** 2).sum(1) / par ** 2 - (K - 1) * np.log(par) - 0.5 * (K - 1) * np.log(2 * np.pi)
                lq.append(lg + lmeas0)
        self.logq = logsumexp(np.stack(lq), axis=0) - np.log(ncomp)
        self._lm = {}

    def logw(self, lam_m):
        if lam_m not in self._lm:
            self._lm[lam_m] = log_measure(self.P, lam_m) - self.logq
        return self._lm[lam_m]

    def volume(self, ind, lam_m):
        """vol_m of the region with indicator `ind` (M,) bool, and effective sample size of the estimate."""
        w = np.exp(self.logw(lam_m))
        if lam_m == 0:
            ind = ind & self.interior
        wi = w * ind
        v = wi.sum() / self.M
        ess = wi.sum() ** 2 / max((wi ** 2).sum(), 1e-300)
        rse = wi.std() / np.sqrt(self.M) / v if v > 0 else np.inf
        return v, ess, rse

    def log_total(self, lam_m):
        return float(np.log(np.exp(self.logw(lam_m)).sum() / self.M))
