"""Data-generating process: Bernoulli assignment, exposures on the graph, interference mechanisms, and the GATE truth.

Every mechanism has mean function mu_i(z) and the GATE is the average over units of mu_i(all treated) - mu_i(all control).
Endpoints are fixed across the shapes (log-saturating, S-shaped), so the truth does not depend on the shape; the shapes
differ only in how far a linear fit extrapolates from the observed exposure to the endpoints.
"""

import numpy as np

MECHANISMS = ("linear", "saturating", "sigmoid", "interaction", "two_hop", "equilibrium")


class Network:
    """A graph with its walk matrix and the powers used for exposures."""

    def __init__(self, A, W):
        self.A = A
        self.W = W  # row-normalized walk matrix D^{-1} A
        self.n = A.shape[0]
        self.log_deg = np.log(np.asarray(A.sum(axis=1)).ravel())

    def exposures(self, z):
        """Fractions treated among neighbours (e1), among 2-step (e2) and 3-step (e3) walks."""
        e1 = self.W @ z
        e2 = self.W @ e1
        e3 = self.W @ e2
        return e1, e2, e3

    def neumann(self, rhs, rho, terms=60):
        """Solve (I - rho W) m = rhs by the truncated Neumann series; the error is at most rho^terms."""
        m = rhs.copy()
        t = rhs.copy()
        for _ in range(terms):
            t = rho * (self.W @ t)
            m += t
        return m


SAT_PREFIX = "sat_k"  # saturation family of the curvature sweep (pre-registration rev. 13): mechanism "sat_k<kappa>"


def saturation_shape(kappa, e):
    """Log-saturation of strength kappa, scaled to 0 at e = 0 and 1 at e = 1; kappa = 0 is the linear shape."""
    if kappa == 0:
        return np.asarray(e, dtype=float)
    return np.log1p(kappa * e) / np.log1p(kappa)


def sat_kappa(mech):
    """kappa of a saturation-family mechanism ("sat_k<kappa>"), or None for the other mechanisms."""
    return float(mech[len(SAT_PREFIX):]) if mech.startswith(SAT_PREFIX) else None


def exposure_shape(mech, e):
    """Known shape of the nonlinear exposure response, scaled to 0 at e = 0 and 1 at e = 1."""
    if mech == "saturating":
        return saturation_shape(4.0, e)
    if sat_kappa(mech) is not None:
        return saturation_shape(sat_kappa(mech), e)
    if mech == "sigmoid":
        k = 10.0
        s = lambda x: 1.0 / (1.0 + np.exp(-k * (x - 0.5)))
        return (s(e) - s(0.0)) / (s(1.0) - s(0.0))
    raise ValueError(mech)


def _mean_fn(z, e1, e2, mech, gamma, tau):
    if mech == "linear":
        return tau * z + gamma * e1
    if mech in ("saturating", "sigmoid") or sat_kappa(mech) is not None:
        return tau * z + gamma * exposure_shape(mech, e1)
    if mech == "interaction":
        return tau * z + gamma * e1 + gamma * z * e1
    if mech == "two_hop":
        return tau * z + gamma * e1 + gamma * e2
    raise ValueError(mech)


def potential_mean(net, z, mech, gamma, tau):
    """Noise-free mean of Y under assignment z (a 0/1 vector).

    For the equilibrium mechanism the feedback is rho = gamma / 2 and the mean solves (I - rho W) m = tau z.
    """
    if mech == "equilibrium":
        return net.neumann(tau * z, gamma / 2)
    e1, e2, _ = net.exposures(z)
    return _mean_fn(z, e1, e2, mech, gamma, tau)


def gate_truth(net, mech, gamma, tau):
    """GATE = mean over units of E Y_i(all treated) - E Y_i(all control), from the mean function."""
    ones = np.ones(net.n)
    zeros = np.zeros(net.n)
    return float(np.mean(potential_mean(net, ones, mech, gamma, tau)
                         - potential_mean(net, zeros, mech, gamma, tau)))


def draw(net, mech, p, gamma, tau, sigma, rng, clusters=None):
    """One experiment: Bernoulli(p) assignment, outcomes with iid (or propagated) noise.

    With `clusters` the assignment is graph cluster randomization: each cluster is treated with probability p.
    """
    if clusters is None:
        z = rng.binomial(1, p, net.n).astype(float)
    else:
        z = rng.binomial(1, p, int(clusters.max()) + 1)[clusters].astype(float)
    eps = rng.normal(0.0, sigma, net.n)
    if mech == "equilibrium":
        y = net.neumann(tau * z + eps, gamma / 2)
    else:
        e1, e2, _ = net.exposures(z)
        y = _mean_fn(z, e1, e2, mech, gamma, tau) + eps
    return z, y
