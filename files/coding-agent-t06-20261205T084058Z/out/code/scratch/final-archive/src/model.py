"""Fixed-design BT refits, directional stress tests and finite-edit bounds."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.special import expit

TOL = 1e-9  # score-margin reporting (distinct from solver tolerance)


class BT:
    def __init__(self, panel, ridge=1.):
        self.p = panel
        self.ridge = ridge
        pairs, self.edge = np.unique(np.stack([panel.a, panel.b], axis=1), axis=0,
                                     return_inverse=True)
        self.m = len(pairs)
        self.d = len(panel.models) + int(panel.home)
        self.X = np.zeros((self.m, self.d))
        self.X[np.arange(self.m), pairs[:, 0]] = 1.
        self.X[np.arange(self.m), pairs[:, 1]] = -1.
        if panel.home:
            self.X[:, -1] = 1.
        self.n = self.aggregate()
        self.w = self.aggregate(panel.y)
        self.e = np.flatnonzero(panel.eligible)
        self.sign = 1. - 2. * panel.y
        self.theta = self.fit()
        self.H = self.hessian(self.theta, self.n)
        self.inv = cho_solve(cho_factor(self.H), np.eye(self.d))
        self.lengths = np.sqrt(np.einsum('ij,ij->i', self.X @ self.inv, self.X))
        self.L = self.lengths.max()
        self.norm_prefix = np.r_[0., np.cumsum(np.sort(self.lengths[self.edge[self.e]])[::-1])]
        self.order = np.argsort(-self.theta[:len(panel.models)], kind='stable')

    def aggregate(self, weights=None):
        return np.bincount(self.edge, weights=weights, minlength=self.m)

    def hessian(self, t, n):
        z = self.X @ t
        w = n * expit(z) * expit(-z)
        H = self.X.T @ (w[:, None] * self.X)
        H.flat[::self.d + 1] += self.ridge
        return H

    def obj(self, t, n, w):
        z = self.X @ t
        # Grouped logistic, stable even for large signed margins.
        return (n - w) @ np.logaddexp(0., z) + w @ np.logaddexp(0., -z) + self.ridge / 2 * (t @ t)

    def fit(self, w=None, n=None, start=None):
        w = self.w if w is None else w
        n = self.n if n is None else n
        t = np.zeros(self.d) if start is None else start.copy()
        for _ in range(60):
            z = self.X @ t
            g = self.X.T @ ((n - w) * expit(z) - w * expit(-z)) + self.ridge * t
            gn = np.linalg.norm(g, ord=np.inf)
            if gn <= 2e-10:
                return t
            step = -cho_solve(cho_factor(self.hessian(t, n)), g)
            if gn <= 1e-5 or np.linalg.norm(self.X @ step, ord=np.inf) <= 1e-3:
                # In the local Newton regime, avoid objective cancellation in Armijo.
                t += step
                continue
            f0 = self.obj(t, n, w)
            alpha = 1.
            slope = g @ step
            while self.obj(t + alpha * step, n, w) > f0 + 1e-4 * alpha * slope:
                alpha *= .5
                if alpha < 2. ** -35:
                    raise RuntimeError(f'{self.p.key}: line search failed')
            t += alpha * step
        raise RuntimeError(f'{self.p.key}: Newton did not converge (residual {gn:.3g})')

    def flipped(self, ids):
        ids = np.asarray(ids, dtype=int)
        dw = np.bincount(self.edge[ids], weights=self.sign[ids], minlength=self.m)
        return self.fit(w=self.w + dw, start=self.theta)

    def contrast(self, a, b):
        c = np.zeros(self.d)
        c[a], c[b] = 1., -1.
        return c

    def target(self, a, b, diagonal=False):
        c = self.contrast(a, b)
        v = c / self.H.diagonal() if diagonal else self.inv @ c
        s = -(self.X @ v)[self.edge[self.e]] * self.sign[self.e]
        ii = np.argsort(-s, kind='stable')
        ii = ii[s[ii] > 0.]
        return self.e[ii], np.r_[0., np.cumsum(s[ii])]

    def error_radius(self, k):
        q = self.L * self.norm_prefix[k]
        if q >= 1.:
            return np.inf
        r = -np.log1p(-q)
        return (np.expm1(r) - r) / self.L

    def safety_loss(self, k, linear_prefix, se):
        return linear_prefix[min(k, len(linear_prefix) - 1)] + se * self.error_radius(k)

    def certain_budget(self, prefix, gap, se):
        if gap <= TOL:
            return -1
        lo, hi = 0, len(self.e) + 1
        while hi - lo > 1:
            mid = (hi + lo) // 2
            if gap - self.safety_loss(mid, prefix, se) > TOL:
                lo = mid
            else:
                hi = mid
        return lo


def targets(bt):
    order = bt.order.tolist()
    pairs = {}
    for a, b in zip(order[:-1], order[1:]):
        pairs[a, b] = [False, True]
    for b in order[1:]:
        pairs.setdefault((order[0], b), [False, False])[0] = True
    return pairs


def budget(frac, n, eligible):
    return min(int(np.floor(frac * n + .5)), eligible)


def paired_boot(h, g, reps, rng):
    assert np.array_equal(h.p.group, g.p.group)
    _, idx = np.unique(h.p.group, return_inverse=True)
    m = int(idx.max()) + 1
    out = np.empty((reps, 3, len(h.order)))
    for j in range(reps):
        weights = np.bincount(rng.integers(m, size=m), minlength=m)[idx]
        for i, b in enumerate((h, g)):
            t = b.fit(w=b.aggregate(weights * b.p.y), n=b.aggregate(weights), start=b.theta)
            out[j, i, :] = t
        out[j, 2, :] = out[j, 1, :] - out[j, 0, :]
    return out


def stress_trace(bt, samples):
    ids = bt.order
    u, v = np.triu_indices(len(ids), 1)
    out = np.empty((len(samples), 4))
    for i, s in enumerate(samples):
        t = bt.flipped(s)[ids]
        top_gap = t[0] - t[1:].max()
        min_adj = np.min(t[:-1] - t[1:])
        n_cross = np.count_nonzero(t[u] - t[v] <= TOL)
        out[i] = (top_gap, min_adj, n_cross, (t[u] - t[v] < -TOL).sum())
        assert (min_adj <= TOL) == (n_cross > 0) or abs(min_adj) < 2 * TOL
    return out
