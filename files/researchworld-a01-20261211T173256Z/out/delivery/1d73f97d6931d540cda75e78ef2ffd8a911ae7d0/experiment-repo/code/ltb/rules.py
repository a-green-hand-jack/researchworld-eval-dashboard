"""Aggregation rules on a score matrix S (N models x m tasks, higher is better) and the "is model t strictly first" test.
Conventions (fixed once, used by solvers and by the independent verification):
  * "first" = strictly first in the rule's own aggregate / count (ties lose); score gains carry an infinitesimal margin EPS.
  * task-level ties give half credit in the rank-based rules (HELM's mean win rate does the same).
  * median := the (m//2+1)-th largest task score (the lower median when m is even); min := the m-th largest.
"""
import numpy as np

EPS = 1e-6          # margin (score points) by which t must exceed a rival on a task / an aggregate


def median_rank(m):
    return m // 2 + 1


def agg_lin(S, a):
    return S @ a


def agg_quantile(S, r):
    """r-th largest score per row (r=1: max, r=m: min)."""
    return np.sort(S, axis=1)[:, -r]


def win_credits(S):
    """Per-task win credit of every model: #models strictly below + 0.5 * #ties (excluding itself). Returns N x m."""
    N, m = S.shape
    out = np.empty((N, m))
    for j in range(m):
        x = S[:, j]; xs = np.sort(x)
        lo = np.searchsorted(xs, x, side="left"); hi = np.searchsorted(xs, x, side="right")
        out[:, j] = lo + 0.5 * (hi - lo - 1)
    return out


def agg_borda(S):
    """Total win credit (= mean rank up to affine map = HELM mean win rate times m(N-1))."""
    return win_credits(S).sum(axis=1)


def task_winners(S):
    """N x m 0/1 matrix, ties for the maximum split evenly (credit 1/#tied)."""
    mx = S.max(axis=0, keepdims=True); hit = (S == mx).astype(float)
    return hit / hit.sum(axis=0, keepdims=True)


def agg_plurality(S):
    return task_winners(S).sum(axis=1)


def agg_copeland(S, chunk=256):
    """Copeland score: sum over opponents of 1 (majority of tasks), 0.5 (exact split), 0."""
    N, m = S.shape
    out = np.zeros(N)
    for i in range(0, N, chunk):
        blk = S[i:i + chunk]
        cmp_ = (blk[:, None, :] > S[None, :, :]).sum(-1) + 0.5 * (blk[:, None, :] == S[None, :, :]).sum(-1)
        pw = np.where(cmp_ > m / 2 + 1e-9, 1.0, np.where(np.abs(cmp_ - m / 2) < 1e-9, 0.5, 0.0))
        for k in range(blk.shape[0]):
            pw[k, i + k] = 0.0
        out[i:i + chunk] = pw.sum(1)
    return out


def aggregate(rule, S, **kw):
    """rule in {'mean','lin','median','min','quantile','borda','plurality','copeland'}; larger is better."""
    N, m = S.shape
    if rule == "mean":
        return S.mean(axis=1)
    if rule == "lin":
        return agg_lin(S, kw["a"])
    if rule == "median":
        return agg_quantile(S, median_rank(m))
    if rule == "min":
        return agg_quantile(S, m)
    if rule == "quantile":
        return agg_quantile(S, kw["r"])
    if rule == "geomean":
        return np.log(np.maximum(S, 1e-9)).mean(axis=1)
    if rule == "borda":
        return agg_borda(S)
    if rule == "plurality":
        return agg_plurality(S)
    if rule == "copeland":
        return agg_copeland(S)
    raise ValueError(rule)


def is_first(rule, S, t, strict_margin=0.0, **kw):
    """True iff model t is strictly first under `rule` (aggregate(t) > aggregate(every other) + strict_margin)."""
    A = aggregate(rule, S, **kw)
    others = np.delete(A, t)
    return bool(A[t] > others.max() + strict_margin)
