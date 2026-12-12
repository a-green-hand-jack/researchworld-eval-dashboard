"""Coalition payoff tables.  v(S) = mean_b f(x_S, b_{not S}) over a fixed background sample b.

A table holds v for all 2^d coalitions of one instance (index = bitmask, bit j = attribute j kept
from x).  Every stochastic estimator is then run *exactly as it would run against the model*, by
reading the table at the coalitions it samples; the model is called once per coalition either way.
"""
import numpy as np
from models import predict_pos


def mask_bits(idx, d):
    return ((idx[:, None] >> np.arange(d)[None, :]) & 1).astype(bool)


def coalition_values(model, fz, x_code, B_code, masks, chunk_rows=400_000):
    """v(S) for each row of boolean `masks` (M, d); background `B_code` (nb, d), instance `x_code` (d,)."""
    nb, d = B_code.shape
    Ex = [fz.block(x_code[None, :], j) for j in range(d)]      # (1, w)
    Eb = [fz.block(B_code, j) for j in range(d)]               # (nb, w)
    out = np.empty(len(masks), dtype=np.float32)
    step = max(1, chunk_rows // nb)
    for s in range(0, len(masks), step):
        mk = masks[s:s + step]
        M = len(mk)
        X = np.empty((M, nb, fz.p), dtype=np.float32)
        for j in range(d):
            a, b = fz.offsets[j], fz.offsets[j + 1]
            X[:, :, a:b] = np.where(mk[:, j][:, None, None], Ex[j][None, :, :], Eb[j][None, :, :])
        pred = predict_pos(model, X.reshape(M * nb, fz.p)).reshape(M, nb)
        out[s:s + M] = pred.mean(axis=1)
    return out


def full_table(model, fz, x_code, B_code, chunk_rows=400_000):
    d = B_code.shape[1]
    idx = np.arange(2 ** d, dtype=np.int64)
    return coalition_values(model, fz, x_code, B_code, mask_bits(idx, d), chunk_rows)


def exact_shapley(table, d):
    """Exact Shapley values from the full table (float64)."""
    from math import factorial
    v = table.astype(np.float64)
    idx = np.arange(2 ** d, dtype=np.int64)
    pop = np.zeros(2 ** d, dtype=np.int64)
    for j in range(d):
        pop += (idx >> j) & 1
    w = np.array([factorial(s) * factorial(d - s - 1) / factorial(d) for s in range(d)])
    phi = np.zeros(d)
    for j in range(d):
        without = idx[((idx >> j) & 1) == 0]
        phi[j] = np.sum(w[pop[without]] * (v[without | (1 << j)] - v[without]))
    return phi
