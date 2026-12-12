"""Finite-population inversion and paired randomization inference."""
from functools import lru_cache
import numpy as np
from scipy.stats import hypergeom

@lru_cache(maxsize=None)
def lookup(N, h, tail):
    """Integer bounds from one-sided tests, each of size tail (inclusive endpoints)."""
    assert 0 < h <= N and 0 < tail < 0.5
    m = np.arange(N+1)[None,:]
    x = np.arange(h+1)[:,None]
    feasible = (m>=x) & ((N-m)>=(h-x))
    lo = np.argmax(feasible & (hypergeom.sf(x-1,N,m,h)>tail), axis=1)
    hi = N-np.argmax((feasible & (hypergeom.cdf(x,N,m,h)>tail))[:,::-1], axis=1)
    assert ((0<=lo)&(lo<=hi)&(hi<=N)).all()
    return lo,hi


def projected_ci(N, n, x, alpha):
    lo,hi = lookup(N,n,alpha/2)
    return np.stack(((lo[x]-x)/(N-n),(hi[x]-x)/(N-n)),axis=-1)


def audit_ci(N, h, x, alpha):
    lo,hi = lookup(N,h,alpha/2)
    return np.stack((lo[x]/N,hi[x]/N),axis=-1)


@lru_cache(maxsize=None)
def _paired_tail(N,h,d,w):
    if 2*w<=d: return 1.
    m = np.arange(d,N-h+d+1)
    return float(np.max(hypergeom.sf(w-1,m,m//2,d)))


def paired_p(N,h,w,l):
    assert ((w>=0)&(l>=0)&(w+l<=h)).all() and h<=N
    obs,loc = np.unique(np.column_stack((w+l,w)),return_inverse=True,axis=0)
    return np.array([_paired_tail(N,h,int(d),int(x)) for d,x in obs])[loc]


def marginal_approval(N,h,w,l,alpha):
    ll,uu = lookup(N,h,alpha/2)
    return ll[w]>uu[l]
