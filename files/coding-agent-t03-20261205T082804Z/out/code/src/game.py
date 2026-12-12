"""Exact and sampled Shapley values for the declared probability game."""
import math
from functools import lru_cache
import numpy as np
from scipy.special import expit
from datasets import LogitPredictor


def make_paths(rng, n, p):
    return rng.permuted(np.broadcast_to(np.arange(p, dtype=np.int32), (n, p)), axis=-1)


def masks(paths):
    return np.cumsum(1 << paths, axis=-1, dtype=np.int32)[..., :-1]


class Game:
    def __init__(self, model, bg):
        self.p = bg.shape[1]
        self.model = model
        self.bg = bg
        self.linear = isinstance(model, LogitPredictor)
        if self.linear:
            self.bg = model.contributions(bg)
            self.base = self.bg.sum(axis=1) + model.intercept
            self.empty = expit(self.base).mean()
        else:
            self.empty = model.predict_proba(bg)[:, 1].mean()

    def case(self, x):
        return GameCase(self, x)


class GameCase:
    def __init__(self, game, x):
        self.g = game
        self.x = x
        if game.linear:
            z = game.model.contributions(x[None])[0]
            self.inc = z[None, :] - game.bg
            self.full = expit(z.sum() + game.model.intercept)
        else:
            self.full = game.model.predict_proba(x[None])[:, 1][0]

    def values(self, ids):
        out = np.empty(len(ids))
        for st in range(0, len(ids), 1024):
            which = (ids[st:st+1024, None] & (1 << np.arange(self.g.p))) != 0
            if self.g.linear:
                out[st:st+len(which)] = expit(which.astype(float) @ self.inc.T + self.g.base).mean(axis=1)
            else:
                z = np.where(which[:, None, :], self.x, self.g.bg).reshape(-1, self.g.p)
                out[st:st+len(which)] = self.g.model.predict_proba(z)[:, 1].reshape(len(which), -1).mean(axis=1)
        return out

    def marginals(self, paths, cache):
        ids = masks(paths)
        if cache:
            u, ix = np.unique(ids.reshape(-1), return_inverse=True)
            vals = self.values(u)[ix].reshape(ids.shape)
        else:
            vals = self.values(ids.ravel()).reshape(ids.shape)
        knots = np.column_stack((np.full(len(paths), self.g.empty), vals, np.full(len(paths), self.full)))
        increments = np.empty(paths.shape)
        np.put_along_axis(increments, paths, np.diff(knots, axis=-1), axis=-1)
        return increments

    def logistic_exact(self):
        # Ascending bitmask order via doubling the existing subset sums.
        v = np.zeros(1 << self.g.p)
        for b, inc in zip(self.g.base, self.inc):
            z = np.empty(len(v))
            z[0] = b
            m = 1
            for delta in inc:
                np.add(z[:m], delta, out=z[m:2*m])
                m *= 2
            v += expit(z)
        v /= len(self.inc)
        return reduce_vertices(v, self.g.p)


@lru_cache(maxsize=4)
def subsets(p):
    # For each feature index, sorted integer bitmasks not containing that feature.
    ii = np.arange(1 << (p - 1), dtype=np.int32)
    sizes = np.bitwise_count(ii)
    w = np.array([1 / (p * math.comb(p-1, j)) for j in range(p)])[sizes]
    return ii, w


def reduce_vertices(v, p):
    ii, w = subsets(p)
    phi = np.empty(p)
    for j in range(p):
        bit = 1 << j
        i = ((ii >> j) << (j + 1)) | (ii & (bit-1))
        phi[j] = np.dot(w, v[i + bit] - v[i])
    return phi


class ForestExact:
    def __init__(self, rf, bg):
        p = bg.shape[1]
        lower, upper, weight = [], [], []
        for estimator in rf.estimators_:
            t = estimator.tree_

            def dfs(node, lo, hi):
                if t.children_left[node] < 0:
                    lower.append(lo.copy()); upper.append(hi.copy())
                    v = t.value[node, 0]
                    weight.append(v[1] / v.sum() / len(rf.estimators_) / len(bg))
                    return
                j, cut = t.feature[node], t.threshold[node]
                left, right = hi.copy(), lo.copy()
                left[j] = min(left[j], cut)
                right[j] = max(right[j], cut)
                dfs(t.children_left[node], lo, left)
                dfs(t.children_right[node], right, hi)

            dfs(0, np.full(p, -np.inf), np.full(p, np.inf))
        self.lo, self.hi, self.weight = map(np.asarray, (lower, upper, weight))
        self.bok = self._ok(bg.astype(np.float32).astype(float)[:, None, :])
        self.plus = np.zeros((p+1, p+1))
        self.minus = np.zeros_like(self.plus)
        for a in range(p+1):
            for b in range(p+1-a):
                if a:
                    self.plus[a, b] = 1 / ((a+b)*math.comb(a+b-1, b))
                if b:
                    self.minus[a, b] = 1 / ((a+b)*math.comb(a+b-1, a))

    def _ok(self, z):
        return (z > self.lo) & (z <= self.hi)

    def exact(self, x):
        xok = self._ok(x.astype(np.float32).astype(float))
        ib, il = np.nonzero(np.all(xok | self.bok, axis=-1))
        xok, bok = xok[il], self.bok[ib, il]
        P, N = ~bok, ~xok
        a, b = np.sum(P, axis=-1), np.sum(N, axis=-1)
        w = self.weight[il]
        return (w * self.plus[a, b]) @ P - (w * self.minus[a, b]) @ N
