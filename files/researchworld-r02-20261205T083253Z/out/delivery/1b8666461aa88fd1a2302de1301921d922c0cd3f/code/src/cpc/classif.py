"""Classifier-conformal baselines on a softmax vector with a one-hot label: LAC, APS, RAPS, and the simplex scores evaluated at vertices."""
import numpy as np
from . import scores as S
from .methods import conformal_quantile

def class_scores(P, kind, U=None, lam=0.0, kreg=1):
    """(n, D) matrix of nonconformity scores s(x, c) for every candidate class c."""
    n, D = P.shape
    if kind == "LAC": return 1 - P
    order = np.argsort(-P, 1); Ps = np.take_along_axis(P, order, 1); cs = np.cumsum(Ps, 1)
    rank = np.empty_like(order); np.put_along_axis(rank, order, np.arange(D)[None].repeat(n, 0), 1)     # 0-indexed rank of each class
    before = np.take_along_axis(cs - Ps, rank, 1)                                                          # mass strictly ahead of c
    s = before + U[:, None] * P
    if kind == "RAPS": s = s + lam * np.maximum(rank + 1 - kreg, 0)
    return s
def simplex_vertex_scores(P, name, eps=1e-3):
    n, D = P.shape; E = np.eye(D)
    return np.stack([S.SCORES[name](E[c][None].repeat(n, 0), P, eps=eps) for c in range(D)], 1)

def ece(P, y, bins=15):
    conf = P.max(1); pred = P.argmax(1); acc = (pred == y).astype(float); e = 0.0
    edges = np.linspace(0, 1, bins + 1)
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any(): e += m.mean() * abs(acc[m].mean() - conf[m].mean())
    return e

def conformal_sets(sc_cal_true, sc_test_all, alpha):
    q = conformal_quantile(sc_cal_true, alpha); return sc_test_all <= q
