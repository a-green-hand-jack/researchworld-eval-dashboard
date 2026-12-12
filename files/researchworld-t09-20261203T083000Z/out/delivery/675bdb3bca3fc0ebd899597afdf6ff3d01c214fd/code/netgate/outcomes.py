"""Potential-outcome generators with interference.

Y_i(z) = mu_i + b z_i + (1 + delta z_i) * gamma * S_i(z) + sigma * eps_i,
with S_i in [0,1] a shape of the neighbourhood exposure, S_i(all 0)=0, S_i(all 1)=1 (mean over i),
so tau = b + gamma (1 + delta) exactly for every shape.
"""
from dataclasses import dataclass, field, asdict
import numpy as np


@dataclass(frozen=True)
class Outcome:
    shape: str = "frac"      # frac | cnt | twohop | pow | pow2 | pow3 | sqrt | sat | thresh
    b: float = 1.0           # direct effect
    gamma: float = 1.0       # interference strength
    delta: float = 0.0       # direct x interference interaction
    sigma: float = 1.0       # idiosyncratic noise sd
    cov_sd: float = 0.0      # baseline loading on observed covariate x
    comm_sd: float = 0.0     # community-level baseline sd (planted blocks / Louvain)
    smooth_sd: float = 0.0   # graph-smooth baseline sd (W^3 of white noise, rescaled)
    kappa: float = 0.5       # saturation rate for 'sat' (per treated neighbour)
    theta: float = 0.5       # threshold location for 'thresh'
    steep: float = 10.0      # threshold steepness
    q: float = 2.0           # exponent for 'pow'
    T: int = 3               # rounds for 'dyn' (linear-in-means dynamics, Eckles et al. 2017 style)

    @property
    def tau(self):
        return self.b + self.gamma * (1.0 + self.delta)

    def tag(self):
        return "_".join(f"{k}={v}" for k, v in asdict(self).items())


def two_hop(g, z):
    """Share of treated among non-backtracking 2-step walks from i (all-treated -> 1, all-control -> 0)."""
    num = g.A @ (g.A @ z) - g.deg * z
    den = g.A @ g.deg - g.deg
    return np.where(den > 0, num / np.maximum(den, 1e-12), 0.0)


def exposure(g, z):
    frac = g.W @ z
    cnt = g.A @ z
    frac2 = two_hop(g, z)
    return frac, cnt, frac2


def shape_fn(o: Outcome, g, frac, cnt, frac2):
    s = o.shape
    if s == "frac":
        return frac
    if s == "cnt":
        return cnt / g.deg.mean()
    if s == "twohop":
        return 0.5 * frac + 0.5 * frac2
    if s == "pow":
        return frac ** o.q
    if s == "pow2":
        return frac ** 2
    if s == "pow3":
        return frac ** 3
    if s == "sqrt":
        return np.sqrt(frac)
    if s == "sat":
        return (1 - np.exp(-o.kappa * cnt)) / (1 - np.exp(-o.kappa * g.deg))
    if s == "thresh":
        sg = lambda t: 1 / (1 + np.exp(-o.steep * (t - o.theta)))
        lo, hi = sg(0.0), sg(1.0)
        return (sg(frac) - lo) / (hi - lo)
    raise ValueError(s)


class World:
    """Fixed-per-graph quantities: baseline mu, covariate x. Draw noise per replicate."""

    def __init__(self, g, o: Outcome, seed):
        rng = np.random.default_rng(seed)
        n = g.n
        self.g, self.o = g, o
        self.x = rng.standard_normal(n)
        mu = o.cov_sd * self.x
        if o.comm_sd > 0:
            labs = g.blocks
            u = rng.standard_normal(labs.max() + 1)
            mu = mu + o.comm_sd * u[labs]
        if o.smooth_sd > 0:
            h = rng.standard_normal(n)
            for _ in range(3):
                h = g.W @ h
            h = (h - h.mean()) / h.std()
            mu = mu + o.smooth_sd * h
        self.mu = mu

    def noiseless(self, z):
        o, g = self.o, self.g
        frac, cnt, frac2 = exposure(g, z)
        if o.shape == "dyn":
            m = np.zeros(g.n)
            for _ in range(o.T):
                m = self.mu + o.b * z + o.gamma * (g.W @ m)
            return m, (frac, cnt, frac2, m)
        S = shape_fn(o, g, frac, cnt, frac2)
        return self.mu + o.b * z + (1.0 + o.delta * z) * o.gamma * S, (frac, cnt, frac2, S)

    def tau(self):
        n = self.g.n
        y1, _ = self.noiseless(np.ones(n))
        y0, _ = self.noiseless(np.zeros(n))
        return float(np.mean(y1 - y0))

    def sample(self, z, eps):
        y, aux = self.noiseless(z)
        return y + self.o.sigma * eps, aux
