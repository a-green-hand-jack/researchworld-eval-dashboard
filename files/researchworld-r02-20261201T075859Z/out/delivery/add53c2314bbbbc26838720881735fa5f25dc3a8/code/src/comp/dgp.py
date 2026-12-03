"""Synthetic compositional data with known conditional law P(y|x) (oracle available).

Noise families: dir (Dirichlet), ln (logistic-normal, isotropic in ILR), lt (logistic-t, nu=3),
lmix (80/20 logistic-normal contamination mixture), mult (multinomial proportions, exact zeros).
"""
from dataclasses import dataclass
import numpy as np
from scipy.special import gammaln, softmax, logsumexp
from . import geometry as G

REGIMES = {  # kappa: spread of mean logits; phi0: Dirichlet precision; sig0: logistic-normal scale
    "interior": dict(kappa=0.3, phi0=60.0, sig0=0.25),
    "moderate": dict(kappa=1.0, phi0=15.0, sig0=0.6),
    "boundary": dict(kappa=2.0, phi0=4.0, sig0=1.2),
}


@dataclass
class Cell:
    family: str = "ln"
    D: int = 3
    regime: str = "moderate"
    het: float = 0.0       # heteroscedasticity strength (log-scale slope in x1)
    p: int = 3             # covariate dimension
    nmult: int = 50        # multinomial draws for 'mult'
    seed: int = 0          # seed of the fixed mean function


class DGP:
    def __init__(self, cell: Cell):
        self.c = cell
        r = np.random.default_rng(10_000 + 97 * cell.D + cell.seed)
        D, p = cell.D, cell.p
        self.W = r.normal(size=(D, p)) / np.sqrt(p)
        self.W2 = r.normal(size=(D, p)) / np.sqrt(p)
        self.b = r.normal(size=D) * 0.3
        self.par = REGIMES[cell.regime]
        self.nu = 3.0
        self.mix_w, self.mix_scale, self.mix_shift = 0.2, 3.0, 1.0

    # ---- mean and scale functions -------------------------------------------------
    def mean(self, x):
        k = self.par["kappa"]
        logits = k * (x @ self.W.T + 0.5 * np.sin(np.pi * (x @ self.W2.T)) + self.b)
        return softmax(logits, axis=-1)

    def scale(self, x):
        """multiplicative noise-scale factor s(x) (1 when homoscedastic); noise gets larger with s."""
        return np.exp(self.c.het * x[:, 0])

    def sig(self, x):
        return self.par["sig0"] * self.scale(x)

    def phi(self, x):
        return self.par["phi0"] / self.scale(x)

    def sample_x(self, n, rng):
        return rng.uniform(-1, 1, size=(n, self.c.p))

    # ---- sampling -----------------------------------------------------------------
    def sample_y(self, x, rng):
        """one y per row of x."""
        fam, D = self.c.family, self.c.D
        m = self.mean(x)
        n = x.shape[0]
        if fam == "dir":
            a = self.phi(x)[:, None] * m
            g = rng.gamma(a)
            g = np.maximum(g, 1e-300)
            return G.closure(g)
        zc = G.ilr(m)
        s = self.sig(x)[:, None]
        e = rng.normal(size=(n, D - 1))
        if fam == "ln":
            return G.ilr_inv(zc + s * e)
        if fam == "lt":
            w = rng.chisquare(self.nu, size=(n, 1)) / self.nu
            return G.ilr_inv(zc + s * e / np.sqrt(w) / np.sqrt(self.nu / (self.nu - 2)))
        if fam == "lmix":
            u = rng.uniform(size=(n, 1)) < self.mix_w
            sh = self.mix_shift * rng.choice([-1, 1], size=(n, 1)) * np.ones((1, D - 1))
            return G.ilr_inv(zc + np.where(u, self.mix_scale * s * e + sh * s, s * e))
        if fam == "mult":
            N = self.c.nmult
            return np.stack([rng.multinomial(N, mi) for mi in m]) / N
        raise ValueError(fam)

    def sample_y_many(self, x1, M, rng):
        """M iid draws from P(.|x1) for a single covariate vector x1 (shape (p,))."""
        return self.sample_y(np.repeat(x1[None], M, 0), rng)

    # ---- oracle log density w.r.t. Aitchison measure dz and Lebesgue dy ------------
    def has_density(self):
        return self.c.family in ("dir", "ln", "lt", "lmix")

    def logf_A(self, x, y):
        """log density of P(.|x) w.r.t. dz at y (rows aligned with x)."""
        fam, D = self.c.family, self.c.D
        if fam == "dir":
            a = self.phi(x)[:, None] * self.mean(x)
            logf_L = gammaln(a.sum(-1)) - gammaln(a).sum(-1) + ((a - 1) * np.log(y)).sum(-1)
            return G.logdens_A_from_L(logf_L, y)
        # dir density above is w.r.t. Lebesgue on first D-1 coords (standard Dirichlet density)
        d = D - 1
        z = G.ilr(y)
        zc = G.ilr(self.mean(x))
        s = self.sig(x)
        r = (z - zc) / s[:, None]
        q = (r ** 2).sum(-1)
        if fam == "ln":
            return -0.5 * q - d * np.log(s) - 0.5 * d * np.log(2 * np.pi)
        if fam == "lt":
            nu = self.nu
            sc = np.sqrt((nu - 2) / nu)  # unit-variance scaling
            q2 = q / sc ** 2
            lc = gammaln((nu + d) / 2) - gammaln(nu / 2) - 0.5 * d * np.log(nu * np.pi)
            return lc - 0.5 * (nu + d) * np.log1p(q2 / nu) - d * np.log(s * sc)
        if fam == "lmix":
            lN = lambda zz, ss, sh: (-0.5 * (((z - zc - sh) / ss[:, None]) ** 2).sum(-1)
                                     - d * np.log(ss) - 0.5 * d * np.log(2 * np.pi))
            w = self.mix_w
            # contaminated part: centre zc + sh*s with sh = +-mix_shift (all coords), scale mix_scale*s
            comp2 = np.logaddexp(lN(z, self.mix_scale * s, self.mix_shift * s[:, None] * np.ones(d)),
                                 lN(z, self.mix_scale * s, -self.mix_shift * s[:, None] * np.ones(d)))
            comp2 = comp2 - np.log(2)
            return np.logaddexp(np.log(1 - w) + lN(z, s, 0.0), np.log(w) + comp2)
        raise ValueError(fam)

    def logf_L(self, x, y):
        if self.c.family == "dir":
            a = self.phi(x)[:, None] * self.mean(x)
            return gammaln(a.sum(-1)) - gammaln(a).sum(-1) + ((a - 1) * np.log(y)).sum(-1)
        return G.logdens_L_from_A(self.logf_A(x, y), y)
