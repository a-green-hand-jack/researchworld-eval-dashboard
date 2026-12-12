"""Calibrators g(f) ~ E[Y | f] fitted on labeled data. Each factory returns an object with fit(f, y) / predict(f)."""
import numpy as np
from numba import njit
from sklearn.isotonic import IsotonicRegression


@njit(cache=True)
def _pav(y, w):
    """Pool-adjacent-violators (increasing); returns fitted values per input point."""
    n = len(y)
    val = np.empty(n)
    wt = np.empty(n)
    cnt = np.empty(n, dtype=np.int64)
    k = 0
    for i in range(n):
        val[k] = y[i]
        wt[k] = w[i]
        cnt[k] = 1
        k += 1
        while k > 1 and val[k - 2] >= val[k - 1]:
            tw = wt[k - 2] + wt[k - 1]
            val[k - 2] = (val[k - 2] * wt[k - 2] + val[k - 1] * wt[k - 1]) / tw
            wt[k - 2] = tw
            cnt[k - 2] += cnt[k - 1]
            k -= 1
    out = np.empty(n)
    j = 0
    for b in range(k):
        for _ in range(cnt[b]):
            out[j] = val[b]
            j += 1
    return out


class FastIsotonic:
    """Same function as sklearn IsotonicRegression(increasing=True, out_of_bounds='clip') (checked in tests/), much faster."""
    name = "isotonic"

    def fit(self, f, y, X=None):
        o = np.argsort(f, kind="stable")
        fs, ys = f[o], y[o]
        # aggregate ties
        newg = np.concatenate([[True], fs[1:] != fs[:-1]])
        gid = np.cumsum(newg) - 1
        ng = gid[-1] + 1
        w = np.bincount(gid, minlength=ng).astype(float)
        ym = np.bincount(gid, weights=ys, minlength=ng) / w
        self.x = fs[newg]
        self.v = _pav(ym, w)
        return self

    def predict(self, f, X=None):
        return np.interp(f, self.x, self.v)


class Linear:
    name = "linear"

    def fit(self, f, y, X=None):
        fc = f - f.mean()
        v = fc @ fc
        self.b = (fc @ (y - y.mean())) / v if v > 1e-300 else 0.0
        self.a = y.mean() - self.b * f.mean()
        return self

    def predict(self, f, X=None):
        return self.a + self.b * f


class IsotonicSK:
    """Reference: sklearn isotonic regression (used only in tests)."""
    name = "isotonic"

    def fit(self, f, y, X=None):
        self.m = IsotonicRegression(increasing=True, out_of_bounds="clip").fit(f, y)
        return self

    def predict(self, f, X=None):
        return self.m.predict(f)


def n_bins_rule(n):
    return int(max(2, min(10, n // 20)))


class Binned:
    """Quantile-binned (post-stratified) calibrator: bin means of y over quantile bins of f."""
    name = "binned"

    def __init__(self, k=None):
        self.k = k

    def fit(self, f, y, X=None):
        k = self.k or n_bins_rule(len(f))
        k = max(1, min(k, len(f) // 2))
        qs = np.quantile(f, np.linspace(0, 1, k + 1)[1:-1])
        self.edges = np.unique(qs)
        b = np.searchsorted(self.edges, f, side="right")
        nb = len(self.edges) + 1
        self.means = np.full(nb, y.mean())
        for j in range(nb):
            m = b == j
            if m.any():
                self.means[j] = y[m].mean()
        return self

    def predict(self, f, X=None):
        return self.means[np.searchsorted(self.edges, f, side="right")]


class Spline:
    """Cubic regression spline in f (truncated-power basis, interior knots at quantiles, least squares); fewer knots for small n."""
    name = "spline"

    def __init__(self, knots=3):
        self.knots = knots

    def _basis(self, f):
        cols = [np.ones_like(f), f, f ** 2, f ** 3] + [np.maximum(f - k, 0.0) ** 3 for k in self.kn]
        return np.column_stack(cols)

    def fit(self, f, y, X=None):
        k = max(0, min(self.knots, len(f) // 15 - 1))
        self.kn = np.unique(np.quantile(f, np.linspace(0, 1, k + 2)[1:-1])) if k else np.empty(0)
        self.sc = max(float(np.ptp(f)), 1e-12)
        self.f0 = f.min()
        self.kn = (self.kn - self.f0) / self.sc
        self.beta = np.linalg.lstsq(self._basis((f - self.f0) / self.sc), y, rcond=None)[0]
        return self

    def predict(self, f, X=None):
        return self._basis(np.clip((f - self.f0) / self.sc, 0.0, 1.0)) @ self.beta


class Auto:
    """Inner-CV choice among linear / binned(3,5,10) / isotonic on the training fold (nested cross-validation)."""
    name = "auto"

    def __init__(self, inner_k=5, seed=0):
        self.inner_k = inner_k
        self.seed = seed

    def fit(self, f, y, X=None):
        n = len(f)
        cands = [Linear, lambda: Binned(3), lambda: Binned(5), lambda: Binned(10), Isotonic]
        if n < 20:
            self.cal = Linear().fit(f, y)
            return self
        rng = np.random.default_rng(self.seed + n)
        folds = rng.permutation(n) % self.inner_k
        losses = np.zeros(len(cands))
        for k in range(self.inner_k):
            tr, te = folds != k, folds == k
            for c, mk in enumerate(cands):
                g = mk().fit(f[tr], y[tr])
                losses[c] += ((y[te] - g.predict(f[te])) ** 2).sum()
        self.choice = int(np.argmin(losses))
        self.cal = cands[self.choice]().fit(f, y)
        return self

    def predict(self, f, X=None):
        return self.cal.predict(f)


class GBM:
    """Gradient-boosted trees on (f, X): fixed hyper-parameters, fit on a capped subsample (ablation only)."""
    name = "gbm"

    def __init__(self, max_fit=20000, seed=0):
        self.max_fit = max_fit
        self.seed = seed

    def _z(self, f, X):
        return np.column_stack([f] + ([X] if X is not None else []))

    def fit(self, f, y, X=None):
        from sklearn.ensemble import HistGradientBoostingRegressor
        z = self._z(f, X)
        if len(y) > self.max_fit:
            i = np.random.default_rng(self.seed).choice(len(y), self.max_fit, replace=False)
            z, y = z[i], y[i]
        self.m = HistGradientBoostingRegressor(max_iter=100, learning_rate=0.1, max_leaf_nodes=15,
                                               min_samples_leaf=max(10, len(y) // 50), random_state=self.seed).fit(z, y)
        return self

    def predict(self, f, X=None):
        return self.m.predict(self._z(f, X))


class LinearFX:
    """Least squares of y on (1, f, X): the linear control-variate class that also uses the covariates (valid for any g; E8 baseline)."""
    name = "linear_fx"

    def _z(self, f, X):
        return np.column_stack([np.ones(len(f)), f] + ([X] if X is not None else []))

    def fit(self, f, y, X=None):
        self.b = np.linalg.lstsq(self._z(f, X), y, rcond=None)[0]
        return self

    def predict(self, f, X=None):
        return self._z(f, X) @ self.b


Isotonic = FastIsotonic
CALIBRATORS = {"linear_fx": LinearFX, "linear": Linear, "isotonic": Isotonic, "binned": Binned, "spline": Spline, "auto": Auto, "gbm": GBM}
