"""Synthetic data with known truth: Y | f has mean m(f); f ~ Beta(a, b) (a score in [0,1])."""
import numpy as np
from scipy import stats
from scipy.special import expit, logit


def _m_shape(kind, f, strength):
    """Regression function m(f) = (1-s) f + s * shape(f), s = strength in [0,1]; values stay in [0,1]."""
    s = strength
    if kind == "linear":
        return f.copy()
    if kind == "const":        # f carries no information about Y (designed no-gain / hurt regime)
        return np.full_like(f, 0.4)
    if kind == "sigmoid":      # over-confident predictor: m = expit(k*logit(f)) with k<1 (deflated), bounded
        z = logit(np.clip(f, 1e-6, 1 - 1e-6))
        sh = expit(0.35 * z - 0.3)
    elif kind == "step":       # quantised: m jumps at 0.5
        sh = np.where(f < 0.5, 0.1, 0.9)
    elif kind == "ushape":     # non-monotone calibration (isotonic cannot represent it)
        sh = 0.15 + 0.7 * (2 * f - 1) ** 2
    elif kind == "concave":
        sh = np.sqrt(f)
    else:
        raise ValueError(kind)
    return (1 - s) * f + s * sh


class Synth:
    def __init__(self, kind="sigmoid", strength=1.0, a=0.6, b=1.2, ytype="binary", sigma=0.3, hetero=False):
        self.kind, self.strength, self.a, self.b = kind, strength, a, b
        self.ytype, self.sigma, self.hetero = ytype, sigma, hetero
        self._truth()

    def m(self, f):
        return _m_shape(self.kind, f, self.strength)

    def cond_var(self, f):
        m = self.m(f)
        if self.ytype == "binary":
            return m * (1 - m)
        s = self.sigma * (0.4 + 1.2 * f) if self.hetero else self.sigma * np.ones_like(f)
        return s ** 2

    def sample(self, rng, n):
        f = rng.beta(self.a, self.b, size=n)
        m = self.m(f)
        if self.ytype == "binary":
            y = (rng.random(n) < m).astype(float)
        else:
            s = self.sigma * (0.4 + 1.2 * f) if self.hetero else self.sigma
            y = m + s * rng.standard_normal(n)
        return f, y

    def _truth(self, G=2_000_000):
        u = (np.arange(G) + 0.5) / G
        f = stats.beta.ppf(u, self.a, self.b)   # quantile grid = deterministic quadrature over f
        m = self.m(f)
        self.theta = m.mean()
        ev = self.cond_var(f).mean()
        vm = m.var()
        A = np.column_stack([np.ones(G), f])
        beta = np.linalg.lstsq(A, m, rcond=None)[0]
        self.lin = tuple(beta)
        D = np.mean((m - A @ beta) ** 2)
        self.EVar, self.Varm, self.D, self.Vary = ev, vm, D, ev + vm
        self.D_rel = D / ev

    def V_eff(self, n, N):
        return self.EVar / n + self.Varm / (n + N)

    def V_ppi(self, n, N):
        return self.V_eff(n, N) + self.D * N / (n * (n + N))

    def V_cls(self, n):
        return self.Vary / n
