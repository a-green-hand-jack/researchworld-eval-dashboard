"""Conditional composition generators with known conditional laws.

All take features X (n, d) and return compositions (n, K). Continuous generators expose
logpdf(P, X) w.r.t. Lebesgue dp_1..dp_{K-1}; the atomic one (Dirichlet-multinomial) exposes pmf on the lattice.
"""
import numpy as np
from scipy.special import gammaln, softmax, expit, logsumexp
from .geometry import helmert, log_measure


def _eta(X, B, aB):
    E = aB * X @ B.T
    return E - E.mean(1, keepdims=True)


def _floor(P, eps=1e-12):
    P = np.maximum(P, eps)
    return P / P.sum(-1, keepdims=True)


def dir_logpdf(P, A):
    P = np.maximum(P, 1e-300)
    return gammaln(A.sum(-1)) - gammaln(A).sum(-1) + ((A - 1.0) * np.log(P)).sum(-1)


class LogisticNormal:
    """clr(y) = eta(x) + H^T s(x) L eps; s(x) = s0 exp(gamma x_0)."""
    continuous = True

    def __init__(self, K, d, s0, gamma=0.0, aB=1.5, rho=0.3, seed=0):
        self.K, self.d, self.s0, self.gamma, self.aB = K, d, s0, gamma, aB
        self.B = np.random.default_rng(seed).normal(size=(K, d))
        idx = np.arange(K - 1)
        S = rho ** np.abs(idx[:, None] - idx[None, :])
        self.L = np.linalg.cholesky(S)
        self.Sinv = np.linalg.inv(S)
        self.logdetS = np.linalg.slogdet(S)[1]

    def scale(self, X):
        return self.s0 * np.exp(self.gamma * X[:, 0])

    def _mu_w(self, X):
        return _eta(X, self.B, self.aB) @ helmert(self.K).T

    def sample(self, X, rng):
        H = helmert(self.K)
        w = self._mu_w(X) + self.scale(X)[:, None] * (rng.normal(size=(len(X), self.K - 1)) @ self.L.T)
        return _floor(softmax(w @ H, axis=1))

    def logpdf(self, P, X):
        K = self.K
        w = np.log(np.maximum(P, 1e-300)) @ helmert(K).T  # ilr coordinates
        s = self.scale(X)
        r = (w - self._mu_w(X)) / s[:, None]
        lg = -0.5 * np.einsum("ni,ij,nj->n", r, self.Sinv, r) - (K - 1) * np.log(s) \
            - 0.5 * (K - 1) * np.log(2 * np.pi) - 0.5 * self.logdetS
        return lg + log_measure(P, 0) + (K - 1) * np.log(K)


class DirichletReg:
    """y ~ Dirichlet(kappa softmax(eta(x)))."""
    continuous = True

    def __init__(self, K, d, kappa, aB=1.5, seed=0):
        self.K, self.d, self.kappa, self.aB = K, d, kappa, aB
        self.B = np.random.default_rng(seed).normal(size=(K, d))

    def alpha(self, X):
        return self.kappa * softmax(_eta(X, self.B, self.aB), axis=1)

    def sample(self, X, rng):
        A = self.alpha(X)
        G = rng.gamma(np.maximum(A, 1e-3), size=A.shape)  # shape floor avoids all-zero rows
        return _floor(G / G.sum(1, keepdims=True))

    def logpdf(self, P, X):
        return dir_logpdf(P, self.alpha(X))


class MixtureGen:
    """Covariate-dependent mixture: w(x) Dirichlet(kappa softmax(eta_A)) + (1-w(x)) LogisticNormal(eta_B)."""
    continuous = True

    def __init__(self, K, d, kappa, s0, aB=1.5, seed=0, w_fixed=None):
        self.K, self.d = K, d
        self.w_fixed = w_fixed   # None: covariate-dependent weight (main grid); a number: constant weight (addendum D component check)
        self.A = DirichletReg(K, d, kappa, aB, seed)
        self.Bc = LogisticNormal(K, d, s0, 0.0, aB, seed=seed + 101)

    def w(self, X):
        if self.w_fixed is not None:
            return np.full(len(X), float(self.w_fixed))
        return expit(2.0 * X[:, 1])

    def sample(self, X, rng):
        ya = self.A.sample(X, rng)
        yb = self.Bc.sample(X, rng)
        pick = rng.random(len(X)) < self.w(X)
        return np.where(pick[:, None], ya, yb)

    def logpdf(self, P, X):
        w = self.w(X)
        with np.errstate(divide="ignore"):
            return np.logaddexp(np.log(w) + self.A.logpdf(P, X), np.log1p(-w) + self.Bc.logpdf(P, X))


class DirMult:
    """y = counts / N, counts ~ DirMult(N, kappa softmax(eta(x))). Atomic on the lattice {k/N}."""
    continuous = False

    def __init__(self, K, d, kappa, N, aB=1.5, seed=0, categorical=False):
        self.K, self.d, self.kappa, self.N, self.aB = K, d, kappa, N, aB
        self.B = np.random.default_rng(seed).normal(size=(K, d))
        self.categorical = categorical

    def prob(self, X):
        return softmax(_eta(X, self.B, self.aB), axis=1)

    def sample(self, X, rng):
        A = self.kappa * self.prob(X)
        G = rng.gamma(np.maximum(A, 1e-3), size=A.shape)
        pi = G / G.sum(1, keepdims=True)
        C = np.array([rng.multinomial(self.N, p / p.sum()) for p in pi])
        return C / self.N

    def lattice(self):
        K, N = self.K, self.N
        if K != 3:
            raise NotImplementedError("lattice enumeration is for K=3")
        pts = [(i, j, N - i - j) for i in range(N + 1) for j in range(N + 1 - i)]
        return np.array(pts, float)  # counts

    def logpmf(self, C, X):
        """log pmf of counts C (m,K) for each row of X (n,d) -> (n, m)."""
        a = self.kappa * self.prob(X)
        N, k = self.N, self.kappa
        t = gammaln(N + 1.0) - gammaln(C + 1.0).sum(1)  # (m,)
        s = gammaln(a[:, None, :] + C[None]) - gammaln(a[:, None, :])
        return t[None] + gammaln(k) - gammaln(N + k) + s.sum(-1)


def feature_sampler(d, rng, n):
    return rng.uniform(-1.0, 1.0, size=(n, d))


def boundary_mass(gen, rng, n=20000, thr=0.01):
    X = feature_sampler(gen.d, rng, n)
    Y = gen.sample(X, rng)
    return float((Y.min(1) < thr).mean() if gen.continuous else (Y.min(1) == 0).mean())


def make_generator(kind, theta, K=3, d=3, seed=0, N=50, gamma=0.8, aB=0.8):
    """theta: noise knob (larger -> more mass near the boundary)."""
    if kind == "LN-hom":
        return LogisticNormal(K, d, s0=theta, gamma=0.0, aB=aB, seed=seed)
    if kind == "LN-het":
        return LogisticNormal(K, d, s0=theta, gamma=gamma, aB=aB, seed=seed)
    if kind == "DIR":
        return DirichletReg(K, d, kappa=1.0 / theta ** 2, aB=aB, seed=seed)
    if kind == "MIX":
        return MixtureGen(K, d, kappa=1.0 / theta ** 2, s0=theta, aB=aB, seed=seed)
    if kind.startswith("MIX-w"):   # addendum D: MIX with a constant mixing weight (MIX-w0 = its logistic-normal half, MIX-w1 = its Dirichlet half)
        return MixtureGen(K, d, kappa=1.0 / theta ** 2, s0=theta, aB=aB, seed=seed, w_fixed=float(kind[5:]))
    if kind == "DM":
        return DirMult(K, d, kappa=1.0 / theta ** 2, N=N, aB=aB, seed=seed)
    raise ValueError(kind)


def tune_theta(kind, target_b, K=3, d=3, N=50, lo=0.01, hi=20.0, iters=16, seeds=(0, 1, 2, 3)):
    """Bisection (log scale) for theta giving boundary mass ~ target_b, averaged over mean-function draws `seeds`
    (boundary mass = P(min y < 0.01); P(a zero part) for DM). Returns (theta, mean b over seeds); b saturates at the
    value reached at `lo` when the target is below what the mean structure allows."""
    def b_of(theta):
        rng = np.random.default_rng(12345)
        return float(np.mean([boundary_mass(make_generator(kind, theta, K, d, sd, N), rng, 8000) for sd in seeds]))
    if b_of(lo) >= target_b:
        return lo, b_of(lo)
    for _ in range(iters):
        mid = np.sqrt(lo * hi)
        if b_of(mid) < target_b:
            lo = mid
        else:
            hi = mid
    theta = np.sqrt(lo * hi)
    return theta, b_of(theta)
