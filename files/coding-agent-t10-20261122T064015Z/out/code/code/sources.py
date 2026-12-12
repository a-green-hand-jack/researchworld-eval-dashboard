"""Data-generating 'sources'. Each source exposes theta (true mean of Y), sample(rng, n, N) -> (Y, fL, fU) and
m_oracle (a calibration function fixed in advance, used only by the 'oracle' reference method).

Real-data sources treat the empirical distribution of the (Y, Yhat) records as the data-generating distribution:
n labeled and N unlabeled records are drawn i.i.d. (with replacement) from it, theta is the full-dataset mean of Y.
"""
import numpy as np
from scipy import integrate
from scipy.special import expit, logit
from sklearn.isotonic import IsotonicRegression

DATA = "/work/data"
PPI_SETS = ["galaxies", "forest", "alphafold", "gene_expression", "census_income", "census_healthcare", "census_education"]


class EmpiricalSource:
    def __init__(self, Y, f, name):
        self.name = name
        self.Y, self.f = np.asarray(Y, float), np.asarray(f, float)
        self.P = len(self.Y)
        self.theta = float(self.Y.mean())
        ir = IsotonicRegression(increasing="auto", out_of_bounds="clip").fit(self.f, self.Y)
        self.m_oracle = ir.predict
        self.var_y = float(self.Y.var())
        self.rho2 = float(np.corrcoef(self.Y, self.f)[0, 1] ** 2)
        self.eta2 = float(np.var(self.m_oracle(self.f)) / self.var_y)   # population correlation ratio (monotone fit)

    def sample(self, rng, n, N):
        iL, iU = rng.integers(self.P, size=n), rng.integers(self.P, size=N)
        return self.Y[iL], self.f[iL], self.f[iU]


def distort(f, kind):
    """Monotone distortions of a real predictor: emulate an uncalibrated (but rank-preserving) predictor."""
    if kind == "oc3":      # probabilities made over-confident: sigma(3 * logit f)
        return expit(3.0 * logit(np.clip(f, 1e-6, 1 - 1e-6)))
    if kind == "uc3":      # under-confident: sigma(logit f / 3)
        return expit(logit(np.clip(f, 1e-6, 1 - 1e-6)) / 3.0)
    if kind == "exp":      # convex distortion for real-valued predictors: exp(0.8 z)
        z = (f - f.mean()) / f.std()
        return np.exp(0.8 * z)
    raise ValueError(kind)


def load_ppi(name):
    d = np.load(f"{DATA}/{name}.npz")
    return np.asarray(d["Y"], float), np.asarray(d["Yhat"], float)


class SynthBinary:
    """f ~ Beta(0.5, 1); Y | f ~ Bernoulli(sigmoid(b * logit f)).  b=1: calibrated (m(f)=f is linear)."""
    def __init__(self, b, name=None):
        self.b, self.name = b, name or f"synB_b{b}"
        self.m_oracle = lambda f: expit(self.b * logit(np.clip(f, 1e-12, 1 - 1e-12)))
        from scipy.stats import beta
        pdf = beta(0.5, 1.0).pdf
        eg = lambda g: integrate.quad(lambda x: g(x) * pdf(x), 0, 1, limit=200)[0]
        m = lambda x: expit(self.b * logit(np.clip(x, 1e-12, 1 - 1e-12)))
        self.theta = eg(m)
        Ef, Ef2 = eg(lambda x: x), eg(lambda x: x * x)
        Emf, Em2 = eg(lambda x: m(x) * x), eg(lambda x: m(x) ** 2)
        self.var_y = self.theta * (1 - self.theta)
        self.rho2 = (Emf - self.theta * Ef) ** 2 / ((Ef2 - Ef ** 2) * self.var_y)
        self.eta2 = (Em2 - self.theta ** 2) / self.var_y

    def sample(self, rng, n, N):
        f = rng.beta(0.5, 1.0, size=n + N)
        Y = (rng.random(n) < self.m_oracle(f[:n])).astype(float)
        return Y, f[:n], f[n:]


class SynthGauss:
    """f = z ~ N(0,1); Y = a z + c (z^2-1)/sqrt2 + sigma eps.  c=0: linear; c>0: non-monotone (U-shaped) calibration."""
    def __init__(self, c, a=1.0, sigma=1.0, name=None):
        self.a, self.c, self.sigma, self.name = a, c, sigma, name or f"synG_c{c}"
        self.theta = 0.0
        self.var_y = a * a + c * c + sigma * sigma
        self.rho2 = a * a / self.var_y
        self.eta2 = (a * a + c * c) / self.var_y
        self.m_oracle = lambda f: self.a * f + self.c * (f * f - 1) / np.sqrt(2)

    def sample(self, rng, n, N):
        z = rng.standard_normal(n + N)
        Y = self.m_oracle(z[:n]) + self.sigma * rng.standard_normal(n)
        return Y, z[:n], z[n:]


DERIVED = ["housing_bal", "housing_reg", "wine_xfer"]


class PlanktonShift(EmpiricalSource):
    """Distribution-shift stress test: labeled data from the 2013 plankton year, unlabeled data from 2014; the target
    is the 2014 mean of Y (known because the dataset carries 2014 labels)."""
    def __init__(self, name="plankton_shift"):
        d = np.load(f"{DATA}/plankton.npz")
        super().__init__(d["Y"], d["Yhat"], name)
        self.YU, self.fU = np.asarray(d["Y_unlabeled"], float), np.asarray(d["Yhat_unlabeled"], float)
        self.theta = float(self.YU.mean())

    def sample(self, rng, n, N):
        iL, iU = rng.integers(self.P, size=n), rng.integers(len(self.fU), size=N)
        return self.Y[iL], self.f[iL], self.fU[iU]


def make_source(name):
    """Source registry. Names: <ppi dataset>, <ppi dataset>@<distortion>, synB_b<b>, synG_c<c>, plus any added later."""
    if name.startswith("synB_b"):
        return SynthBinary(float(name[6:]), name)
    if name.startswith("synG_c"):
        return SynthGauss(float(name[6:]), name=name)
    if "@" in name:
        base, kind = name.split("@")
        Y, f = load_ppi(base)
        return EmpiricalSource(Y, distort(f, kind), name)
    if name == "plankton_shift":
        return PlanktonShift()
    if name == "plankton":          # labeled 2013 year only, as a stand-alone population (binary predictor)
        Y, f = load_ppi("plankton")
        return EmpiricalSource(Y, f, name)
    if name == "ballots":           # the 1027 labeled ballots as a stand-alone population (binary predictor)
        Y, f = load_ppi("ballots")
        return EmpiricalSource(Y, f, name)
    if name in DERIVED:
        d = np.load(f"{DATA}/derived/{name}.npz")
        return EmpiricalSource(d["Y"], d["Yhat"], name)
    if name in PPI_SETS:
        Y, f = load_ppi(name)
        return EmpiricalSource(Y, f, name)
    raise KeyError(name)
