"""Aggregation rules: each maps a score matrix S (M models x n tasks, higher is better) to M rule scores.

Rank-based rules use fractional tie credit (a tie counts one half / is split equally).
"first place" always means: rule score >= every rival's rule score (ties favour the target).
"""
import numpy as np

EPS = 1e-6  # smallest "strict improvement" used when a rival must be beaten, not tied (points)

RULE_NAMES = ["mean", "zmean", "median", "min", "borda", "plurality", "copeland"]


def os_rank(rule, n):
    """1-indexed position r of the r-th smallest score used by an order-statistic rule."""
    if rule == "min":
        return 1
    if rule == "median":  # lower median for even n
        return (n + 1) // 2
    if rule == "max":
        return n
    if rule.startswith("os"):  # 'os<r>'
        return int(rule[2:])
    raise ValueError(rule)


def is_os(rule):
    return rule in ("min", "median", "max") or (rule.startswith("os") and rule[2:].isdigit())


def zweights(S):
    """Weights of the standardised mean: 1/sd of each task over all models."""
    sd = S.std(axis=0, ddof=0)
    return 1.0 / np.maximum(sd, 1e-12)


def pair_credit(S):
    """C[a, b, t] = 1 if model a beats b on t, 0.5 on tie, 0 otherwise (diagonal set to 0)."""
    d = S[:, None, :] - S[None, :, :]
    C = (d > 0).astype(float) + 0.5 * (d == 0)
    idx = np.arange(S.shape[0])
    C[idx, idx, :] = 0.0
    return C


def plurality_credit(S):
    """Credit per task: 1/|argmax set| to every model attaining the task maximum."""
    top = S.max(axis=0, keepdims=True)
    at = (S == top).astype(float)
    return at / at.sum(axis=0, keepdims=True)


def rule_scores(rule, S, w=None):
    """Rule score of every model (vector of length M)."""
    M, n = S.shape
    if rule == "mean":
        return S.mean(axis=1)
    if rule == "zmean":
        w = zweights(S) if w is None else w
        return (S * w).sum(axis=1)
    if is_os(rule):
        r = os_rank(rule, n)
        return np.sort(S, axis=1)[:, r - 1]
    if rule == "borda":
        return pair_credit(S).sum(axis=(1, 2))
    if rule == "plurality":
        return plurality_credit(S).sum(axis=1)
    if rule == "copeland":
        C = pair_credit(S).sum(axis=2)  # tasks won (with halves) by a against b
        n_ = S.shape[1]
        pw = (C > n_ / 2).astype(float) + 0.5 * (C == n_ / 2)
        np.fill_diagonal(pw, 0.0)
        return pw.sum(axis=1)
    raise ValueError(rule)


def is_first(rule, S, m, w=None, tol=1e-9):
    s = rule_scores(rule, S, w)
    return bool(s[m] >= np.delete(s, m).max() - tol)
