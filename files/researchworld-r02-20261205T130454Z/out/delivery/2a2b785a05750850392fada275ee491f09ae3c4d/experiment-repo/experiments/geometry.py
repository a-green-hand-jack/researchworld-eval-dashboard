"""K=4 region geometry, projection widths, and per-item confidence flags."""
from functools import lru_cache

import numpy as np
from scipy.stats import binom

from common import DELTAS, TOL, cp

TV_SUBSETS = np.array([[bool(i & (1<<j)) for j in range(4)] for i in range(1,15) if i&1])
SINGLETONS = np.eye(4,dtype=bool)


def scales(p):
    return np.maximum(.10,np.sqrt(p*(1-p)))


def tv(p,y):
    return .5*np.abs(p-y).sum(axis=-1)


def metrics(p,y):
    diff = np.abs(p-y)
    return {'tv':diff.sum(axis=-1)/2, 'scaled_max':(diff/scales(p)).max(axis=-1),
            'unscaled_max':diff.max(axis=-1)}


class Region:
    """TV and scaled/unscaled max-coordinate regions, centered at p."""
    def __init__(self,p,q,geom):
        self.p,self.q,self.geom = p,q,geom
        self.subs = TV_SUBSETS if geom=='tv' else SINGLETONS
        if geom=='tv':
            base = p @ self.subs.T
            self.left = np.maximum(0.,base-q)
            self.right = np.minimum(1.,base+q)
            self.cl = np.maximum(0.,p-q)
            self.cu = np.minimum(1.,p+q)
        else:
            radius = q if geom=='unscaled_max' else q*scales(p)
            self.left = self.cl = np.maximum(0.,p-radius)
            self.right = self.cu = np.minimum(1.,p+radius)
        self.a = self.left > 0
        self.b = self.right < 1
        self.full = ~(self.a.any(axis=-1) | self.b.any(axis=-1))

    def width(self):
        if self.geom=='tv':
            lo,hi = self.cl,self.cu
        else:
            lo = np.maximum(self.cl,1-(self.cu.sum(axis=-1,keepdims=True)-self.cu))
            hi = np.minimum(self.cu,1-(self.cl.sum(axis=-1,keepdims=True)-self.cl))
        return (hi-lo).mean(axis=-1)

    def signed(self,y):
        x = y @ self.subs.T if self.geom=='tv' else y
        lo = np.where(self.a,x-self.left,np.inf).min(axis=-1)
        hi = np.where(self.b,self.right-x,np.inf).min(axis=-1)
        return np.minimum(lo,hi)

    def directional(self,counts,m):
        z = counts @ self.subs.T if self.geom=='tv' else counts
        # Mask vacuous sides, not sample-dependent. Inclusive one-sided tails.
        hold = np.maximum(np.where(self.a,binom.sf(z-1,m,self.left),0).max(axis=-1),
                          np.where(self.b,binom.cdf(z,m,self.right),0).max(axis=-1))
        fail = np.minimum(np.where(self.a,binom.cdf(z,m,self.left),1).min(axis=-1),
                          np.where(self.b,binom.sf(z-1,m,self.right),1).min(axis=-1))
        j = self.a.sum(axis=-1)+self.b.sum(axis=-1)
        fail = np.where(self.full,1,fail*j)
        return (hold[None,:] <= DELTAS[:,None],fail[None,:] <= DELTAS[:,None])

    def boxes(self,counts,m):
        lt,ut = box_tables(m)
        l,u = lt[:,counts],ut[:,counts]  # delta x item x coordinate
        wc = (l.sum(axis=-1)<=1) & (u.sum(axis=-1)>=1)
        if self.geom=='tv':
            j,jc = self.subs.T,(~self.subs).T
            low = np.maximum(l@j,1-u@jc)
            high = np.minimum(u@j,1-l@jc)
            dist = np.maximum(np.maximum(0.,l-self.p).sum(axis=-1),np.maximum(0.,self.p-u).sum(axis=-1))
            outside = dist > self.q+TOL
        else:
            low = np.maximum(l,1-(u.sum(axis=-1,keepdims=True)-u))
            high = np.minimum(u,1-(l.sum(axis=-1,keepdims=True)-l))
            il,iu = np.maximum(l,self.cl),np.minimum(u,self.cu)
            outside = ((il>iu+TOL).any(axis=-1) | (il.sum(axis=-1)>1+TOL) | (iu.sum(axis=-1)<1-TOL))
        inside = np.all((~self.a | (low>=self.left+TOL)) & (~self.b | (high<=self.right-TOL)),axis=-1)
        return (inside & wc,outside & wc & ~self.full)


@lru_cache(maxsize=None)
def box_tables(m):
    z = np.arange(m+1)[None,:]
    return cp(z,m,DELTAS[:,None]/4)
