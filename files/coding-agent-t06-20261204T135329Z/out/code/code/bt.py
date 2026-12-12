"""Fixed-schedule ridge logistic model and finite reversal bounds."""
from dataclasses import dataclass
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.special import expit

RIDGE = 0.5
TOL = 1e-7  # strict classification guard, on logit scale


@dataclass
class Design:
    names: list
    X: np.ndarray
    wins: np.ndarray  # x-positive decisive outcome count
    losses: np.ndarray
    ties: np.ndarray  # immutable 1/2 labels (ablation only)
    i: np.ndarray  # participants defining columns +1 and -1
    j: np.ndarray

    @property
    def n(self):
        return self.wins + self.losses + self.ties

    @property
    def caps(self):
        return np.r_[self.wins, self.losses]

    @property
    def N(self):
        return int(self.caps.sum())

    @property
    def y(self):
        return self.wins + 0.5 * self.ties

    def gradient(self, theta, y):
        return self.X.T @ (self.n * expit(self.X @ theta) - y) + RIDGE * theta

    def fit(self, y=None, start=None):
        y = self.y if y is None else y
        X, n = self.X, self.n
        theta = np.zeros(X.shape[1]) if start is None else start.copy()
        eye = RIDGE * np.eye(len(theta))
        for _ in range(100):
            z = X @ theta
            p, q = expit(z), expit(-z)
            g = X.T @ (n * p - y) + RIDGE * theta
            err = np.linalg.norm(g)
            if err < 2e-9:
                return theta, err
            H = X.T @ ((n * p * q)[:, None] * X) + eye
            d = cho_solve(cho_factor(H), g)

            def obj(z, theta):
                return (n-y) @ np.logaddexp(0, z) + y @ np.logaddexp(0, -z) + 0.5 * RIDGE * (theta @ theta)

            orig = obj(z, theta)
            a = 1.
            for _ in range(40):
                nxt = theta - a * d
                zz = X @ nxt
                if obj(zz, nxt) <= orig - (1e-4 * a * (g @ d)):
                    break
                if np.linalg.norm(self.gradient(nxt, y)) < min(1e-6, 0.5 * err):
                    break  # avoid objective cancellation at machine precision
                a *= .5
            else:
                raise RuntimeError('line search failed')
            theta = nxt
        raise RuntimeError('Newton iteration limit')


def from_rows(a, b, result, names=None, venue=None, mult=None):
    """Aggregate rows to oriented covariate strata. Result for a: 1, 0, 1/2."""
    if names is None:
        names = sorted(set(a) | set(b))
    ix = {n: i for i, n in enumerate(names)}
    i = np.array([ix[v] for v in a]); j = np.array([ix[v] for v in b])
    assert np.all(i != j)
    sign = np.where(i < j, 1, -1)
    y = np.where(sign == 1, result, 1 - result)
    fields = [np.minimum(i, j), np.maximum(i, j)]
    if venue is not None:
        fields.append(sign * venue)
    keys, inv = np.unique(np.column_stack(fields), axis=0, return_inverse=True)
    m = len(keys)
    if mult is None:
        mult = np.ones(len(i), dtype=int)
    counts = np.array([np.bincount(inv[y == v], weights=mult[y == v], minlength=m).astype(int) for v in (1., 0., .5)])
    keep = np.sum(counts, axis=0) > 0
    keys, counts = keys[keep], counts[:, keep]
    X = np.zeros((len(keys), len(names) + (venue is not None)))
    X[np.arange(len(keys)), keys[:, 0]] = 1
    X[np.arange(len(keys)), keys[:, 1]] = -1
    if venue is not None:
        X[:, -1] = keys[:, 2]
    return Design(names, X, *counts, keys[:, 0], keys[:, 1])


class Prefix:
    """Capacity-weighted sorted sum and feasible selection, without expanding rows."""
    def __init__(self, values, caps, positive=True):
        order = np.argsort(-values, kind='stable')
        order = order[(caps[order] > 0) & ((values[order] > 0) if positive else True)]
        self.order = order
        self.values = values[order]
        self.caps = caps[order]
        self.count = np.r_[0, np.cumsum(self.caps)]
        self.total = np.r_[0., np.cumsum(self.caps * self.values)]
        self.size = len(caps)

    def sum(self, k):
        k = min(k, int(self.count[-1]))
        p = np.searchsorted(self.count, k, side='right') - 1
        return float(self.total[p] if p == len(self.values) else self.total[p] + (k - self.count[p]) * self.values[p])

    def edits(self, k):
        out = np.zeros(self.size, dtype=int)
        out[self.order] = np.clip(k - self.count[:-1], 0, self.caps)
        return out


class Audit:
    def __init__(self, d):
        self.d = d
        self.theta, self.err = d.fit()
        self.z = d.X @ self.theta
        w = expit(self.z) * expit(-self.z)
        self.H = d.X.T @ ((d.n * w)[:, None] * d.X) + RIDGE * np.eye(len(self.theta))
        self.Hinv = cho_solve(cho_factor(self.H), np.eye(len(self.theta)))
        self.V = d.X @ self.Hinv
        self.R = np.sqrt(np.einsum('ij,ij->i', self.V, d.X))
        self.M = max(self.R)
        self.size_prefix = Prefix(np.tile(self.R, 2), d.caps)
        self.g = d.gradient(self.theta, d.y)
        self.grad_norm = np.sqrt(self.g @ self.Hinv @ self.g)
        self.rank = np.argsort(-self.theta[:len(d.names)], kind='stable')
        self.cache = {}

    def radius(self, k):
        q = self.M * (self.size_prefix.sum(k) + self.grad_norm)
        return -np.log1p(-q) if q < 1. else np.inf  # log-Hessian bound; radius in H norm is qlog/M

    def remainder_box(self, qlog):
        """Per stratum scalar Taylor residual extrema over the certified radius."""
        if qlog not in self.cache:
            z = self.z
            p = expit(z)
            w = p * expit(-z)
            h = self.R / self.M * qlog
            critical = np.clip(-2*z, -h, h)
            rr = [expit(z + b) - p - w*b for b in (-h, h, critical)]
            self.cache[qlog] = (self.d.n * np.minimum(np.minimum.reduce(rr), 0.),
                                 self.d.n * np.maximum(np.maximum.reduce(rr), 0.))
        return self.cache[qlog]

    def target(self, i, j):
        return Target(self, i, j)

    def exact(self, edits):
        a, b = np.split(edits, 2)
        return self.d.fit(self.d.y - a + b, start=self.theta)


class Target:
    def __init__(self, audit, i, j):
        self.audit = au = audit
        self.i, self.j = i, j
        self.margin = float(au.theta[i] - au.theta[j])
        self.norm = np.sqrt(au.Hinv[i, i] + au.Hinv[j, j] - 2*au.Hinv[i, j])
        self.g_shift = (au.Hinv[i] - au.Hinv[j]) @ au.g
        self.c = au.V[:, i] - au.V[:, j]
        # Flip x-positive label: tilt is -X. Positive c reduces the gap.
        self.v = np.r_[self.c, -self.c]
        self.prefix = Prefix(self.v, au.d.caps)
        inc = np.isin(au.d.i, [i, j]) | np.isin(au.d.j, [i, j])
        self.incident = Prefix(self.v, au.d.caps * np.tile(inc, 2))
        self.direct_index = None
        if au.d.X.shape[1] == len(au.d.names):
            es = np.flatnonzero((au.d.i == min(i,j)) & (au.d.j == max(i,j)))
            if len(es):
                self.direct_index = es[0] + (len(au.d.X) if j < i else 0)

    def direct_bounds(self, cap):
        """Exact monotone worst-gap profile up to the adverse head-to-head capacity."""
        if self.direct_index is None:
            return 0, None, 0
        au = self.audit
        c = int(au.d.caps[self.direct_index])
        horizon = min(cap, c)
        if not horizon:
            return 0, None, c
        edits = np.zeros(len(au.d.caps), dtype=int)
        evaluated = {}

        def sign(k):
            if k not in evaluated:
                edits[self.direct_index] = k
                t, err = au.exact(edits)
                gap = t[self.i] - t[self.j]
                tol = TOL + np.sqrt(2)*err/RIDGE
                evaluated[k] = (gap > tol, gap < -tol)
            return evaluated[k]

        lo, hi = -1, horizon + 1
        while hi-lo > 1:
            k = (hi+lo)//2
            if sign(k)[0]:
                lo = k
            else:
                hi = k
        witness = None
        for k in (hi, hi+1):
            if k <= horizon and sign(k)[1]:
                witness = k
                break
        return hi, witness, c

    def safe(self, k, use_box=True):
        au = self.audit
        q = au.radius(k)
        if not np.isfinite(q):
            return False
        bound = self.norm * (np.expm1(q) - q) / au.M
        if use_box:
            lo, hi = au.remainder_box(q)
            bound = min(bound, np.maximum(self.c * lo, self.c * hi).sum())
        return self.margin - self.prefix.sum(k) - self.g_shift - bound > TOL

    def lower(self, cap, use_box=True):
        """First budget not certified, capped at cap+1 (lower bound on instability)."""
        lo, hi = -1, cap + 1
        while hi - lo > 1:
            k = (hi + lo)//2
            if self.safe(k, use_box):
                lo = k
            else:
                hi = k
        return hi

    def upper(self, budgets, prefix=None):
        """Find a refit witness via grid and bisection; failures are not certificates."""
        prefix = self.prefix if prefix is None else prefix
        lo = 0
        hi = None
        checked = set()

        def reverses(k):
            theta, err = self.audit.exact(prefix.edits(k))
            return theta[self.i] - theta[self.j] < -TOL - np.sqrt(2)*err/RIDGE

        for b in budgets:
            k = min(b, int(prefix.count[-1]))
            if k == 0 or k in checked:
                continue
            checked.add(k)
            if reverses(k):
                hi = k
                break
            lo = k
        if hi is None:
            return None
        while hi - lo > 1:
            k = (hi + lo)//2
            if reverses(k):
                hi = k
            else:
                lo = k
        return hi
