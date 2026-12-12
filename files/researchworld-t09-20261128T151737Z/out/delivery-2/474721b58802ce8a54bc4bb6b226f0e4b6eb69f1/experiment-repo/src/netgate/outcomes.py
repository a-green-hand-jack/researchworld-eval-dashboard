"""Outcome (interference) models with an exactly computable finite-population GATE.

Potential outcomes are fixed functions of the assignment vector z in {0,1}^n:
        y_i(z) = alpha_i + beta_i z_i + spill_i(z) + eps_i,                     (eps_i frozen at construction)
so that tau = (1/n) sum_i [y_i(1) - y_i(0)] is exact (eps cancels) and a replicate redraws the assignment only.

Exposures: g1_i = (W z)_i  (fraction of treated neighbours, W = row-normalised A), g2_i = (W W z)_i (two-step walk
average), c_i = (A z)_i (count).  The bench family (continuous knobs):
    spill_i = gamma * [ (1-w2) h(g1_i) + w2 h(g2_i) ]              kind in {'exp','pow'}
with h normalised so that h(1)-h(0) = 1 (gamma is then the corner (secant) spillover):
    exp (curvature kappa):  h(g) = (exp(kappa g) - 1) / (exp(kappa) - 1)   (kappa -> 0: linear; kappa>0 convex)
    pow (exponent q)      :  h(g) = g^q                                    (q<1 concave, e.g. q = .5; q>1 convex)
Named stress tests (kind): 'thresh' (logistic in g1, centre 0.5, slope 12, normalised), 'cnt' (degree-multiplicative:
gamma c_i / dbar), 'cntsat' (gamma (1 - exp(-0.3 c_i))), 'inter' (spill + gamma g1 z: the spillover is larger for treated
nodes), 'peer' (linear-in-means equilibrium y = (I - rho W)^-1 (alpha + beta z); tau = beta/(1-rho)).
Other knobs: 'hdir' heterogeneous direct effect beta_i = beta (1 + 0.5 u_c(i)) (u_c: standardised community effect; with
beta = 0 gives tau ~ spillover only), 'hdeg' degree-heterogeneous spillover gamma_i = gamma s_i, s_i ~ d_i^-0.5 with mean 1.
Baseline alpha_i = sigma_a (sqrt(rho_c) u_comm(i) + sqrt(1 - rho_c) v_i); eps_i ~ N(0, sigma_e^2).
"""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu


def _logistic(x):
    return 1.0 / (1.0 + np.exp(-x))


def h_fun(kind, par, g):
    if kind == "exp":
        if abs(par) < 1e-8:
            return g
        return np.expm1(par * g) / np.expm1(par)
    if kind == "pow":
        return np.power(np.clip(g, 0, None), par)
    if kind == "thresh":
        s = lambda x: _logistic(12 * (x - 0.5))
        return (s(g) - s(0.0)) / (s(1.0) - s(0.0))
    raise ValueError(kind)


def h_prime(kind, par, g):
    """Derivative of the normalised h (used by the exact projection / tangent-limit predictions)."""
    if kind == "exp":
        if abs(par) < 1e-8:
            return np.ones_like(g)
        return par * np.exp(par * g) / np.expm1(par)
    if kind == "pow":
        return par * np.power(g, par - 1)
    raise ValueError(kind)


@dataclass
class OutcomeModel:
    graph: object
    kind: str = "exp"
    par: float = 0.0            # kappa (exp) or q (pow)
    beta: float = 1.0           # direct effect
    gamma: float = 1.0          # corner (secant) spillover
    w2: float = 0.0             # weight of two-step exposure
    rho: float = 0.5            # 'peer' only
    hdir: bool = False
    hdeg: bool = False
    sigma_a: float = 1.0
    sigma_e: float = 1.0
    rho_c: float = 0.5
    seed: int = 0
    A_obs: object = None        # (analyst's observed graph may differ; the outcome is generated on graph.A)

    def __post_init__(self):
        g = self.graph
        rng = np.random.default_rng(self.seed + 7919)
        n = g.n
        self.n, self.deg, self.A = n, g.deg, g.A
        self.dbar = self.deg.mean()
        self.W = sp.diags(1.0 / self.deg) @ g.A
        comm = g.comm if g.comm is not None else np.zeros(n, int)
        _, inv = np.unique(comm, return_inverse=True)
        u = rng.standard_normal(inv.max() + 1)[inv]
        v = rng.standard_normal(n)
        self.alpha = self.sigma_a * (np.sqrt(self.rho_c) * u + np.sqrt(1 - self.rho_c) * v)
        self.eps = self.sigma_e * rng.standard_normal(n)       # frozen noise
        self.uc = (u - u.mean()) / (u.std() + 1e-12)
        self.beta_i = self.beta * (1 + 0.5 * self.uc) if self.hdir else np.full(n, self.beta)
        s = self.deg ** -0.5
        self.gam_i = self.gamma * (s / s.mean()) if self.hdeg else np.full(n, self.gamma)
        self.shape_i = self.gam_i / self.gamma if self.gamma != 0 else np.ones(n)
        if self.kind == "peer":
            self._lu = splu((sp.identity(n, format="csc") - self.rho * self.W.tocsc()))
        self.tau = float(np.mean(self.mu(np.ones(n)) - self.mu(np.zeros(n))))   # eps cancels

    # exposures --------------------------------------------------------------
    def g1(self, z):
        return self.W @ z

    def g2(self, z):
        return self.W @ (self.W @ z)

    def mu(self, z):
        """Potential outcome without the frozen noise."""
        z = np.asarray(z, float)
        k = self.kind
        if k == "peer":
            return self._lu.solve(self.alpha + self.beta_i * z)
        base = self.alpha + self.beta_i * z
        g1 = self.g1(z)
        if k == "cnt":
            return base + self.gam_i * (self.A @ z) / self.dbar
        if k == "cntsat":
            return base + self.gam_i * (1 - np.exp(-0.3 * (self.A @ z)))
        hk, hp = ("exp", self.par) if k == "exp" else (("pow", self.par) if k == "pow" else ("thresh", 0.0))
        sp_ = (1 - self.w2) * h_fun(hk, hp, g1)
        if self.w2 > 0:
            sp_ = sp_ + self.w2 * h_fun(hk, hp, self.g2(z))
        out = base + self.gam_i * sp_
        if k == "inter":
            out = base + self.gam_i * g1 + self.gam_i * z * g1
        return out

    def y(self, z):
        """Realised potential outcome vector under assignment z (frozen noise included)."""
        return self.mu(z) + self.eps

    # oracle feature map (correctly specified form, curvature parameter `par` supplied by the caller) --------------
    def oracle_phi(self, z, par=None):
        n = self.n
        one = np.ones(n)
        k = self.kind
        z = np.asarray(z, float)
        if k == "peer":
            return np.c_[one, self._lu.solve(z)]
        if k == "cnt":
            return np.c_[one, z, self.A @ z]
        if k == "cntsat":
            return np.c_[one, z, 1 - np.exp(-0.3 * (self.A @ z))]
        g1 = self.g1(z)
        if k == "inter":
            return np.c_[one, z, g1, z * g1]
        hk, hp = ("exp", self.par if par is None else par) if k == "exp" else (
            ("pow", self.par if par is None else par) if k == "pow" else ("thresh", 0.0))
        hh = h_fun(hk, hp, g1)
        if self.w2 > 0:
            hh = (1 - self.w2) * hh + self.w2 * h_fun(hk, hp, self.g2(z))
        cols = [one, z * (1 + 0.5 * self.uc) if self.hdir else z, (self.shape_i if self.hdeg else 1.0) * hh]
        if self.hdir:
            cols = [one, z, z * self.uc, cols[2]]
        return np.column_stack(cols)

    @property
    def has_par(self):
        return self.kind in ("exp", "pow")
