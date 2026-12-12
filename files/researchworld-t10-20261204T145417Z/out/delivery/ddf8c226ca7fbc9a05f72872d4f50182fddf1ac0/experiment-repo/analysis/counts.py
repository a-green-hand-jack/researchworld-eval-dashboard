"""Fixed-cohort binary prevalence by conditional inversion and marginal bounds.

Integer scores and exact no-hit cutoffs; positive hypergeometric recurrences.
Search only prunes boxes with no possibly accepted allocation. Output is a hull.
"""
from functools import lru_cache
from math import comb

from numba import njit
import numpy as np


PRIORITY = 0
HALF = 1
EQUAL = 2
CENTERED = 3
TOL = 2e-12  # absolute probability; liberal at floating-point equality, never aggressive


def miss_numerator(M, m, d):
    return comb(M-d, m) if M-d >= m else 0


@lru_cache(maxsize=4096)
def max_missed(M, m, denominator):
    """Largest d with zero-hit probability strictly greater than 1/denominator."""
    den = comb(M, m)
    lo, hi = 0, M + 1
    while hi-lo > 1:
        mid = (lo+hi)//2
        if denominator*miss_numerator(M, m, mid) > den:
            lo = mid
        else:
            hi = mid
    return lo


@njit(cache=True, nogil=True)
def hg_table(M, m):
    """[pmf, inclusive CDF, inclusive SF] as a function of gold total and sample count."""
    H = np.zeros((3, M+1, m+1))
    for k in range(M+1):
        a, b = max(0, m-M+k), min(m, k)
        mode = min(b, max(a, ((m+1)*(k+1))//(M+2)))
        H[0, k, mode] = 1.
        for j in range(mode, b):
            H[0, k, j+1] = H[0, k, j]*((k-j)*(m-j))/((j+1)*(M-k-m+j+1))
        for j in range(mode, a, -1):
            H[0, k, j-1] = H[0, k, j]*(j*(M-k-m+j))/((k-j+1)*(m-j+1))
        norm = 0.
        for j in range(a, b+1):
            norm += H[0, k, j]
        p = 0.
        for j in range(a, b+1):
            H[0, k, j] /= norm
            p += H[0, k, j]
            H[1, k, j] = p
        p = 0.
        for j in range(b, a-1, -1):
            p += H[0, k, j]
            H[2, k, j] = p
        H[1, k, b:] = 1.
        H[2, k, :a+1] = 1.
    return H


@njit(cache=True, nogil=True)
def tail(h0, h1, k0, k1, w0, w1, w, upper):
    m0, m1 = h0.shape[2]-1, h1.shape[2]-1
    # Convolve by summing over the less-audited stratum.
    if m0 > m1:
        h0, h1 = h1, h0
        m0, m1 = m1, m0
        k0, k1 = k1, k0
        w0, w1 = w1, w0
    if w1 == 0:  # both unaudited
        return 1. if (w <= 0 if upper else w >= 0) else 0.
    a = max(0, m0-(h0.shape[1]-1)+k0)
    b = min(m0, k0)
    p = 0.
    if upper:
        for i in range(a, b+1):
            j = (w-w0*i+w1-1)//w1
            if j <= 0:
                p += h0[0, k0, i]
            elif j <= m1:
                p += h0[0, k0, i]*h1[2, k1, j]
    else:
        for i in range(a, b+1):
            j = (w-w0*i)//w1
            if j >= m1:
                p += h0[0, k0, i]
            elif j >= 0:
                p += h0[0, k0, i]*h1[1, k1, j]
    return p


@njit(cache=True, nogil=True)
def qclean(h0, h1, k0, k1):
    return h0[0, k0, 0]*h1[0, k1, h1.shape[2]-1]


@njit(cache=True, nogil=True)
def can_accept(mode, h0, h1, a, b, c, d, w0, w1, B0, B1, w, wstar,
               tmin, tmax, cleanlo, cleanhi, alpha, leaf):
    # Box: a <= k0 <= b, c <= k1 <= d; tmin/tmax also honor the requested sum bound.
    # Use slack in pruning in addition to the conservative leaf test.
    tol = TOL if leaf else 4*TOL
    if mode == CENTERED:
        if B0 == B1:
            mean_min, mean_max = B0*tmin, B0*tmax
        else:
            mean_min, mean_max = B0*a+B1*c, B0*b+B1*d
        if mean_min > w:
            p = (tail(h0, h1, a, c, w0, w1, w, False) +
                 tail(h0, h1, b, d, w0, w1, 2*mean_min-w, True))
        elif mean_max < w:
            p = (tail(h0, h1, b, d, w0, w1, w, True) +
                 tail(h0, h1, a, c, w0, w1, 2*mean_max-w, False))
        else:
            return True  # the bound 1; exactly 1 at a leaf with W equal to its mean
        return p > alpha-tol
    adj_l = 0.
    adj_u = 0.
    if mode != EQUAL:
        # L/U - q I > (alpha-Cq)/2. Maximize C over the candidate sum range,
        # then use a minimum q for negative coefficients and maximum q for positive.
        C2 = 0.5 if (tmin < cleanlo or tmax > cleanhi) else 0.
        coef_l = C2 - (1. if wstar <= w else 0.)
        coef_u = C2 - (1. if wstar >= w else 0.)
        if coef_l != 0. or coef_u != 0.:
            qmin = qclean(h0, h1, b, c)
            qmax = qmin if leaf else qclean(h0, h1, a, d)
            adj_l = coef_l * (qmin if coef_l < 0. else qmax)
            adj_u = coef_u * (qmin if coef_u < 0. else qmax)
    threshold = alpha/2 - tol
    if tail(h0, h1, a, c, w0, w1, w, False)+adj_l <= threshold:
        return False
    return tail(h0, h1, b, d, w0, w1, w, True)+adj_u > threshold


@njit(cache=True, nogil=True)
def weights(M0, M1, m0, m1):
    if m0 > 0 and m1 > 0:
        return M0*m1, M1*m0, m0*m1, m0*m1
    if m0 > 0:
        return M0, 0, m0, 0
    if m1 > 0:
        return 0, M1, 0, m1
    return 0, 0, 0, 0


@njit(cache=True, nogil=True)
def extremum(h0, h1, mode, x0, x1, cleanlo, cleanhi, alpha, maximize):
    M0, M1, m0, m1 = h0.shape[1]-1, h1.shape[1]-1, h0.shape[2]-1, h1.shape[2]-1
    w0, w1, B0, B1 = weights(M0, M1, m0, m1)
    w, wstar = w0*x0+w1*x1, w1*m1
    cap0, cap1 = M0-m0+x0, M1-m1+x1
    initial = -1 if maximize else M0+M1+1
    best = initial
    # A plug-in allocation only gives a starting incumbent, never a stopping rule.
    k0 = min(cap0, max(x0, (M0*x0+m0//2)//m0)) if m0 else (x0+cap0)//2
    k1 = min(cap1, max(x1, (M1*x1+m1//2)//m1)) if m1 else (x1+cap1)//2
    if can_accept(mode, h0, h1, k0, k0, k1, k1, w0, w1, B0, B1, w, wstar,
                  k0+k1, k0+k1, cleanlo, cleanhi, alpha, True):
        best = k0+k1
    # Each split halves one side, so stack depth is logarithmic in M0 and M1.
    stack = np.empty((128, 4), dtype=np.int64)
    stack[0, 0], stack[0, 1], stack[0, 2], stack[0, 3] = x0, cap0, x1, cap1
    top = 1
    while top:
        top -= 1
        a, b, c, d = stack[top, 0], stack[top, 1], stack[top, 2], stack[top, 3]
        if maximize:
            a, c = max(a, best+1-d), max(c, best+1-b)
            if a > b or c > d:
                continue
            tmin, tmax = max(a+c, best+1), b+d
        else:
            b, d = min(b, best-1-c), min(d, best-1-a)
            if a > b or c > d:
                continue
            tmin, tmax = a+c, min(b+d, best-1)
        leaf = a == b and c == d
        if not can_accept(mode, h0, h1, a, b, c, d, w0, w1, B0, B1, w, wstar,
                          tmin, tmax, cleanlo, cleanhi, alpha, leaf):
            continue
        if leaf:
            best = a+c
            continue
        # Highest corner first for maximization and lowest first for minimization.
        L, H = (top, top+1) if maximize else (top+1, top)
        if b-a >= d-c:
            j = (a+b)//2
            stack[L, 0], stack[L, 1], stack[L, 2], stack[L, 3] = a, j, c, d
            stack[H, 0], stack[H, 1], stack[H, 2], stack[H, 3] = j+1, b, c, d
        else:
            j = (c+d)//2
            stack[L, 0], stack[L, 1], stack[L, 2], stack[L, 3] = a, b, c, j
            stack[H, 0], stack[H, 1], stack[H, 2], stack[H, 3] = a, b, j+1, d
        top += 2
    return best if best != initial else -1


@njit(cache=True, nogil=True)
def solve_batch(h0, h1, values, cutoffs, alpha):
    M0, M1, m0, m1 = h0.shape[1]-1, h1.shape[1]-1, h0.shape[2]-1, h1.shape[2]-1
    out = np.empty((len(values), 4, 2), dtype=np.int64)
    failed = np.zeros((len(values), 4), dtype=np.bool_)
    for i in range(len(values)):
        x0, x1 = values[i, 0], values[i, 1]
        for mode in range(4):
            if mode <= HALF:
                l, u = cutoffs[mode, 0], cutoffs[mode, 1]
                if x0 == 0 and x1 == m1:
                    out[i, mode, 0], out[i, mode, 1] = l, u
                    continue
            else:
                l, u = 0, M0+M1
            lo = extremum(h0, h1, mode, x0, x1, l, u, alpha, False)
            hi = extremum(h0, h1, mode, x0, x1, l, u, alpha, True)
            if lo == -1 or hi == -1:
                failed[i, mode] = True
                lo, hi = x0+x1, x0+x1+M0+M1-m0-m1
            out[i, mode, 0], out[i, mode, 1] = lo, hi
    return out, failed


def clean_cutoffs(M0, M1, m0, m1):
    return np.array([(M1-max_missed(M1, m1, d), M1+max_missed(M0, m0, d))
                     for d in (20, 40)], dtype=np.int64)


@lru_cache(maxsize=32768)
def hg_invert(M, m, x, denominator, upper_only=False):
    """Exact integer inversion with one-sided tail probability 1/denominator."""
    den = comb(M, m)

    def significant(k, upper):
        a, b = max(0, m-M+k), min(k, m)
        vals = range(max(a, x), b+1) if upper else range(a, min(b, x)+1)
        num = sum(comb(k, j)*comb(M-k, m-j) for j in vals)
        return denominator*num <= den

    low, high = x, x + M - m
    lo = low
    if not upper_only:
        a, b = low-1, high  # high is guaranteed not rejected by the upper tail
        while b-a > 1:
            k = (a+b)//2
            if significant(k, True):
                a = k
            else:
                b = k
        lo = b
    a, b = low, high+1  # low is guaranteed not rejected by the lower tail
    while b-a > 1:
        k = (a+b)//2
        if significant(k, False):
            b = k
        else:
            a = k
    return lo, a


def disagreement(M0, M1, m0, m1, x0, x1):
    a, b = x0, m1-x1
    _, U = hg_invert(M0+M1, m0+m1, a+b, 20, upper_only=True)
    return (M1+a-min(b+M1-m1, U-a), M1+min(a+M0-m0, U-b)-b)


def bonferroni(M0, M1, m0, m1, x0, x1):
    # Each of two directional tails in each of two strata gets alpha/4.
    l0, u0 = hg_invert(M0, m0, x0, 80)
    l1, u1 = hg_invert(M1, m1, x1, 80)
    return l0+l1, u0+u1
