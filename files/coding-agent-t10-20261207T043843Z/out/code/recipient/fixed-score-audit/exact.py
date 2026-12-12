"""Finite-frame exact inference. Tails use the order statistic of sampled ranks."""
from functools import lru_cache
import numpy as np
from scipy.special import gammaln
from scipy.stats import gamma

ALPHA = .05
GUARD = 1e-8  # outward tolerance in cost units (not a certified error bound)

@lru_cache(maxsize=100)
def lf(m):
    return gammaln(np.arange(m+1, dtype=float)+1)

@lru_cache(maxsize=18000)
def increments(m, n, x):
    """Costs for one downward step at a time, from m-n+x to x."""
    if not x:
        return np.zeros(m-n)
    f = lf(m)
    t = np.arange(x, m-n+x+1)
    logmass = f[t-1]-f[t-x] + f[m-t]-f[m-t-n+x]
    accum = np.logaddexp.accumulate(logmass)
    return np.diff(accum)[::-1]  # descending steps: log F(K)-log F(K-1)


def steps(a, cutoff):
    # Sorting is exact for convex costs, otherwise gives an outward relaxation.
    return np.searchsorted(np.cumsum(np.sort(a)), cutoff+GUARD, side='right')

@lru_cache(maxsize=30000)
def one_lower(m, n, x, cutoff):
    return m-n+x - steps(increments(m,n,x), cutoff)

@lru_cache(maxsize=32)
def cuts(active, alpha=ALPHA):
    return gamma.isf(alpha/2, active), -np.log(-np.expm1(np.log1p(-alpha/2)/active))


def lower(m, n, x, fisher=True, alpha=ALPHA):
    triples = [(int(a),int(b),int(c)) for a,b,c in zip(m,n,x) if b]
    if not triples:
        return 0
    cf, cs = cuts(len(triples), alpha)
    if len(triples)==1 or not fisher:
        return sum(one_lower(a,b,c,cs) for a,b,c in triples)
    costs = np.concatenate([increments(a,b,c) for a,b,c in triples])
    return sum(a-b+c for a,b,c in triples) - steps(costs, cf)


def project(m, n, x, fisher=True, alpha=ALPHA):
    lo, hi = lower(m,n,x,fisher,alpha), sum(m)-lower(m,n,n-x,fisher,alpha)
    if lo > hi:
        # Conservative and explicitly observable in the run record.
        return sum(x), sum(m-n+x), True
    return lo,hi,False


def rectifier(m,n,fp,fn,pred_count):
    c = -np.log(ALPHA/4)
    fp_l,fn_l = [one_lower(m,n,z,c) for z in (fp,fn)]
    fp_u,fn_u = [m-one_lower(m,n,n-z,c) for z in (fp,fn)]
    return pred_count-fp_u+fn_l, pred_count-fp_l+fn_u
