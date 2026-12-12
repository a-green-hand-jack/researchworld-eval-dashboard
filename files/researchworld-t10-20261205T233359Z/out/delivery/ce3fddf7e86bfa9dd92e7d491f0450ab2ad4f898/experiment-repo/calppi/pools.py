"""Sources of (L, U) draws with known truth: real pools (disjoint resampling), shifted pools, synthetic generators."""
import os
import numpy as np
from scipy import stats, optimize
from .paths import DATA_ROOT
from .data import pool as ppi_pool, load_ppi

QS = np.array([0.1, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.7, 0.75, 0.8, 0.9])  # 0.25/0.5/0.75 are the pre-specified primary levels
CACHE = os.environ.get("CALPPI_CACHE", os.path.join(DATA_ROOT, "pools"))


class PoolSource:
    """Real data: L and U drawn without replacement and disjoint from a pool; truth = pool value (finite population)."""
    kind = "pool"

    def __init__(self, name, Y, f):
        self.name, self.Y, self.f = name, np.asarray(Y, float), np.asarray(f, float)
        self.M = len(Y)

    def draw(self, rng, n, N):
        assert n + N <= self.M, (self.name, n, N, self.M)
        p = rng.choice(self.M, n + N, replace=False)
        return self.f[p[:n]], self.Y[p[:n]], self.f[p[n:]]

    def truth_mean(self):
        return float(self.Y.mean())

    def truth_q(self, qs):
        return np.array([np.quantile(self.Y, q, method="inverted_cdf") for q in qs])

    def atom_mass(self, qs):
        """pool mass at the pool q-quantile (ties)"""
        return np.array([np.mean(self.Y == t) for t in self.truth_q(qs)])

    def q_valid(self, qs, tol=0.01):
        """q is usable for test inversion when the pool quantile is not on an atom of mass > tol (the CDF value at the
        truth is then within tol of q, below the sampling error of the CDF estimate at the n used)."""
        return self.atom_mass(qs) <= tol

    def frac(self, n, N):
        return (n + N) / self.M


class ShiftSource(PoolSource):
    """L from pool A (labels, scores); U scores from pool B; truth = mean of B's labels (plankton 2013 -> 2014)."""
    kind = "shift"

    def __init__(self, name, YA, fA, YB, fB):
        super().__init__(name, YA, fA)
        self.YB, self.fB = np.asarray(YB, float), np.asarray(fB, float)

    def draw(self, rng, n, N):
        i = rng.choice(self.M, n, replace=False)
        j = rng.choice(len(self.fB), N, replace=False)
        return self.f[i], self.Y[i], self.fB[j]

    def truth_mean(self):
        return float(self.YB.mean())

    def frac(self, n, N):
        return max(n / self.M, N / len(self.fB))


# ---------------------------------------------------------------- synthetic with exact truth
_GH_X, _GH_W = np.polynomial.hermite_e.hermegauss(120)
_GH_W = _GH_W / _GH_W.sum()


class SynthSource:
    """f ~ N(0,1);  Y | f = m(f) + s(f) eps, eps ~ N(0,1) or standardised t5.  Fresh iid draws; truth by quadrature."""
    kind = "synth"

    def __init__(self, name, m="lin", s="const", noise=1.0, eps="normal"):
        self.name = name
        self.mname, self.sname, self.noise, self.eps = m, s, noise, eps
        self.M = np.inf

    def mfun(self, f):
        return {"lin": f, "tanh": 2.0 * np.tanh(1.5 * f), "sq": f ** 2 - 1.0, "step": 1.5 * (f > 0.3) + 0.2 * f}[self.mname]

    def sfun(self, f):
        return self.noise * {"const": np.ones_like(f), "het": np.exp(0.6 * f), "het2": 0.4 + 0.8 * np.abs(f)}[self.sname]

    def _cdf_cond(self, t, f):
        if self.eps == "normal":
            return stats.norm.cdf((t - self.mfun(f)) / self.sfun(f))
        v = 5.0
        return stats.t.cdf((t - self.mfun(f)) / self.sfun(f) * np.sqrt(v / (v - 2)), v)

    def draw(self, rng, n, N):
        f = rng.standard_normal(n + N)
        if self.eps == "normal":
            e = rng.standard_normal(n)
        else:
            e = rng.standard_t(5, n) / np.sqrt(5 / 3)
        Y = self.mfun(f[:n]) + self.sfun(f[:n]) * e
        return f[:n], Y, f[n:]

    def F(self, t):
        return float(np.sum(_GH_W * self._cdf_cond(t, _GH_X)))

    def truth_mean(self):
        return float(np.sum(_GH_W * self.mfun(_GH_X)))

    def truth_q(self, qs):
        lo, hi = -60.0, 60.0
        return np.array([optimize.brentq(lambda t: self.F(t) - q, lo, hi, xtol=1e-10) for q in qs])

    def q_valid(self, qs, tol=0.01):
        return np.ones(len(qs), bool)

    def atom_mass(self, qs):
        return np.zeros(len(qs))

    def frac(self, n, N):
        return 0.0

    def moments(self, t=None):
        """Exact r2, eta2 for the mean (t=None) or for psi=1{Y<=t}; and cdf-version r_t2 of 1{Y<=t} on 1{f<=t}."""
        x, w = _GH_X, _GH_W
        if t is None:
            m = self.mfun(x); s2 = self.sfun(x) ** 2
            Em = np.sum(w * m); Vm = np.sum(w * (m - Em) ** 2)
            Vy = Vm + np.sum(w * s2)
            cov = np.sum(w * (m - Em) * x)
            return dict(r2=cov ** 2 / (Vy * 1.0), eta2=Vm / Vy)
        g = self._cdf_cond(t, x)
        Fv = np.sum(w * g)
        Vpsi = Fv * (1 - Fv)
        eta2 = np.sum(w * (g - Fv) ** 2) / Vpsi
        b = (x <= t).astype(float); Pb = np.sum(w * b)
        cov = np.sum(w * g * b) - Fv * Pb
        r2 = cov ** 2 / (Vpsi * Pb * (1 - Pb))
        return dict(r2=r2, eta2=eta2, F=Fv, Pb=Pb)


# ---------------------------------------------------------------- real pools with a frozen predictor
def _cached(name, builder):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, name + ".npz")
    if not os.path.exists(p):
        Y, f = builder()
        np.savez_compressed(p, Y=Y, f=f)
    d = np.load(p)
    return d["Y"], d["f"]


def _california():
    from sklearn.datasets import fetch_california_housing
    from sklearn.ensemble import HistGradientBoostingRegressor
    d = fetch_california_housing(data_home=os.environ.get("CALPPI_SK", os.path.join(DATA_ROOT, "sk")))
    rng = np.random.default_rng(12345)
    p = rng.permutation(len(d.target)); ntr = 5000
    tr, te = p[:ntr], p[ntr:]
    mdl = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.1, random_state=0).fit(d.data[tr], d.target[tr])
    return d.target[te], mdl.predict(d.data[te])


def _acs_income():
    from folktables import ACSDataSource, ACSIncome
    from sklearn.ensemble import HistGradientBoostingRegressor
    root = os.environ.get("CALPPI_ACS", os.path.join(DATA_ROOT, "acs"))
    df = ACSDataSource(survey_year="2019", horizon="1-Year", survey="person", root_dir=root).get_data(states=["CA"], download=True)
    df = ACSIncome._preprocess(df)
    feats = [c if c != "RELP" else "RELSHIPP" for c in ACSIncome.features]
    X = df[feats].to_numpy(float); Y = df["PINCP"].to_numpy(float)
    rng = np.random.default_rng(54321)
    p = rng.permutation(len(Y)); ntr = 20000
    tr, te = p[:ntr], p[ntr:]
    mdl = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.1, random_state=0).fit(X[tr], Y[tr])
    return Y[te], mdl.predict(X[te])


SYNTH = {
    "synth_lin": dict(m="lin", s="const", noise=1.0),
    "synth_lin_het": dict(m="lin", s="het", noise=0.8),
    "synth_tanh": dict(m="tanh", s="const", noise=0.7),
    "synth_sq": dict(m="sq", s="const", noise=0.7),
    "synth_step_t5": dict(m="step", s="const", noise=0.6, eps="t5"),
    "synth_lin_het2": dict(m="lin", s="het2", noise=1.0),
}


def get_source(name):
    if name in SYNTH:
        return SynthSource(name, **SYNTH[name])
    if name.startswith("synthq"):  # synthq_<nonlin>_<noise>: quality sweep for the tanh family
        _, kind, noise = name.split("_")
        return SynthSource(name, m=kind, s="const", noise=float(noise))
    if name == "california_housing":
        return PoolSource(name, *_cached(name, _california))
    if name == "acs_income":
        return PoolSource(name, *_cached(name, _acs_income))
    if name == "plankton_shift":
        d = load_ppi("plankton")
        return ShiftSource(name, d["Y"], d["Yhat"], d["Y_unlabeled"], d["Yhat_unlabeled"])
    if name == "plankton_noshift":  # same-year control: 2013 labelled pool only
        return PoolSource(name, *ppi_pool("plankton"))
    return PoolSource(name, *ppi_pool(name))
