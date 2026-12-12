"""Samplers: each returns Y (n,), ZL (n,d), ZU (N,d) and the true target for a setting.

Real-data settings treat the pool (all records of a ppi-python example dataset) as the population: the n labelled and
N unlabelled units are drawn i.i.d. WITH replacement from the pool, independently; the truth is the pool mean of Y.
Column 0 of Z is the predictor output f; further columns are side features X.
"""
import numpy as np

DATA = "/work/data"
_cache = {}


def _load(name):
    if name not in _cache:
        _cache[name] = dict(np.load(f"{DATA}/{name}.npz"))
    return _cache[name]


def logit(p, eps=1e-3):
    p = np.clip(p, eps, 1 - eps)
    return np.log(p / (1 - p))


CLASSIF = ("galaxies", "forest", "alphafold", "census_healthcare")
WITH_X = ("census_income", "census_healthcare", "census_education")


class PoolSampler:
    """Population = pool; labelled and unlabelled drawn i.i.d. with replacement from it."""

    def __init__(self, name, variant="raw"):
        d = _load(name)
        self.Y = d["Y"].astype(float)
        f = d["Yhat"].astype(float)
        if variant == "logit":
            f = logit(f)
        self.Z = f[:, None]
        if name in WITH_X:
            X = d["X"].astype(float)
            X = (X - X.mean(0)) / (X.std(0) + 1e-12)
            self.Z = np.column_stack([f, X])
        self.truth = float(self.Y.mean())
        self.binary = name in CLASSIF or name == "plankton"
        self.has_X = name in WITH_X
        self.M = len(self.Y)

    def __call__(self, rng, n, N):
        iL = rng.integers(self.M, size=n)
        iU = rng.integers(self.M, size=N)
        return self.Y[iL], self.Z[iL], self.Z[iU]


class PoolRestSampler(PoolSampler):
    """ppi-python tutorial protocol: n labelled units drawn WITHOUT replacement from the pool, all remaining
    pool units are the unlabelled set (so N = M - n); truth = pool mean of Y."""

    def __call__(self, rng, n, N):
        perm = rng.permutation(self.M)
        iL, iU = perm[:n], perm[n:]
        return self.Y[iL], self.Z[iL], self.Z[iU]


class PlanktonSampler:
    """Labelled from the 2013 pool, unlabelled from 2014 (shift=True) or from the 2013 pool (shift=False).
    Truth: mean of Y over the unlabelled population (2014 labels resp. 2013 labels)."""

    def __init__(self, shift):
        d = _load("plankton")
        self.YL, self.fL = d["Y"].astype(float), d["Yhat"].astype(float)
        if shift:
            self.YU, self.fU = d["Y_unlabeled"].astype(float), d["Yhat_unlabeled"].astype(float)
        else:
            self.YU, self.fU = self.YL, self.fL
        self.truth = float(self.YU.mean())
        self.binary, self.has_X = True, False

    def __call__(self, rng, n, N):
        iL = rng.integers(len(self.YL), size=n)
        iU = rng.integers(len(self.YU), size=N)
        return self.YL[iL], self.fL[iL, None], self.fU[iU, None]


# ------------------------------------------------------------------------------------------------ synthetic
class SynNonlinear:
    """f = z ~ N(0,1);  Y = z + gamma (z^2-1) + sigma eps.  E[Y]=0.  Linear calibration only if gamma=0."""

    def __init__(self, gamma, sigma=1.0):
        self.g, self.s = gamma, sigma
        self.truth, self.binary, self.has_X = 0.0, False, False

    def draw(self, rng, m):
        z = rng.normal(size=m)
        return z, z + self.g * (z ** 2 - 1) + self.s * rng.normal(size=m)

    def __call__(self, rng, n, N):
        zL, Y = self.draw(rng, n)
        zU = rng.normal(size=N)
        return Y, zL[:, None], zU[:, None]


class SynExtraFeature:
    """f = z, side feature x ~ N(0,1) independent;  Y = z + a x + b (x^2-1) + sigma eps; E[Y]=0."""

    def __init__(self, a, b, sigma=1.0):
        self.a, self.b, self.s = a, b, sigma
        self.truth, self.binary, self.has_X = 0.0, False, True

    def __call__(self, rng, n, N):
        z = rng.normal(size=n + N)
        x = rng.normal(size=n + N)
        Y = (z + self.a * x + self.b * (x ** 2 - 1) + self.s * rng.normal(size=n + N))[:n]
        Z = np.column_stack([z, x])
        return Y, Z[:n], Z[n:]


class SynBinaryPredictor:
    """f in {0,1}, P(f=1)=0.3; P(Y=1|f=1)=0.8, P(Y=1|f=0)=0.1  (calibrated hard labels)."""

    def __init__(self, p1=0.8, p0=0.1, q=0.3):
        self.p1, self.p0, self.q = p1, p0, q
        self.truth = q * p1 + (1 - q) * p0
        self.binary, self.has_X = True, False

    def __call__(self, rng, n, N):
        f = (rng.random(n + N) < self.q).astype(float)
        Y = (rng.random(n + N) < np.where(f == 1, self.p1, self.p0)).astype(float)[:n]
        return Y, f[:n, None], f[n:, None]


class SynShift:
    """Covariate shift: labelled z ~ N(0,1), unlabelled z ~ N(mu,1); Y|z the same, Y = z + gamma (z^2-1) + eps.
    Truth = E_unlabelled[Y] = mu + gamma mu^2.   (Label-agnostic: Y|f unchanged.)"""

    def __init__(self, mu, gamma, sigma=1.0):
        self.mu, self.g, self.s = mu, gamma, sigma
        self.truth = mu + gamma * mu ** 2
        self.binary, self.has_X = False, False

    def __call__(self, rng, n, N):
        zL = rng.normal(size=n)
        Y = zL + self.g * (zL ** 2 - 1) + self.s * rng.normal(size=n)
        zU = rng.normal(size=N) + self.mu
        return Y, zL[:, None], zU[:, None]


def make(setting):
    """setting: tuple (family, *params)"""
    fam = setting[0]
    if fam == "pool":
        return PoolSampler(setting[1], setting[2])
    if fam == "poolrest":
        return PoolRestSampler(setting[1], setting[2])
    if fam == "plankton":
        return PlanktonSampler(shift=setting[1] == "shift")
    if fam == "nonlin":
        return SynNonlinear(setting[1])
    if fam == "extra":
        return SynExtraFeature(setting[1], setting[2])
    if fam == "binpred":
        return SynBinaryPredictor()
    if fam == "covshift":
        return SynShift(setting[1], setting[2])
    raise ValueError(setting)
