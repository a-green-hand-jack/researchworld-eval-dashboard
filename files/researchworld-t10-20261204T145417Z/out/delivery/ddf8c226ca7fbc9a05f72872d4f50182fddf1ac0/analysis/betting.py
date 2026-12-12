"""Raw and hard finite-population PPI betting; finite-cohort Wald analogues."""
import math

from numba import njit
import numpy as np
from scipy.special import ndtri


@njit(cache=True, nogil=True)
def stakes(z, alpha):
    n = len(z)
    past = np.zeros(n)
    lam = np.empty(n)
    s, ss = 0., 0.
    multiplier = 2*math.log(2/alpha)/n
    for j in range(n):
        past[j] = s
        mu = (0.5+s)/(j+1)
        # sum_i (z_i-mu)^2 around the current shrunken prefix mean, i < j.
        var = (0.25 + max(0., ss-2*mu*s+j*mu*mu))/(j+1)
        lam[j] = math.sqrt(multiplier/var)
        s += z[j]
        ss += z[j]*z[j]
    return past, lam


@njit(cache=True, nogil=True)
def rejects(M, z, past, lam, ztotal, limit, upper):
    # upper=True uses the negative bettor; its capital increases in the candidate mean.
    capital = 1.
    for j in range(len(z)):
        r = max(0., min(1., (ztotal-past[j])/(M-j)))
        if upper:
            bet = min(lam[j], 0.5/(1.-r)) if r < 1. else lam[j]
            capital *= 1. - bet*(z[j]-r)
        else:
            bet = min(lam[j], 0.5/r) if r > 0. else lam[j]
            capital *= 1. + bet*(z[j]-r)
        if capital >= limit:
            return True
    return False


@njit(cache=True, nogil=True)
def betting_one(M, score_sum, y, score, alpha):
    z = (1.+y-score)/2.
    past, lam = stakes(z, alpha)
    lo = int(y.sum())
    hi = lo+M-len(y)
    shift = M-score_sum
    limit = (2./alpha)*(1.+2e-12)  # conservative near a floating-point tie
    a, b = lo-1, hi+1
    while b-a > 1:
        mid = (a+b)//2
        if rejects(M, z, past, lam, (mid+shift)/2., limit, False):
            a = mid
        else:
            b = mid
    L = b
    a, b = lo-1, hi+1
    while b-a > 1:
        mid = (a+b)//2
        if rejects(M, z, past, lam, (mid+shift)/2., limit, True):
            b = mid
        else:
            a = mid
    U = a
    if L > U:
        return lo, hi, True
    return L, U, False


@njit(cache=True, nogil=True)
def betting_batch(M, score_sum, y, score, alpha):
    result = np.empty((len(y), 2), dtype=np.int64)
    failed = np.empty(len(y), dtype=np.bool_)
    for i in range(len(y)):
        lo, hi, fail = betting_one(M, score_sum, y[i], score[i], alpha)
        result[i, 0], result[i, 1], failed[i] = lo, hi, fail
    return result, failed


def wald(M, score_mean, y, score, alpha, fitted):
    n = y.shape[1]
    alpha_quantile = ndtri(1-alpha/2)
    if fitted:
        z = score - score.mean(axis=1, keepdims=True)
        product = np.sum(z*(y-y.mean(axis=1, keepdims=True)), axis=1)
        square = np.sum(z*z, axis=1)
        # Constant predictor contributes no control variate: default to slope zero.
        nonzero = np.any(score != score[:, :1], axis=1)
        lam = np.divide(product, square, out=np.zeros(len(y)), where=nonzero)
    else:
        lam = np.ones(len(y))
    residual = y - lam[:, None]*score
    mu = residual.mean(axis=1) + lam*score_mean
    se = np.sqrt((1-n/M)/n)*np.std(residual, axis=1, ddof=1)
    lo = np.sum(y, axis=1)/M
    hi = lo+(M-n)/M
    # Project both endpoints onto the label-compatible interval, even if disjoint.
    return np.column_stack((np.clip(mu-alpha_quantile*se, lo, hi),
                            np.clip(mu+alpha_quantile*se, lo, hi))), lam
