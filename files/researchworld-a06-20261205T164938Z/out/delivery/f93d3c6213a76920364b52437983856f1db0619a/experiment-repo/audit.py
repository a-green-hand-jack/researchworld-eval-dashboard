"""Audit sampling and intervals. None of the report functions take complete V outcomes."""
from functools import lru_cache
from fractions import Fraction

import numpy as np
from scipy.stats import beta, hypergeom

ALPHA = .05
FRACTIONS = tuple(map(Fraction, ('1/4','1/2','3/4','7/8','15/16')))
THRESHOLD_DENOMS = (0, 2)  # numerators over 100
METHODS = ('direct_srs', 'paired_srs', 'poststrat_srs', 'allocated')


def budget_ladder(M):
    return sorted({m for m in (128, 256, *(round(M * f) for f in FRACTIONS)) if 2 <= m < M})


def allocation(M, B, m):
    """Proportional with nearest-even integer rounding, positive and capped if feasible."""
    if not 0 <= B <= M or not 0 <= m <= M:
        raise ValueError('bad allocation sizes')
    if B==0 or B==M or m==0:
        return (m if B==0 else 0, m if B==M else 0)
    if m==1:
        m1 = int(2*B > M)
    else:
        m1 = min(B, m-1, max(1, m-(M-B), round(Fraction(m*B, M))))
    return m-m1, m1


def sample_paths(b, draws):
    """One fresh permutation; restriction to each stratum gives independent uniform paths.

    Draws and allocation are defined before retrieving any winner outcome. All SRS
    methods share their sample; restricting one permutation couples the two designs
    without altering either marginal law.
    """
    perm = draws.permutation(len(b))
    return perm, perm[b[perm]==0], perm[b[perm]==1]


@lru_cache(maxsize=4096)
def hg_table(M,m,alpha=ALPHA):
    """Return integer population-count endpoints for each sample success count.

    Feasible counts for observed x are x..M-m+x. Reject strictly below
    alpha/2 (relative roundoff guard only, in the conservative direction).
    Uses separate monotone searches for both tails; no normal approximation.
    """
    if not 0 <= m <= M or not 0 < alpha < 1:
        raise ValueError('invalid hypergeometric parameters')
    xs = np.arange(m+1,dtype=np.int64)
    if m == 0 or m == M:
        return xs, xs+M-m
    cutoff = alpha/2 * (1-32*np.finfo(float).eps)
    lo,hi = xs.copy(),xs+M-m
    while np.any(lo < hi):
        mid = (lo+hi)//2
        rejected = hypergeom.sf(xs-1,M,mid,m) < cutoff
        lo = np.where(rejected,mid+1,lo)
        hi = np.where(rejected,hi,mid)
    lower = lo
    lo,hi = xs.copy(),xs+M-m
    while np.any(lo < hi):
        mid = (lo+hi+1)//2
        rejected = hypergeom.cdf(xs,M,mid,m) < cutoff
        lo = np.where(rejected,lo,mid)
        hi = np.where(rejected,mid-1,hi)
    return lower,lo


def hg_count(M,m,x,alpha=ALPHA):
    if not 0 <= x <= m:
        raise ValueError('invalid sample count')
    lo,hi = hg_table(int(M),int(m),float(alpha))
    return int(lo[x]),int(hi[x])


def hg_count_vec(M,m,x,alpha=ALPHA):
    """Vectorized heterogeneous sample/pool sizes with a cached same-design lookup."""
    M,m,x = np.broadcast_arrays(M,m,x)
    if M.ndim != 1:
        raise ValueError('expected one case axis')
    if np.any((x<0)|(x>m)|(m>M)|(m<0)):
        raise ValueError('invalid counts')
    # Dispatch each observed (M,m,x), not a whole new interval table for
    # a single poststratum allocation. This also handles rare allocations.
    lo = x.copy().astype('int64')
    hi = lo+M-m
    active = (m > 0) & (m < M)
    s, k, obs = M[active], m[active], x[active]
    if s.size:
        cutoff = alpha/2 * (1-32*np.finfo(float).eps)
        lower = obs.copy()
        upper = obs+s-k
        while np.any(lower < upper):
            mid = (lower+upper)//2
            rejected = hypergeom.sf(obs-1,s,mid,k) < cutoff
            lower = np.where(rejected,mid+1,lower)
            upper = np.where(rejected,upper,mid)
        lo[active] = lower
        lower = obs.copy()
        upper = obs+s-k
        while np.any(lower < upper):
            mid = (lower+upper+1)//2
            rejected = hypergeom.cdf(obs,s,mid,k) < cutoff
            lower = np.where(rejected,lower,mid)
            upper = np.where(rejected,mid-1,upper)
        hi[active] = lower
    return lo,hi


@lru_cache(maxsize=64)
def binomial_ci(n,alpha=ALPHA):
    """Naive IID Clopper–Pearson: no adjustment for search or finite sampling."""
    x = np.arange(n+1)
    lo,hi = np.zeros(n+1),np.ones(n+1)
    lo[1:] = beta.ppf(alpha/2, x[1:], n-x[1:]+1)
    hi[:-1] = beta.ppf(1-alpha/2, x[:-1]+1, n-x[:-1])
    return lo,hi


def sentinel_point(num, den):
    num,den = np.broadcast_arrays(num,den)
    return np.divide(num,den,out=np.full(num.shape,np.nan,dtype=float),where=den>0)


def strata(M,B,m0,m1,x0,x1):
    """Point as weighted sample means; zero draws => unsupported point unless empty.

    Sum stratum success-count bounds before dividing; exact gain numerators can
    be used directly for threshold decisions.
    """
    h0,h1 = np.broadcast_arrays(M-B,B)
    mean0 = sentinel_point(x0,m0)
    mean1 = sentinel_point(x1,m1)
    point = (np.where(h0==0,0,h0*mean0)+np.where(h1==0,0,h1*mean1))/M
    # Evaluate populated single-stratum designs separately, no multiplicity fee.
    lower,upper = np.zeros(len(B),dtype=int),np.zeros(len(B),dtype=int)
    for other,h,m,x in ((h1,h0,m0,x0),(h0,h1,m1,x1)):
        for nonempty_H, h_alpha in ((False, ALPHA),(True, ALPHA/2)):
            keep = (h>0)&((other>0)==nonempty_H)
            lo,hi = hg_count_vec(h[keep],m[keep],x[keep],h_alpha)
            lower[keep] += lo
            upper[keep] += hi
    return point,lower,upper


def fresh_reports(M,B,m,srs_m1,srs_x0,srs_x1,alloc_m1,alloc_x0,alloc_x1):
    """Reduce sample-only observations + incumbent auxiliary sizes to 4 reports."""
    x = srs_x0+srs_x1
    lo,hi = hg_table(M,m)
    direct = (x/m,lo[x],hi[x])
    wins,losses = srs_x0,srs_m1-srs_x1
    lo,hi = hg_table(M,m,ALPHA/2)
    wl,wh,ll,lh = lo[wins], np.minimum(hi[wins],M-B), lo[losses], np.minimum(hi[losses],B)
    paired = ((B/M)+(wins-losses)/m, B+wl-lh, B+wh-ll)
    post = strata(M,B,m-srs_m1,srs_m1,srs_x0,srs_x1)
    alloc = strata(M,B,m-alloc_m1,alloc_m1,alloc_x0,alloc_x1)
    return dict(zip(METHODS, (direct,paired,post,alloc)))


def count_above(gain_count,M,threshold):
    return 100*np.asarray(gain_count,dtype=np.int64) > threshold*np.asarray(M,dtype=np.int64)


def count_covered(lo,hi,truth):
    return (lo<=truth)&(truth<=hi)


def classify_counts(lo,hi,B,M,threshold):
    return np.where(count_above(lo-B,M,threshold),1,
                    np.where(count_above(hi-B,M,threshold),-1,0))
