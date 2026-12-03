"""Potential-outcome mechanisms. mu_i(z) is noise-free; y = mu(z) + eps. The global effect
tau = mean_i mu_i(1) - mean_i mu_i(0) is exact (all-treated / all-control vectors).

Exposures (A binary symmetric, no isolated nodes): f = D^-1 A z, s = A z, f2 = (D^-1 A)^2 z, d = degree.
Parametrisation (delta = direct effect = 1 throughout, gamma = spillover strength at all-treated):
  null          mu = a + delta z
  lin_frac      mu = a + delta z + gamma f
  lin_count     mu = a + delta z + gamma s / dbar              (dbar = mean degree)
  sat_frac      mu = a + delta z + gamma g_k(f),  g_k(f) = tanh(k f)/tanh(k)   (g(0)=0, g(1)=1)
  sat_count     mu = a + delta z + gamma tanh(s / c)            c = count scale (saturates at ~c neighbours)
  threshold     mu = a + delta z + gamma 1[f >= theta]
  two_hop       mu = a + delta z + gamma (0.5 f + 0.5 f2)
  hetero        mu = a + delta z + gamma w_i f,  w_i = d_i^-1/2 / mean(d^-1/2)  (coefficient depends on degree)
  market        mu = a + delta z - gamma zbar                    (zbar = global treated share; no graph dependence)
  sat_frac_two  sat_frac with gamma<0 allowed (sign-opposite spillover): same form, gamma<0
a_i ~ N(0, sa^2) is a fixed unit baseline (drawn once per graph/mechanism seed).
"""
import numpy as np
import scipy.sparse as sp


class Ctx:
    """Graph context: sparse operators and degree."""

    def __init__(self, A):
        self.A = sp.csr_matrix(A)
        self.n = A.shape[0]
        self.d = np.asarray(A.sum(1)).ravel()
        self.dbar = self.d.mean()
        # isolated nodes (only possible in a perturbed 'observed' graph) get f = 0
        self.W = sp.diags(1.0 / np.maximum(self.d, 1.0)) @ self.A
        self.W = sp.csr_matrix(self.W)

    def exposures(self, Z):
        Z = np.asarray(Z)
        if Z.ndim == 1:
            Z = Z[:, None]
        f = self.W @ Z
        return dict(z=Z, f=f, s=self.d[:, None] * f, f2=self.W @ f, d=self.d[:, None], zbar=Z.mean(0, keepdims=True))


class Mechanism:
    def __init__(self, kind, gamma=1.0, delta=1.0, kappa=2.0, theta=0.5, count_scale=3.0, sa=1.0, seed=0):
        self.kind, self.gamma, self.delta = kind, gamma, delta
        self.kappa, self.theta, self.count_scale, self.sa, self.seed = kappa, theta, count_scale, sa, seed
        self.a = None

    def bind(self, ctx):
        rng = np.random.default_rng([self.seed, 17])
        self.a = self.sa * rng.standard_normal(ctx.n) if self.sa > 0 else np.zeros(ctx.n)
        self.ctx = ctx
        if self.kind == "hetero":
            w = ctx.d ** -0.5
            self.w = w / w.mean()
        self.ones = ctx.exposures(np.ones(ctx.n))
        self.zeros = ctx.exposures(np.zeros(ctx.n))
        return self

    def g(self, x):
        k = self.kappa
        return np.tanh(k * x) / np.tanh(k)

    def spill(self, E):
        kd, g = self.kind, self.gamma
        if kd in ("null",):
            return 0.0 * E["f"]
        if kd == "lin_frac":
            return g * E["f"]
        if kd == "lin_count":
            return g * E["s"] / self.ctx.dbar
        if kd == "sat_frac":
            return g * self.g(E["f"])
        if kd == "sat_count":
            return g * np.tanh(E["s"] / self.count_scale)
        if kd == "threshold":
            return g * (E["f"] >= self.theta - 1e-12)
        if kd == "two_hop":
            return g * (0.5 * E["f"] + 0.5 * E["f2"])
        if kd == "hetero":
            return g * self.w[:, None] * E["f"]
        if kd == "market":
            return -g * E["zbar"] * np.ones_like(E["f"])
        raise ValueError(kd)

    def mu(self, Z):
        E = self.ctx.exposures(Z)
        return 1.0 + self.a[:, None] + self.delta * E["z"] + self.spill(E)

    def truth(self):
        m1 = self.mu(np.ones(self.ctx.n))[:, 0]
        m0 = self.mu(np.zeros(self.ctx.n))[:, 0]
        return dict(tau=float((m1 - m0).mean()), tau1=float(m1.mean()), tau0=float(m0.mean()))

    def oracle_features(self, E):
        """Correct-form regression features (n, k, R) for the true mechanism; None if no correct graph form exists."""
        z, f, kd = E["z"], E["f"], self.kind
        one = np.ones_like(z)
        if kd == "null":
            cols = [one, z]
        elif kd in ("lin_frac",):
            cols = [one, z, f]
        elif kd == "lin_count":
            cols = [one, z, E["s"]]
        elif kd == "sat_frac":
            cols = [one, z, self.g(f)]
        elif kd == "sat_count":
            cols = [one, z, np.tanh(E["s"] / self.count_scale)]
        elif kd == "threshold":
            cols = [one, z, (f >= self.theta - 1e-12) * 1.0]
        elif kd == "two_hop":
            cols = [one, z, f, E["f2"]]
        elif kd == "hetero":
            cols = [one, z, self.w[:, None] * f]
        elif kd == "market":
            cols = [one, z, E["zbar"] * one]
        else:
            raise ValueError(kd)
        return np.stack(cols, axis=1)


def draw_noise(ctx, R, sigma, rho, rng):
    """eps = sigma * (sqrt(1-rho) e + sqrt(rho) * closed-neighbourhood-sum(e')/sqrt(1+d)): unit variance sigma^2,
    graph-correlated component with weight rho."""
    e = rng.standard_normal((ctx.n, R))
    if rho <= 0:
        return sigma * e
    e2 = rng.standard_normal((ctx.n, R))
    c = (e2 + ctx.A @ e2) / np.sqrt(1.0 + ctx.d)[:, None]
    return sigma * (np.sqrt(1 - rho) * e + np.sqrt(rho) * c)
