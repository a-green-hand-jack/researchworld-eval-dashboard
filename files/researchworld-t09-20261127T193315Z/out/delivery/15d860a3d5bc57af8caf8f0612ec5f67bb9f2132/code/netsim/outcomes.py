"""Parametric potential-outcome family with continuous knobs.

Y_i(z) = a_i + b_i z_i + gamma * [ (1-kappa) g1_i + kappa s(g1_i) ] + gamma * w2 * g2_i + sigma * e_i

  g1 = fraction of 1-hop neighbours treated, g2 = fraction of (2-walk) 2-hop neighbours treated;
  s: shape map with s(0)=0, s(1)=1 ('sat': concave saturating (lam>0) / convex (lam<0); 'sig': smooth threshold);
  kappa in [0,1] is the curvature knob (kappa=0: linear in g1);
  indirect='count': the indirect term is gamma * (count of treated neighbours)/dbar instead of a fraction
     (interference grows with degree: the "degree-multiplicative" stress test);
  het_b: direct effect b_i = b (1 + het_b * zdeg_i), zdeg = standardised log degree;
  conf_a: baseline a_i = conf_a * zdeg_i (degree-linked baseline, a confounder for degree features);
  sigma*e_i: idiosyncratic noise, frozen into the potential outcomes (same under every assignment).
tau = mean_i [Y_i(1) - Y_i(0)] is exact for the realised graph and noise.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict, replace

import numpy as np

from .graphs import Graph


@dataclass(frozen=True)
class Mech:
    b: float = 1.0
    gamma: float = 1.0
    kappa: float = 0.0
    shape: str = "sat"
    lam: float = 4.0
    theta: float = 0.7
    width: float = 0.08
    w2: float = 0.0
    indirect: str = "frac"
    het_b: float = 0.0
    conf_a: float = 0.0
    sigma: float = 0.0
    b_sd: float = 0.0      # iid heterogeneity of the direct effect
    g_sd: float = 0.0      # iid heterogeneity of the indirect strength
    mirror: bool = False   # curvature at high g instead of low g: s(g) -> 1 - s(1 - g) (keeps s(0)=0, s(1)=1)
    comm_het: float = 0.0  # community heterogeneity (needs G.blocks): direct effect b(1 + comm_het u_c), curvature kappa(1 - comm_het u_c), u_c = +-1 per block

    def tag(self):
        return asdict(self)


def shape_map(g, m: Mech):
    if m.mirror:
        return 1.0 - shape_map(1.0 - g, replace(m, mirror=False))
    if m.shape == "sat":
        lam = m.lam
        return (1 - np.exp(-lam * g)) / (1 - np.exp(-lam))
    if m.shape == "sig":
        f = lambda x: 1 / (1 + np.exp(-(x - m.theta) / m.width))
        return (f(g) - f(0.0)) / (f(1.0) - f(0.0))
    raise ValueError(m.shape)


class Outcome:
    """Frozen potential-outcome model on a graph (draws the noise once)."""

    def __init__(self, G: Graph, m: Mech, rng):
        self.G, self.m = G, m
        d = G.deg
        ld = np.log(d)
        self.zdeg = (ld - ld.mean()) / (ld.std() + 1e-12)
        self.a = m.conf_a * self.zdeg
        self.bi = m.b * (1 + m.het_b * self.zdeg)
        self.noise = m.sigma * rng.standard_normal(G.n)
        self.gi = np.full(G.n, m.gamma)
        if m.b_sd > 0:
            self.bi = self.bi * (1 + m.b_sd * rng.standard_normal(G.n))
        if m.g_sd > 0:
            self.gi = m.gamma * (1 + m.g_sd * rng.standard_normal(G.n))
        self.kap = np.full(G.n, m.kappa)
        if m.comm_het > 0:
            assert G.blocks is not None, "comm_het needs planted blocks"
            u = rng.choice([-1.0, 1.0], size=int(G.blocks.max()) + 1)[G.blocks]      # drawn after the noise: other mechanisms' streams are unchanged
            self.bi = self.bi * (1 + m.comm_het * u)
            self.kap = np.clip(m.kappa * (1 - m.comm_het * u), 0.0, 1.0)
        self.dbar = d.mean()
        self.tau = float(self.y(np.ones(G.n)).mean() - self.y(np.zeros(G.n)).mean())
        # non-vanishing scale for normalisation: |direct| + |indirect| (+2-hop)
        self.scale = float(np.abs(self.bi).mean() + abs(m.gamma) * (1 + abs(m.w2)))

    def y(self, z: np.ndarray) -> np.ndarray:
        G, m = self.G, self.m
        g1 = G.W @ z
        if m.indirect == "count":
            ind = (G.A @ z) / self.dbar
        else:
            ind = (1 - self.kap) * g1 + self.kap * shape_map(g1, m) if m.kappa > 0 else g1
        out = self.a + self.bi * z + self.gi * ind + self.noise
        if m.w2 != 0:
            out = out + self.gi * m.w2 * (G.W2op @ z)
        return out
