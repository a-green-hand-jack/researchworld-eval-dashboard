"""Finite interventional background game, independent exact solvers, and mask accounting."""
from dataclasses import dataclass
from functools import lru_cache
from math import comb

import numpy as np
from numba import njit

from .models import goes_left


def popcount(m):
    return np.bitwise_count(np.asarray(m, dtype=np.uint32))


@njit(cache=True)
def _compose(x, b, masks):
    n, d = b.shape
    out = np.empty((len(masks)*n,d),dtype=np.float32)
    for p in range(len(masks)):
        m = masks[p]
        for k in range(n):
            for j in range(d):
                out[p*n+k,j] = x[j] if m & (1<<j) else b[k,j]
    return out


@dataclass
class Game:
    score: object
    x: np.ndarray
    b: np.ndarray
    cache: np.ndarray | None = None
    batch_masks: int = 128

    def __post_init__(self):
        self.x = np.ascontiguousarray(self.x,np.float32)
        self.b = np.ascontiguousarray(self.b,np.float32)
        self.d = len(self.x)
        self.full = (1<<self.d)-1
        self.masks_seen = 0
        self.rows = 0

    def values(self, masks):
        """Unique integer masks per call; empty gets B rows, full gets one foreground row."""
        unique, inverse = np.unique(np.asarray(masks,dtype=np.int32),return_inverse=True)
        self.masks_seen += len(unique)
        self.rows += len(unique)*len(self.b) - (len(self.b)-1)*int(np.any(unique==self.full))
        if self.cache is not None:
            return self.cache[unique][inverse]
        take_full = unique[-1]==self.full
        interior = unique[:-1] if take_full else unique
        result = np.empty(len(unique),dtype=np.float64)
        if take_full:
            result[-1] = self.score(self.x[None,:])[0]
        for lo in range(0,len(interior),self.batch_masks):
            ms = interior[lo:lo+self.batch_masks]
            vals = self.score(_compose(self.x,self.b,ms)).reshape(-1,len(self.b))
            result[lo:lo+len(ms)] = np.mean(vals,axis=1,dtype=np.float64)
        return result[inverse]


@lru_cache(maxsize=16)
def _exhaustive_design(d):
    masks = np.arange(1<<d, dtype=np.int32)
    dweights = 1.0/(d*np.array([comb(d-1,k) for k in range(d)]))
    absent = [(masks[masks&(1<<i)==0], 1<<i) for i in range(d)]
    return [(ss,ss|bit,dweights[popcount(ss)]) for ss,bit in absent]


def exact_enumerate(values, d):
    vals = np.asarray(values,dtype=np.float64)
    return np.array([np.dot(vals[t]-vals[s],w) for s,t,w in _exhaustive_design(d)])


@lru_cache(maxsize=64)
def _leaf_coefficients(d):
    coeff = np.zeros((d+1,d+1),dtype=np.float64)
    for a in range(1,d+1):
        for b in range(0,d+1-a):
            coeff[a,b] = 1.0/(a*comb(a+b,a))
    return coeff


@njit(cache=True,inline='always')
def _bits(n):
    k = 0
    while n:
        n &= n-1
        k += 1
    return k


@njit(cache=True)
def _tree_game(x, b, roots, field, code, threshold, missing_left, left, right, leaf, coeff, mobius):
    d = len(x)
    # DFS with fixed maximum depth bounded by the node count.
    todo = np.empty((len(field),3),dtype=np.int32)
    phi = np.zeros(d,dtype=np.float64)
    e, f = 0.0, 0.0
    for bi in range(len(b)):
        for root in roots:
            todo[0,0], todo[0,1], todo[0,2] = root, 0, 0
            top = 1
            while top:
                top -= 1
                n, pos, neg = todo[top]
                j = field[n]
                if j < 0:
                    v = leaf[n]
                    if pos == 0: e += v
                    if neg == 0: f += v
                    a, z = _bits(pos),_bits(neg)
                    if len(mobius):
                        # 1[A included, B excluded] = sum_{C ⊆ B} (-1)^|C| 1[A ∪ C included].
                        sub = neg
                        while True:
                            mobius[pos|sub] += -v if _bits(sub)%2 else v
                            if sub == 0: break
                            sub = (sub-1)&neg
                    for i in range(d):
                        bit = 1<<i
                        if pos & bit: phi[i] += coeff[a,z]*v
                        if neg & bit: phi[i] -= coeff[z,a]*v
                else:
                    fx = goes_left(x[j],code[n],threshold[n],missing_left[n]); fb = goes_left(b[bi,j],code[n],threshold[n],missing_left[n])
                    nx = left[n] if fx else right[n]; nb = left[n] if fb else right[n]; bit = 1<<j
                    if nx == nb:
                        todo[top,0],todo[top,1],todo[top,2] = nx,pos,neg
                        top += 1
                    else:
                        if not neg & bit:
                            todo[top,0],todo[top,1],todo[top,2] = nx,pos|bit,neg
                            top += 1
                        if not pos & bit:
                            todo[top,0],todo[top,1],todo[top,2] = nb,pos,neg|bit
                            top += 1
    return phi,e,f


@njit(cache=True)
def _zeta(a,d):
    for i in range(d):
        bit = 1<<i
        for start in range(0,len(a),2*bit):
            for j in range(start,start+bit):
                a[j+bit] += a[j]


def exact_tree(score, x, b, *, cache=False):
    assert score.trees is not None and score.transform!='probability'
    offset,roots,field,code,threshold,missing_left,left,right,leaf,scale = score.trees
    poly = np.zeros(1<<len(x) if cache else 0,dtype=np.float64)
    phi,e,f = _tree_game(x,b,roots,field,code,threshold,missing_left,left,right,leaf,_leaf_coefficients(len(x)),poly)
    c = scale/len(b)
    if cache:
        poly *= c
        _zeta(poly,len(x))
        poly += offset
    return phi*c, e*c+offset, f*c+offset, poly if cache else None


@njit(cache=True)
def _direct_leaf_masks(x, b, roots, field, code, threshold, missing_left, left, right, leaf, masks):
    """Direct tree traversal for each (mask, b), avoiding design/preprocessing allocations."""
    out = np.empty(len(masks),dtype=np.float64)
    for p in range(len(masks)):
        m = masks[p]
        s = 0.
        for bi in range(len(b)):
            for root in roots:
                n = root
                while field[n]>=0:
                    j = field[n]
                    value = x[j] if m & (1<<j) else b[bi,j]
                    n = left[n] if goes_left(value,code[n],threshold[n],missing_left[n]) else right[n]
                s += leaf[n]
        out[p] = s
    return out
