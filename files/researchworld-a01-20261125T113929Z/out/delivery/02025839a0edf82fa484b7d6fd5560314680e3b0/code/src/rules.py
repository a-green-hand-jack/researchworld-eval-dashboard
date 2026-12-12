"""Aggregation rules (models x tasks score matrix -> ranking).

A rule is a tuple:
  ('pm', p)   power mean M_p of the task scores (p=1 mean, 0 geometric, <0 harmonic-like, -inf min),
              scores floored at EPS_G inside the rule when p <= 0
  ('q', k)    k-th largest task score (k=1 max, k=ceil(n/2) median for odd n, k=n min)
  ('borda',)  mean-rank / Borda: points = #models beaten per task (ties count 1/2)
  ('copeland',) pairwise majority over tasks (ties 1/2)
Rank of a model = 1 + #{others with aggregate >= its own}  (ties against the model).
"""
import numpy as np
from scipy.stats import rankdata

EPS_G = 0.01


def pm(X, p):
    X = np.asarray(X, float)
    if p == 1:
        return X.mean(-1)
    Xc = np.maximum(X, EPS_G) if p <= 0 else X
    if p == 0:
        return np.exp(np.log(Xc).mean(-1))
    if np.isneginf(p):
        return X.min(-1)
    return np.mean(Xc ** p, -1) ** (1.0 / p)


def kth_largest(X, k):
    X = np.asarray(X, float)
    return -np.partition(-X, k - 1, axis=-1)[..., k - 1]


def borda_points(S):
    """Borda points, ties half. S: M x n."""
    return np.sum(np.apply_along_axis(lambda c: rankdata(c, method="average") - 1.0, 0, S), 1)


def pairwise_W(S):
    """W[i,k] = sum_j sign(S_ij - S_kj) as int8, diagonal 0."""
    M = S.shape[0]
    W = np.zeros((M, M), np.int8)
    for i in range(M):
        W[i] = np.sign(S[i][None, :] - S).sum(1)
    np.fill_diagonal(W, 0)
    return W


def copeland_from_W(W):
    M = W.shape[0]
    return (W > 0).sum(1) + 0.5 * ((W == 0).sum(1) - 1)


def aggregate(S, rule):
    """Aggregate scores of all rows of S under a rule."""
    kind = rule[0]
    if kind == "pm":
        return pm(S, rule[1])
    if kind == "wm":                      # weighted mean, weights in rule[1] (tuple, sums to 1)
        return np.asarray(S, float) @ np.asarray(rule[1], float)
    if kind == "q":
        return kth_largest(S, rule[1])
    if kind == "borda":
        return borda_points(S)
    if kind == "copeland":
        return copeland_from_W(pairwise_W(S))
    raise ValueError(rule)


def rank_of(agg, t):
    """1 + number of other models with aggregate >= target's (ties against target)."""
    a = np.asarray(agg)
    return 1 + int(np.sum(np.delete(a, t) >= a[t]))


def rule_name(rule):
    if rule[0] == "pm":
        p = rule[1]
        return "mean" if p == 1 else "geomean" if p == 0 else "min" if np.isneginf(p) else f"pm{p:g}"
    if rule[0] == "wm":
        return "official"
    if rule[0] == "q":
        return f"q{rule[1]}"
    return rule[0]


def pair_pts(v):
    """Copeland points from a pairwise margin v = sum_j sign(own - other)."""
    return np.where(v > 0, 1.0, np.where(v == 0, 0.5, 0.0))


def copeland_after(W, C, S, t, x):
    """Copeland scores of all models after row t of S is replaced by x, using the cached W / C of S."""
    wn = np.sign(x[None, :] - S).sum(1).astype(float)      # t vs i
    wn[t] = 0
    Cn = C.copy()
    old = pair_pts(W[:, t].astype(float))
    new = pair_pts(-wn)
    Cn = Cn - old + new
    Cn[t] = pair_pts(wn).sum() - 0.5 * 0 - pair_pts(np.array([0.0]))[0]   # exclude self pair (counted as .5 in sum)
    return Cn
