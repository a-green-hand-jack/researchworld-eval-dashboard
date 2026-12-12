"""Empirical interventional games and exact whole-column Shapley references."""
from __future__ import annotations

from functools import lru_cache
from math import comb

import numpy as np
from numba import njit


def probabilities(model, x):
    return model.predict_proba(x)[:, 1].astype(np.float64, copy=False)


def coalition_values(model, x, background, group, masks, row_batch=8192):
    """Internal masks only; source-feature bits are projected onto encoded columns."""
    out = np.empty(len(masks), dtype=np.float64)
    stride = max(1, row_batch // len(background))
    for i in range(0, len(masks), stride):
        j = min(len(masks), i + stride)
        select = ((masks[i:j, None] >> group[None, :]) & 1) != 0
        rows = np.where(select[:, None, :], x[None, None, :], background[None, :, :])
        out[i:j] = probabilities(model, rows.reshape(-1, len(x))).reshape(j - i, -1).mean(axis=1)
    return out


@lru_cache(maxsize=None)
def interior_edge_weights(d):
    return np.array([1 / (d * comb(d - 1, s)) for s in range(d)], dtype=np.float64)


@njit(cache=True)
def count_bits(m):
    n = 0
    while m != 0:
        n += 1
        m &= m - 1
    return n


@njit(cache=True)
def enumerate_shap(v, d, weights):
    """Shapley sum for an exhaustive table v indexed by bitmask."""
    phi = np.zeros(d, dtype=np.float64)
    for s in range(1 << d):
        if s == (1 << d) - 1:
            continue
        w = weights[count_bits(s)]
        for j in range(d):
            if (s & (1 << j)) == 0:
                phi[j] += w * (v[s | (1 << j)] - v[s])
    return phi


def brute_reference(model, x, b, group, d):
    tab = coalition_values(model, x, b, group, np.arange(1 << d, dtype=np.int32))
    return enumerate_shap(tab, d, interior_edge_weights(d))


def exact_network_pairs(model, x, b, group, d):
    """Exact by linearity over backgrounds and the dummy axiom inside each pair.

    Does not drop a group globally: each background row has its own reduced game.
    Only skippable players are groups with identical encoded values for x and b_i.
    """
    out = np.zeros((len(b), d), dtype=np.float64)
    for i, row in enumerate(b):
        varying = np.unique(group[row != x])
        if not len(varying):
            continue
        reduced = np.full(d, len(varying), dtype=np.int32)
        reduced[varying] = np.arange(len(varying), dtype=np.int32)
        tab = coalition_values(model, x, row[None, :], reduced[group],
                               np.arange(1 << len(varying), dtype=np.int32))
        out[i, varying] = enumerate_shap(tab, len(varying), interior_edge_weights(len(varying)))
    return out


@njit(cache=True)
def leaf_valid(rows, start, col, thr, lower, group_bit, tested):
    """Which tested source groups does each row satisfy at each forest leaf?"""
    n = len(tested)
    rv = np.empty((len(rows), n), dtype=np.int32)
    for i in range(len(rows)):
        for l in range(n):
            v = tested[l]
            for q in range(start[l], start[l + 1]):
                left = rows[i, col[q]] <= thr[q]
                if left != lower[q]:
                    v &= ~group_bit[col[q]]
            rv[i, l] = v
    return rv


@njit(cache=True)
def leaf_pairs(xv, bv, tested, mass, positive, negative, d):
    phi = np.zeros((len(bv), d), dtype=np.float64)
    for i in range(len(bv)):
        for l in range(len(tested)):
            if (xv[l] | bv[i, l]) != tested[l]:
                continue
            incl = xv[l] & ~bv[i, l]
            excl = bv[i, l] & ~xv[l]
            a, c = count_bits(incl), count_bits(excl)
            if a + c == 0:
                continue
            wp, wn = positive[a, c] * mass[l], negative[a, c] * mass[l]
            for j in range(d):
                bit = 1 << j
                if bit & incl:
                    phi[i, j] += wp
                elif bit & excl:
                    phi[i, j] -= wn
    return phi


class ForestReference:
    """Exact grouped finite-background probability Shapley via signed leaf events.

    For a single reference row, a possible leaf demands including a groups and
    excluding c groups, with all other groups dummies for that leaf event.
    For an included group, the event's marginal gain is 1 exactly when the other
    a-1 includes precede it and all c excludes follow it in the permutation.
    Hence its Shapley coefficient is 1/[(a+c)*C(a+c-1,a-1)]. For an excluded
    group the corresponding marginal loss has coefficient -1/[(a+c)*C(a+c-1,a)].
    Multiply each coefficient by the leaf probability contribution; sum by linearity.
    """
    def __init__(self, model, group, d, background):
        start, cols, thrs, dirs, mass, tested = [0], [], [], [], [], []
        for est in model.estimators_:
            t = est.tree_
            stack = [(0, (), 0)]
            while stack:
                node, path, mask = stack.pop()
                left, right = t.children_left[node], t.children_right[node]
                if left == right:
                    for col, thr, lo in path:
                        cols.append(col)
                        thrs.append(thr)
                        dirs.append(lo)
                    start.append(len(cols))
                    y = t.value[node, 0]
                    mass.append((y[1] / y.sum()) / len(model.estimators_))
                    tested.append(mask)
                else:
                    col, thr = t.feature[node], t.threshold[node]
                    new_mask = mask | (1 << int(group[col]))
                    stack.append((right, (*path, (col, thr, False)), new_mask))
                    stack.append((left, (*path, (col, thr, True)), new_mask))
        self.tested = np.asarray(tested, dtype=np.int32)
        self.mass = np.asarray(mass, dtype=np.float64)
        self.path = (np.asarray(start, dtype=np.int64), np.asarray(cols, dtype=np.int32),
                     np.asarray(thrs, dtype=np.float64), np.asarray(dirs, dtype=np.bool_),
                     (1 << group).astype(np.int32), self.tested)
        self.d = d
        self.positive = np.zeros((d + 1, d + 1))
        self.negative = np.zeros((d + 1, d + 1))
        for a in range(d + 1):
            for c in range(d + 1 - a):
                if a:
                    self.positive[a, c] = 1 / ((a + c) * comb(a + c - 1, a - 1))
                if c:
                    self.negative[a, c] = 1 / ((a + c) * comb(a + c - 1, a))
        self.bv = leaf_valid(background, *self.path)

    def pairs(self, x, bg_positions=None):
        xv = leaf_valid(x[None, :], *self.path)[0]
        bv = self.bv if bg_positions is None else self.bv[bg_positions]
        return leaf_pairs(xv, bv, self.tested, self.mass, self.positive, self.negative, self.d)
