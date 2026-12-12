"""Outcome mechanisms. Potential outcome of unit i under assignment T:

    y_i = a_i + tau * T_i + h(F_i, Z_i, F2_i, T_i; d_i) + eps_i

F_i = fraction of treated neighbours, Z_i = count of treated neighbours, F2_i = second-hop fraction.
All mechanisms are normalised so that, per unit, h(0)=0 and the *mean* unit-level GATE
(direct + spillover) equals `gate` and the direct effect equals `tau` (default GATE=1, tau=0.3), so
curvature is the only thing that changes across the one-hop exposure-response shapes.
The exact GATE of the generated population is  mean_i [ y_i(all 1) - y_i(all 0) ]  (noise-free).
a_i = u_i + beta_deg * zscore(log d_i): fixed (per graph) unit heterogeneity, and a baseline that
depends on degree (H3).
"""
from dataclasses import dataclass, field

import numpy as np


def _sat(f, k=4.0):
    return (1 - np.exp(-k * f)) / (1 - np.exp(-k))


def _convex(f, k=4.0):
    return (np.exp(k * f) - 1) / (np.exp(k) - 1)


def _sigm(f, theta, w):
    s = lambda x: 1.0 / (1.0 + np.exp(-(x - theta) / w))
    return (s(f) - s(0.0)) / (s(1.0) - s(0.0))


@dataclass
class Mechanism:
    name: str
    shape: str = "linear"       # linear | count | sat | convex | thresh | thresh75 | twohop | interact
    gate: float = 1.0
    tau: float = 0.3
    beta_deg: float = 0.0       # baseline dependence on degree (sd units of a_i per sd of log d)
    sd_u: float = 0.0           # sd of iid fixed unit effect
    one_hop: bool = field(init=False)

    def __post_init__(self):
        self.one_hop = self.shape != "twohop"

    # spillover part gamma = gate - tau
    @property
    def gamma(self):
        return self.gate - self.tau

    def h(self, F, Z, F2, T, d, dbar):
        g = self.gamma
        s = self.shape
        if s == "linear":
            return g * F
        if s == "count":
            return g * Z / dbar          # unit-level effect g*d_i/dbar; mean over units = g
        if s == "sat":
            return g * _sat(F)
        if s == "convex":
            return g * _convex(F)
        if s == "thresh":
            return g * _sigm(F, 0.5, 0.08)
        if s == "thresh75":
            return g * _sigm(F, 0.75, 0.06)
        if s == "twohop":
            return g * (0.7 * F + 0.3 * F2)
        if s == "interact":            # spillover split: half additive, half treated-only interaction
            return 0.5 * g * F + 0.5 * g * T * F
        raise ValueError(s)

    def baseline(self, d, rng_seed):
        rng = np.random.default_rng(rng_seed)
        ld = np.log(d)
        z = (ld - ld.mean()) / (ld.std() + 1e-12)
        return self.sd_u * rng.standard_normal(len(d)) + self.beta_deg * z

    def signal(self, a, T, F, Z, F2, d, dbar):
        return a + self.tau * T + self.h(F, Z, F2, T, d, dbar)

    def gate_exact(self, a, d, dbar):
        one = np.ones_like(d)
        y1 = self.signal(a, one, one, d, one, d, dbar)
        y0 = self.signal(a, 0 * one, 0 * one, 0 * d, 0 * one, d, dbar)
        return float(np.mean(y1 - y0))


CORE = {
    "linear": dict(shape="linear"),
    "count": dict(shape="count"),
    "sat": dict(shape="sat"),
    "convex": dict(shape="convex"),
    "thresh": dict(shape="thresh"),
    "thresh75": dict(shape="thresh75"),
    "twohop": dict(shape="twohop"),
    "interact": dict(shape="interact"),
}


def get(name, **kw):
    spec = dict(CORE[name])
    spec.update(kw)
    return Mechanism(name=name, **spec)


def curvature_bound(name):
    """B = max |h''(F)| of the mechanism's exposure-response in the exposure fraction F (per unit), by second differences.
    Zero for mechanisms linear in F at fixed T (count: linear in Z = d F; interact; linear)."""
    mm = get(name)
    if mm.shape in ("count", "interact", "twohop"):
        return 0.0
    t = np.linspace(0, 1, 4001)
    h = mm.h(t, t * 10.0, t, 0 * t, 10.0, 10.0)
    b = float(np.abs(np.diff(h, 2) / (t[1] - t[0]) ** 2).max())
    return b if b > 1e-6 else 0.0   # linear: rounding noise only
