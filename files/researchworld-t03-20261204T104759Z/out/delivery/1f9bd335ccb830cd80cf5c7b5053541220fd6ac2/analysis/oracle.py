"""Independent grouped-tree exact route and exhaustive finite-background game."""
from dataclasses import dataclass
from math import comb
from time import perf_counter

import numpy as np
from numba import njit


MASK_BATCH = 256


def bits(d):
    return 1 << np.arange(d, dtype=np.int64)


def design(masks, d):
    return (np.asarray(masks, dtype=np.int64)[:, None] & bits(d)) != 0


class Game:
    """Fresh request, deduplicate only identical masks within the request (one full row)."""
    def __init__(self, f, x, bg):
        self.f, self.x, self.bg = f, x, bg
        self.d = len(x)
        self.full = (1 << self.d)-1
        self.rows = 0
        self.unique = 0
        self.endpoint_rows = 0
        self.endpoint_seconds = 0.0

    def evaluate(self, masks, reuse_endpoints=None):
        masks = np.asarray(masks, dtype=np.int64)
        distinct, reassemble = np.unique(masks, return_inverse=True)
        assert np.all((0 <= distinct) & (distinct <= self.full))
        self.unique += len(distinct)
        v = np.empty(len(distinct), dtype=np.float64)
        endpoint_start = perf_counter()
        for key in (0, self.full):
            e = np.flatnonzero(distinct == key)
            if e.size:
                if reuse_endpoints is None:
                    a = self.bg if key == 0 else self.x.reshape(1, -1)
                    v[e[0]] = self.f(a).mean()
                    self.rows += len(a)
                    self.endpoint_rows += len(a)
                else:
                    v[e[0]] = reuse_endpoints[int(key > 0)]
        self.endpoint_seconds += perf_counter() - endpoint_start
        ix = np.flatnonzero((distinct != 0) & (distinct != self.full))
        for lo in range(0, len(ix), MASK_BATCH):
            ii = ix[lo:lo+MASK_BATCH]
            a = np.where(design(distinct[ii], self.d)[:, None, :], self.x[None, None, :], self.bg[None, :, :])
            scores = self.f(a.reshape(-1, self.d))
            self.rows += len(scores)
            v[ii] = scores.reshape(len(ii), len(self.bg)).mean(axis=1)
        return v[reassemble]


@njit(cache=True, nogil=True)
def attribution_from_exhaustive(values, players, weights):
    out = np.zeros(players)
    for mask in range(len(values)):
        count = 0
        for j in range(players):
            count += (mask >> j) & 1
        if count != players:
            for j in range(players):
                bit = 1 << j
                if mask & bit == 0:
                    out[j] += weights[count] * (values[mask | bit]-values[mask])
    return out


def exact_from_values(v):
    d = len(v).bit_length() - 1
    assert len(v) == 1 << d
    w = np.array([1 / (d * comb(d-1, s)) for s in range(d)])
    return attribution_from_exhaustive(v, d, w)


def exhaustive(f, x, bg):
    game = Game(f, x, bg)
    values = game.evaluate(np.arange(1 << game.d))
    return exact_from_values(values), values[0], values[-1], game.rows


@dataclass
class TreeTable:
    roots: np.ndarray
    feat: np.ndarray
    threshold: np.ndarray
    missing_left: np.ndarray
    left: np.ndarray
    right: np.ndarray
    value: np.ndarray
    group: np.ndarray
    offset: float
    use_float32: bool
    d: int

    @classmethod
    def from_predictor(cls, predictor):
        m = predictor.model
        roots, features, ths, misses, lefts, rights, values = [], [], [], [], [], [], []
        if predictor.model_name == 'rf':
            rf = True
            offset = 0.
            for e in m.estimators_:
                t = e.tree_
                shift = len(features)
                roots.append(shift)
                # Forest prediction casts encoded inputs to float32 before branching.
                features.extend(np.where(t.children_left >= 0, t.feature, -1))
                ths.extend(t.threshold)
                misses.extend(t.missing_go_to_left)
                lefts.extend(t.children_left + shift)
                rights.extend(t.children_right + shift)
                v = t.value[:, 0, :]
                values.extend(v[:, 1] / v.sum(axis=1) / len(m.estimators_))
        elif predictor.model_name == 'boost' and predictor.scale_name == 'raw_margin':
            rf = False
            offset = float(m._baseline_prediction.item())
            for trees in m._predictors:
                assert len(trees) == 1
                n = trees[0].nodes
                assert not np.any(n['is_categorical'])  # models fitted with explicit one-hot
                shift = len(features)
                roots.append(shift)
                features.extend(np.where(n['is_leaf'], -1, n['feature_idx']))
                ths.extend(n['num_threshold'])
                misses.extend(n['missing_go_to_left'])
                lefts.extend(n['left'].astype(np.int64) + shift)
                rights.extend(n['right'].astype(np.int64) + shift)
                # HistGradientBoosting stores already-shrunk leaf values.
                values.extend(n['value'])
        else:
            raise ValueError('Tree additivity only for RF probability and boosted raw margin')
        d = int(predictor.encoder.group.max()+1)
        return cls(np.array(roots, dtype=np.int64), np.array(features, dtype=np.int64), np.array(ths),
                   np.array(misses, dtype=np.bool_), np.array(lefts, dtype=np.int64), np.array(rights, dtype=np.int64),
                   np.array(values), predictor.encoder.group, offset, rf, d)

    def cast(self, a):
        return np.ascontiguousarray(a, dtype=np.float32 if self.use_float32 else np.float64)

    def reconstruct(self, a):
        return tree_predict(self.cast(a), self.roots, self.feat, self.threshold, self.missing_left,
                            self.left, self.right, self.value, self.offset)

    def exact_encoded(self, x, bg):
        # P(i's predecessors include A\i and exclude B) = 1/(s*C(s-1,|A|-1)), etc.
        w = np.zeros((self.d+1, self.d+1))
        for a in range(self.d+1):
            for b in range(self.d+1-a):
                if a:
                    w[a, b] = 1 / ((a+b)*comb(a+b-1, a-1))
        return leaf_average(self.cast(x), self.cast(bg), self.roots, self.feat, self.threshold,
                            self.missing_left, self.left, self.right, self.value, self.group, w, self.d)

    def exact(self, f, x, bg):
        a = self.cast(f.encoder(np.vstack([x, bg])))
        phi = self.exact_encoded(a[0], a[1:])
        pred = self.reconstruct(a)
        return phi, pred[1:].mean(), pred[0], 0  # uses tree internals, zero black-box rows


@njit(cache=True, nogil=True, inline='always')
def branch(v, threshold, miss_left):
    return miss_left if np.isnan(v) else v <= threshold


@njit(cache=True, nogil=True)
def tree_predict(a, roots, feat, th, miss, left, right, val, offset):
    out = np.full(len(a), offset)
    for i, row in enumerate(a):
        for root in roots:
            u = root
            while feat[u] >= 0:
                u = left[u] if branch(row[feat[u]], th[u], miss[u]) else right[u]
            out[i] += val[u]
    return out


@njit(cache=True, nogil=True)
def leaf_average(x, bg, roots, feat, th, miss, left, right, val, group, w, d):
    out = np.zeros(d)
    # Bounded by d+1 pending branches: only split when a not-yet-constrained field disagrees.
    nodes = np.empty(d+2, dtype=np.int64)
    a_stack, b_stack = np.empty_like(nodes), np.empty_like(nodes)
    p_stack, q_stack = np.empty_like(nodes), np.empty_like(nodes)
    for b in bg:
        for root in roots:
            nodes[0], a_stack[0], b_stack[0], p_stack[0], q_stack[0] = root, 0, 0, 0, 0
            top = 0
            while top >= 0:
                u, A, B, p, q = nodes[top], a_stack[top], b_stack[top], p_stack[top], q_stack[top]
                top -= 1
                while feat[u] >= 0:
                    j = feat[u]
                    bit = 1 << group[j]
                    ux = left[u] if branch(x[j], th[u], miss[u]) else right[u]
                    ub = left[u] if branch(b[j], th[u], miss[u]) else right[u]
                    if (A & bit) or ux == ub:
                        u = ux
                    elif B & bit:
                        u = ub
                    else:
                        top += 1
                        nodes[top], a_stack[top], b_stack[top], p_stack[top], q_stack[top] = ub, A, B | bit, p, q+1
                        A, p, u = A | bit, p+1, ux
                if p+q:
                    va, vb = val[u] * w[p, q], val[u] * w[q, p]
                    for j in range(d):
                        bit = 1 << j
                        if A & bit:
                            out[j] += va
                        elif B & bit:
                            out[j] -= vb
    return out / len(bg)


def fixture():
    # 3 fields, encoded cols 0 & 1 from same field. Includes missing going left/right,
    # opposite-source repeated split, negative leaves and dummy players.
    t = TreeTable(np.array([0]), np.array([0, 1, 2, -1, -1, -1, -1]),
                  np.repeat(.5, 7), np.array([1, 0, 1, 0, 0, 0, 0], dtype=bool),
                  np.array([1, 3, 5, 0, 0, 0, 0]), np.array([2, 4, 6, 0, 0, 0, 0]),
                  np.array([0., 0., 0., -2., 4., -1., 6.]), np.array([0, 0, 1, 2]), -1.5, False, 3)
    x = np.array([np.nan, np.nan, 1., 0.])
    b = np.array([[.2, .1, .1, 1.], [.8, .8, np.nan, .1]])
    h = np.where(design(np.arange(8), 3)[:, None, t.group], x[None, None, :], b[None, :, :])
    rec = t.reconstruct(h.reshape(-1, len(x))).reshape(8, -1)
    np.testing.assert_array_equal(rec, np.array([[-3.5, -2.5], [2.5, 2.5], [-3.5, 4.5], [2.5, 2.5]]*2))
    want = np.array([3.75, 1.75, 0.])  # assigned analytically from finite coalition table
    np.testing.assert_allclose(exact_from_values(rec.mean(1)), want, atol=1e-14, rtol=0)
    np.testing.assert_allclose(t.exact_encoded(x, b), want, atol=1e-14, rtol=0)
    z = design(np.arange(64), 6)
    v = z @ np.array([.07, .03, 0, .44, .80, .70]) + np.all(z[:, :3], axis=1)
    want = np.array([.07, .03, 0, .44, .80, .70]) + np.array([1/3]*3+[0]*3)
    np.testing.assert_allclose(exact_from_values(v), want, atol=1e-14, rtol=0)


if __name__ == '__main__':
    fixture()
