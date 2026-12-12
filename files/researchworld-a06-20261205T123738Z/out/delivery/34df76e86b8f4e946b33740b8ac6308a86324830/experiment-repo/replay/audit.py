"""Matched finite-population decision methods; no oracle used at decision time."""
from functools import lru_cache

import numpy as np
from scipy.special import logsumexp
from scipy.stats import hypergeom, t as student


def exceeds(d, R, denominator):
    """Strict finite-panel threshold: 0 if denominator=0, otherwise 1/denominator."""
    return d > 0 if denominator == 0 else denominator*d > R


def support(audit_sum, R, looks, denominator):
    return exceeds(audit_sum-(R-np.asarray(looks)), R, denominator)


def student_bound(x, N, alpha, two_sided=False):
    n = x.shape[-1]
    if not 1 < n < N:
        raise ValueError('prediction SE needs 1<n<N')
    t = student.ppf(1-alpha/(2 if two_sided else 1), n-1)
    return x.mean(axis=-1)-t*x.std(axis=-1, ddof=1)*np.sqrt(N/(n*(N-n)))


def exact_accuracy_interval(R, t, correct, alpha):
    # Invert both tails on the integer number of successes in the full *complement*.
    values, inv = np.unique(correct, return_inverse=True)
    low, high = [], []
    for x in values:
        a, b = int(x), int(x+R-t)
        while a < b:
            m = (a+b)//2
            if hypergeom.sf(x-1, R, m, t) >= alpha/2:
                b = m
            else:
                a = m+1
        low.append(a)
        a, b = int(x), int(x+R-t)
        while a < b:
            m = (a+b+1)//2
            if hypergeom.cdf(x, R, m, t) >= alpha/2:
                a = m
            else:
                b = m-1
        high.append(a)
    return np.asarray(low)[inv], np.asarray(high)[inv]


def nuisance(R, t, b, denom):
    # M is the number of discordants on the whole complement; U is wins.
    M = np.arange(b, R-(t-b)+1, dtype=np.int64)
    U = M//2 if denom == 0 else (denom*M+R)//(2*denom)
    return M, np.minimum(M, U)


def exact_p(R, t, b, W, denom):
    M, U = nuisance(R, t, b, denom)
    if b == 0:
        return 1.
    if W == b+1:
        return 0.
    return float(np.max(hypergeom.sf(W-1, M, U, b)))


@lru_cache(maxsize=None)
def exact_critical(R, t, b, denom, level):
    """Smallest W with supremum-null p<=level, or b+1 (never rejects).

    Monotone in W. Start with a necessary lower cutoff from one of the
    feasible nuisance populations, then *always* check every feasible M.
    """
    if b == 0:
        return 1
    M, U = nuisance(R, t, b, denom)
    # At the largest M, start near the critical W of that simple null.
    # Validate the starting bracket against its actual tail, including equality.
    a, z = max(0, int(hypergeom.isf(level, M[-1], U[-1], b))), b+1
    while a > 0 and hypergeom.sf(a-2, M[-1], U[-1], b) <= level:
        a -= 1
    while a < z:
        if a == b+1 or np.max(hypergeom.sf(a-1, M, U, b)) <= level:
            return a
        a += 1
    return z


def exact_rejections(path, R, looks, denom, level):
    cW = np.cumsum(path == 1, axis=1)
    cB = np.cumsum(path != 0, axis=1)
    certs = []
    for t in looks:
        b = cB[:, t-1]
        levels = np.unique(b)
        crit = {int(bi): exact_critical(R, t, int(bi), denom, level) for bi in levels}
        cutoffs = np.asarray([crit[int(bi)] for bi in b])
        certs.append(cW[:, t-1] >= cutoffs)
    return np.stack(certs, axis=1)


def betting(d, n, N, K, looks, denom, stakes):
    """Compute log e-values at complement threshold; d is selected pair path.

    With D=Y_J-Y_0, X=(1+D)/2. The remaining-mean correction in D
    coordinates is prior-adjusted threshold total / remaining row count.
    Audit products always condition on the observed search outcomes.
    """
    R = N-n
    tau_total = 0 if denom == 0 else R/denom
    prior_d = np.cumsum(d, axis=1, dtype=np.int32)-d
    search_sum = prior_d[:, n:n+1]
    rem = np.clip((search_sum + tau_total - prior_d)/(N-np.arange(d.shape[1])), -1, 1)
    residual = (d-rem)/2
    looks = np.asarray(looks)
    S = np.empty((len(d), len(stakes)))
    A = np.zeros((len(d), len(looks)+1, len(stakes)))
    for l, lam in enumerate(stakes):
        terms = np.log1p(lam*residual)
        S[:, l] = terms[:, :n].sum(axis=1)-np.log(K)
        acu = np.cumsum(terms[:, n:], axis=1)
        A[:, 1:, l] = acu[:, looks-1]
    raw_a = logsumexp(A, axis=2)-np.log(len(stakes))
    full = logsumexp(A+S[:, None, :], axis=2)-np.log(len(stakes))
    hybrid = np.logaddexp(raw_a, full)-np.log(2.)
    return raw_a, hybrid, full, S


def first_time(cert, looks):
    """Sentinel -1: no certificate by cap; column 0 may certify at search lock."""
    return np.where(cert.any(axis=1), np.asarray(looks)[cert.argmax(axis=1)], -1).astype(np.int16)


METHODS = ('naive', 'reuse_t', 'search_only', 'audit', 'hybrid', 'pooled',
           'exact_group', 'exact_fixed')
SEQUENTIAL = ('audit', 'hybrid', 'pooled', 'exact_group')


def decisions(d, winner, n, N, K, looks, denom, stakes, alpha):
    R = N-n
    look0 = [0, *looks]
    zero = winner == 0
    diff = d[:, n:]
    a_s = np.column_stack([np.zeros(len(d), dtype=np.int32), np.cumsum(diff, axis=1)[:, np.asarray(looks)-1]])
    det = support(a_s, R, look0, denom)
    logA, logH, logF, S = betting(d, n, N, K, looks, denom, stakes)
    threshold = -np.log(alpha)
    first = {}
    naive = exceeds(d[:, :n].sum(axis=1), n, denom)
    adj_t = student_bound(d[:, :n], N, alpha)
    first['naive'] = np.where(naive & ~zero, 0, -1).astype(np.int16)
    first['reuse_t'] = np.where((adj_t > (0 if denom == 0 else 1/denom)) & ~zero, 0, -1).astype(np.int16)
    first['search_only'] = np.where((logF[:, 0] > threshold) & ~zero, 0, -1).astype(np.int16)
    for method, v in (('audit', logA), ('hybrid', logH), ('pooled', logF)):
        first[method] = first_time(((v > threshold) | det) & ~zero[:, None], look0)
    alpha_spend = alpha/len(looks)
    rej = exact_rejections(diff, R, looks, denom, alpha_spend)
    first['exact_group'] = first_time((rej | det[:, 1:]) & ~zero[:, None], looks)
    fixed = exact_rejections(diff, R, [looks[-1]], denom, alpha)[:, 0]
    first['exact_fixed'] = np.where((fixed | det[:, -1]) & ~zero, looks[-1], -1).astype(np.int16)
    return first, logA, logH, logF, S, adj_t


def costs(first, zero, method, cap):
    if method in ('naive', 'reuse_t', 'search_only'):
        return np.zeros(len(first), dtype=np.int16)
    if method == 'exact_fixed':
        return np.where(zero, 0, cap).astype(np.int16)
    return np.where(zero, 0, np.where((first >= 0) & (first <= cap), first, cap)).astype(np.int16)
