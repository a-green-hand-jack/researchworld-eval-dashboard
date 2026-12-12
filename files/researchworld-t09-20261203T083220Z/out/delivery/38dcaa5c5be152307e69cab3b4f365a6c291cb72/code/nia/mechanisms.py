"""Synthetic outcome mechanisms (potential-outcome models) on a graph.

Y_i(Z) = signal_i(Z) + noise_i, noise ~ N(0, sigma^2) (network-correlated if `noise_rho`>0).
GATE = mean_i [signal_i(1) - signal_i(0)] (baseline a_i and noise cancel).

Exposure features (vectorised over a batch of assignments Z, shape n x R):
  rho1 = W Z  (fraction of treated neighbours),  K = A Z (count),  rho2 = W W Z (2-step walk).
"""
import numpy as np
import scipy.sparse as sp

ONE_HOP = {"lim1", "count", "pow2", "pow05", "sigm", "synergy"}
MECHS = ["lim1", "count", "pow2", "pow05", "sigm", "synergy", "twohop", "equil"]


def shape(name, rho):
    """Normalised response shapes s with s(0)=0, s(1)=1 (so spillover GATE share equals gamma)."""
    if name == "lim1":
        return rho
    if name == "pow2":
        return rho ** 2
    if name == "pow05":
        return np.sqrt(rho)
    if name == "sigm":  # threshold-like logistic at 0.5 with width 0.08, renormalised
        f = lambda r: 1.0 / (1.0 + np.exp(-(r - 0.5) / 0.08))
        return (f(rho) - f(0.0)) / (f(1.0) - f(0.0))
    raise ValueError(name)


class World:
    def __init__(self, A, mech, tau=1.0, gamma=1.0, delta=1.0, equil=0.5, sigma=1.0, sd_base=0.5,
                 noise_rho=0.0, base_deg=0.5, seed=0):
        self.A = sp.csr_matrix(A)
        self.n = A.shape[0]
        self.deg = np.asarray(self.A.sum(1)).ravel()
        self.W = sp.diags(1.0 / self.deg) @ self.A
        self.W = sp.csr_matrix(self.W)
        self.mech, self.tau, self.gamma, self.delta, self.equil = mech, tau, gamma, delta, equil
        self.sigma, self.noise_rho = sigma, noise_rho
        rng = np.random.default_rng(seed)
        ld = np.log(self.deg)
        # baseline: degree-correlated + idiosyncratic, fixed within a world
        self.a = sd_base * (base_deg * (ld - ld.mean()) / (ld.std() + 1e-12) + rng.standard_normal(self.n))
        self.dbar = self.deg.mean()
        self._noise_scale = 1.0
        if noise_rho > 0:  # calibrate so marginal noise sd equals sigma
            self._noise_scale = 1.0
            self._noise_scale = sigma / self.noise(50, np.random.default_rng(12345)).std()

    # ---- features -------------------------------------------------
    def feats(self, Z):
        rho1 = self.W @ Z
        return rho1, self.A @ Z, self.W @ rho1

    # ---- noiseless signal -----------------------------------------
    def signal(self, Z):
        if self.mech == "equil":  # Y = a + tau Z + equil W Y + eps, signal part
            return self._solve(self.a[:, None] + self.tau * Z)
        rho1, K, rho2 = self.feats(Z)
        return self.signal_from(Z, rho1, K, rho2, self.a[:, None])

    def signal_from(self, Z, rho1, K, rho2, a):
        """Signal as a function of (own treatment, 1-hop mean/count, 2-hop mean); `a` is the baseline."""
        m, t, g = self.mech, self.tau, self.gamma
        if m in ("lim1", "pow2", "pow05", "sigm"):
            return a + t * Z + g * shape(m, rho1)
        if m == "count":
            return a + t * Z + g * K / self.dbar
        if m == "synergy":
            return a + t * Z + g * rho1 + self.delta * Z * rho1
        if m == "twohop":
            return a + t * Z + g * (0.5 * rho1 + 0.5 * rho2)
        raise ValueError(m)

    def _solve(self, B, tol=1e-9, maxit=400):
        """(I - equil W)^{-1} B by Neumann series."""
        out = B.copy()
        term = B
        for _ in range(maxit):
            term = self.equil * (self.W @ term)
            out = out + term
            if np.abs(term).max() < tol:
                break
        return out

    def gate(self):
        one = np.ones((self.n, 1))
        return float((self.signal(one) - self.signal(0 * one)).mean())

    def noise(self, R, rng):
        e = self.sigma * rng.standard_normal((self.n, R))
        if self.noise_rho > 0:  # smooth along the graph: e <- (I - rho W)^{-1} e, rescaled to variance sigma^2
            out, term = e.copy(), e
            for _ in range(60):
                term = self.noise_rho * (self.W @ term)
                out = out + term
            return out * self._noise_scale
        if self.mech == "equil":
            return self._solve(e)
        return e

    def outcome(self, Z, rng):
        return self.signal(Z) + self.noise(Z.shape[1], rng)
