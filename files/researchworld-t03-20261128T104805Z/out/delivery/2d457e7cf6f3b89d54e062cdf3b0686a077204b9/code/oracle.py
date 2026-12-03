"""Interventional value function, its exact Shapley values, and a row-level oracle for small d.

v(S) = mean_j f(x_S, b_{S^c}) over the fixed background b_1..b_B: the same value function every explainer targets.
For d <= 12 all 2^d coalitions are evaluated once per instance (the "table"). Explainers that call the model
on the rows they build get exactly the table's outputs, and the table counts every row they request, so the
cost of a run is measured in model evaluations as the explainer itself would incur them.
"""
from math import factorial
import numpy as np


def masks(d):
    """All 2^d coalitions as boolean rows; row m has feature i included iff bit i of m is set."""
    m = np.arange(2 ** d)
    return ((m[:, None] >> np.arange(d)[None, :]) & 1).astype(bool)


def coalition_rows(x, bg, mk):
    """Rows (2^d, B, d): feature i from x if included in the coalition, otherwise from each background row."""
    return np.where(mk[:, None, :], x[None, None, :], bg[None, :, :])


def value_table(f, x, bg):
    """Return (v, rows_pred): v[m] = mean_j f(row_{m,j}) for all coalitions m, and the per-row outputs."""
    d = x.shape[0]
    mk = masks(d)
    rows = coalition_rows(x, bg, mk)
    pred = f(rows.reshape(-1, d)).reshape(2 ** d, bg.shape[0])
    return pred.mean(axis=1), rows.reshape(-1, d), pred.reshape(-1)


def exact_shapley(v, d):
    """Exact Shapley values of the game v (length 2^d, bit-indexed) for each player."""
    sizes = np.array([bin(m).count("1") for m in range(2 ** d)])
    phi = np.zeros(d)
    full = 2 ** d
    for i in range(d):
        bit = 1 << i
        without = np.array([m for m in range(full) if not m & bit])
        with_i = without | bit
        w = np.array([factorial(s) * factorial(d - s - 1) / factorial(d) for s in sizes[without]])
        phi[i] = np.sum(w * (v[with_i] - v[without]))
    return phi


class RowOracle:
    """Model outputs for rows that all appear in a value table; counts the rows requested.

    Rows are matched exactly by their bytes, vectorised with a sorted void-dtype key array.
    """

    def __init__(self, rows, pred):
        rows = np.ascontiguousarray(rows, dtype=float)
        self.dtype = np.dtype((np.void, rows.shape[1] * rows.itemsize))
        keys = rows.view(self.dtype).ravel()
        order = np.argsort(keys, kind="stable")
        self.keys = keys[order]
        self.pred = np.asarray(pred, dtype=float)[order]
        self.calls = 0
        self.rows_requested = 0

    def __call__(self, X):
        X = np.ascontiguousarray(X, dtype=float)
        self.calls += 1
        self.rows_requested += X.shape[0]
        q = X.view(self.dtype).ravel()
        pos = np.searchsorted(self.keys, q)
        pos = np.minimum(pos, len(self.keys) - 1)
        if not np.all(self.keys[pos] == q):
            raise KeyError("a requested row is not in the value table")
        return self.pred[pos]


class CountingModel:
    """Wraps a direct model so the rows requested are counted as model evaluations."""

    def __init__(self, f):
        self.f = f
        self.calls = 0
        self.rows_requested = 0

    def __call__(self, X):
        X = np.asarray(X, dtype=float)
        self.calls += 1
        self.rows_requested += X.shape[0]
        return self.f(X)
