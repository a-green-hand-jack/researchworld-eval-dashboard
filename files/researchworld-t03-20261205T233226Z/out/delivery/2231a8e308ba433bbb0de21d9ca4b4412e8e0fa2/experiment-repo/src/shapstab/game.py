"""Interventional value function with a fixed background and exact Shapley values from the full table.

Coalition S is stored as a bitmask: bit i set <=> feature i in S. v[S] = mean_k f(x_S, B_k,S^c).
"""
import numpy as np
from math import factorial


def popcount(n, d):
    pc = np.zeros(1 << d, dtype=np.int8)
    for i in range(d):
        pc += ((np.arange(1 << d) >> i) & 1).astype(np.int8)
    return pc


def value_table(predict, x, B, chunk_rows=600_000):
    """All 2^d coalition values for instance x against background B (K, d). Returns float64 (2^d,)."""
    K, d = B.shape
    nS = 1 << d
    v = np.empty(nS)
    per = max(1, chunk_rows // K)
    bits = (1 << np.arange(d))
    for s in range(0, nS, per):
        idx = np.arange(s, min(nS, s + per))
        M = (idx[:, None] & bits[None, :]) > 0                     # (m, d) membership
        rows = np.where(M[:, None, :], x[None, None, :], B[None, :, :]).reshape(-1, d)
        v[idx] = predict(rows).reshape(len(idx), K).mean(1)
    return v


def exact_shapley(v, d, pc=None):
    if pc is None:
        pc = popcount(d, d)
    w = np.array([factorial(s) * factorial(d - s - 1) / factorial(d) for s in range(d)])
    phi = np.zeros(d)
    for i in range(d):
        v3 = v.reshape(-1, 2, 1 << i)
        pc3 = pc.reshape(-1, 2, 1 << i)[:, 0, :]
        phi[i] = ((v3[:, 1, :] - v3[:, 0, :]) * w[pc3]).sum()
    return phi
