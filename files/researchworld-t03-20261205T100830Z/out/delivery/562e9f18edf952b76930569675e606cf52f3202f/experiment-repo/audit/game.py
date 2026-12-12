"""Exact finite background game, two tree routes and uncached prediction adapter."""

from dataclasses import dataclass
from functools import lru_cache
from math import comb

import numpy as np
import shap
from numba import njit


@lru_cache(maxsize=32)
def powers(d):
    return 1 << np.arange(d, dtype=np.int64)


def mask_ids(z):
    return np.asarray(z, dtype=np.int64) @ powers(z.shape[-1])


@dataclass
class Scorer:
    model: object
    kind: str
    rows: int = 0
    row_cap: int | None = None

    def __call__(self, rows):
        self.rows += len(rows)
        if self.row_cap is not None and self.rows > self.row_cap:
            raise RuntimeError('hard prediction-row cap exceeded')
        if self.kind == 'boost':
            return self.model.decision_function(rows)
        if self.kind == 'mlp':
            rows = rows.astype(np.float64, copy=False)
        return self.model.predict_proba(rows)[:, 1]


def direct(scorer, x, bg, masks, block=1024):
    """Actual prediction-only scores; no result or mask cache."""
    masks = np.asarray(masks, dtype=np.int64)
    ans = np.empty(len(masks))
    for i in range(0, len(masks), block):
        choose = (masks[i:i + block, None] & powers(x.size)) != 0
        rows = np.where(choose[:, None, :], x[None, None, :], bg[None, :, :])
        ans[i:i + block] = scorer(rows.reshape(-1, x.size)).reshape(-1, len(bg)).mean(axis=1)
    return ans


def fresh_edges(scorer, x, bg):
    return float(scorer(bg).mean()), float(scorer(x[None])[0])


def enumerate_scores(scorer, x, bg):
    """Foreground endpoint needs one row, not B duplicate foreground rows."""
    full = (1 << len(x)) - 1
    return np.r_[direct(scorer, x, bg, np.arange(full)), scorer(x[None])[0]]


@lru_cache(maxsize=32)
def subset_coefficients(d):
    return np.array([1 / (d * comb(d - 1, k)) for k in range(d)])


@njit(cache=True)
def _enumeration_shap(v, weights):
    # Independently form Shapley differences, not the Möbius tree expansion formula.
    d = len(weights)
    phi = np.zeros(d)
    for mask in range(len(v)):
        k, m = 0, mask
        while m:
            m &= m - 1
            k += 1
        if k == d:
            continue
        for j in range(d):
            bit = 1 << j
            if not mask & bit:
                phi[j] += (v[mask | bit] - v[mask]) * weights[k]
    return phi


def shap_from_values(v, d):
    return _enumeration_shap(v, subset_coefficients(d))


# Numba 0.65.1's disk-cached recursive call graph was not reliable across jobs.
@njit(cache=False)
def _leaf_polynomial(node, p, n, x, b, left, right, feats, threshold, leaf, out):
    """Add leaf expansion prod(P) * prod(1-N) to the multilinear game."""
    l = left[node]
    if l < 0:
        r = n
        val = leaf[node]
        while True:
            # Parity sign of subset of the required-background positions.
            q, sign = r, val
            while q:
                q &= q - 1
                sign = -sign
            out[p | r] += sign
            if r == 0:
                break
            r = (r - 1) & n
        return
    r = right[node]
    feat, thresh = feats[node], threshold[node]
    bit = 1 << feat
    xf = l if x[feat] <= thresh else r
    bf = l if b[feat] <= thresh else r
    if p & bit:
        _leaf_polynomial(xf, p, n, x, b, left, right, feats, threshold, leaf, out)
    elif n & bit:
        _leaf_polynomial(bf, p, n, x, b, left, right, feats, threshold, leaf, out)
    elif xf == bf:
        _leaf_polynomial(xf, p, n, x, b, left, right, feats, threshold, leaf, out)
    else:
        _leaf_polynomial(xf, p | bit, n, x, b, left, right, feats, threshold, leaf, out)
        _leaf_polynomial(bf, p, n | bit, x, b, left, right, feats, threshold, leaf, out)


@njit(cache=False)
def _tree_game(x, bg, starts, left, right, feats, threshold, leaf):
    d = x.size
    v = np.zeros(1 << d)
    for b in bg:
        for node in starts:
            _leaf_polynomial(node, 0, 0, x, b, left, right, feats, threshold, leaf, v)
    # Subset zeta transform: f(S) = sum_{T subset S} c(T).
    for j in range(d):
        step = 1 << j
        for lo in range(0, len(v), 2 * step):
            for off in range(step):
                v[lo + step + off] += v[lo + off]
    return v / len(bg)


class TreeGame:
    """Forest/zero-initialized GB additive score adapter for offline value caching."""

    def __init__(self, model, kind):
        assert (kind == 'rf' and tuple(model.classes_) == (0, 1) or
                kind == 'boost' and model.init == 'zero' and tuple(model.classes_) == (0, 1))
        trees = [e.tree_ for e in np.ravel(model.estimators_)]
        starts, left, right, feats, thresh, leaf = [], [], [], [], [], []
        for t in trees:
            start = sum(len(a) for a in left)
            starts.append(start)
            left.append(np.where(t.children_left < 0, -1, t.children_left + start))
            right.append(np.where(t.children_right < 0, -1, t.children_right + start))
            feats.append(t.feature)
            thresh.append(t.threshold)
            if kind == 'rf':
                prob = t.value[:, 0, 1] / t.value[:, 0, :].sum(axis=1)
                leaf.append(prob / len(trees))
            else:
                leaf.append(t.value[:, 0, 0] * model.learning_rate)
        self.args = (np.asarray(starts), *map(np.concatenate, (left, right, feats, thresh, leaf)))

    def __call__(self, x, bg):
        return _tree_game(x, bg, *self.args)


@lru_cache(maxsize=32)
def leaf_coeff(d):
    """Coef[p,n] is prob. a specified positive required player is pivotal."""
    co = np.zeros((d + 1, d + 1))
    for p in range(1, d + 1):
        for n in range(d + 1 - p):
            co[p, n] = 1 / ((p + n) * comb(p + n - 1, n))
    return co


@njit(cache=True)
def _popcount(a):
    i = 0
    while a:
        a &= a - 1
        i += 1
    return i


@njit(cache=True)
def _path_exact(x, bg, starts, left, right, feats, threshold, leaf, coef):
    """Iterative pivotal-path sums, without generating the mask-value lattice."""
    d = x.size
    phi = np.zeros(d)
    # Frontier only pushes a second node on a newly constrained feature.
    nodes = np.empty(d + 1, dtype=np.int64)
    pos = np.empty_like(nodes)
    neg = np.empty_like(nodes)
    for b in bg:
        for root in starts:
            top = 0
            nodes[0], pos[0], neg[0] = root, 0, 0
            while top >= 0:
                node, p, n = nodes[top], pos[top], neg[top]
                top -= 1
                while left[node] >= 0:
                    feat = feats[node]
                    bit = 1 << feat
                    l, r, t = left[node], right[node], threshold[node]
                    fchild = l if x[feat] <= t else r
                    bchild = l if b[feat] <= t else r
                    if p & bit or fchild == bchild:
                        node = fchild
                    elif n & bit:
                        node = bchild
                    else:
                        top += 1
                        nodes[top], pos[top], neg[top] = bchild, p, n | bit
                        node, p = fchild, p | bit
                v = leaf[node]
                if v and (p or n):
                    pc, nc = _popcount(p), _popcount(n)
                    wp, wn = v * coef[pc, nc], -v * coef[nc, pc]
                    nz = p | n
                    while nz:
                        bit = nz & -nz
                        j, tmp = 0, bit
                        while tmp > 1:
                            tmp >>= 1
                            j += 1
                        phi[j] += wp if p & bit else wn
                        nz ^= bit
    return phi / len(bg)


class ExactTree:
    """One foreground/background pivotal-path traversal per tree, compiled CPU."""

    def __init__(self, model, kind, bg, arrays=None):
        self.tree_game = TreeGame(model, kind) if arrays is None else arrays
        self.bg = bg
        self.coefficients = leaf_coeff(bg.shape[1])
        self.baseline = float(Scorer(model, kind)(bg).mean())

    def __call__(self, x):
        return _path_exact(x, self.bg, *self.tree_game.args, self.coefficients)


class LibraryTree:
    """Independent SHAP 0.50.0 route checked on engineering cases."""

    def __init__(self, model, kind, bg):
        self.explainer = shap.TreeExplainer(model, data=shap.maskers.Independent(bg, max_samples=len(bg)),
                                            feature_perturbation='interventional', model_output='raw')
        self.kind = kind
        if kind == 'rf':  # sklearn RF tree leaf outputs are normalized class probabilities.
            self.baseline = float(self.explainer.expected_value[1])
        else:
            self.baseline = float(np.asarray(self.explainer.expected_value).item())

    def __call__(self, x):
        out = self.explainer.shap_values(x[None, :], check_additivity=False)
        return out[0, :, 1] if self.kind == 'rf' else out[0]
