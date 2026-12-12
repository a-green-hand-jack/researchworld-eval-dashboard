"""Outward-certified bounded-rectifier hedged capital, WSR Thm 4 Remark 4."""
import numpy as np
from numba import njit
from .hg import AMBIG, BET_EMPTY

# See test_cert.test_ln40 for independent rational-series certification.
LOG40 = 3.6888794541139363


@njit(cache=True, inline='always')
def down(x):
    return np.nextafter(x, -np.inf)


@njit(cache=True, inline='always')
def up(x):
    return np.nextafter(x, np.inf)


@njit(cache=True, inline='always')
def diff(a,b):
    return down(a[0]-b[1]),up(a[1]-b[0])


@njit(cache=True, inline='always')
def add(a,b):
    return down(a[0]+b[0]),up(a[1]+b[1])


@njit(cache=True, inline='always')
def scale(a,k):
    return down(a[0]*k),up(a[1]*k)


@njit(cache=True, inline='always')
def div_pos(a,b):
    if a[0] >= 0.:
        return down(a[0]/b[1]),up(a[1]/b[0])
    if a[1] <= 0.:
        return down(a[0]/b[0]),up(a[1]/b[1])
    return down(a[0]/b[0]),up(a[1]/b[0])


@njit(cache=True, inline='always')
def positive_times(a,b):
    return down(a[0]*b[0]),up(a[1]*b[1])


@njit(cache=True, inline='always')
def unit(a):
    return max(0.,a[0]),min(1.,a[1])


@njit(cache=True, inline='always')
def sqr(a):
    a,b = a
    if b <= 0:
        return down(b*b),up(a*a)
    if a >= 0:
        return down(a*a),up(b*b)
    return 0.,up(max(a*a,b*b))


@njit(cache=True)
def frame_info(s):
    a,b = np.min(s),np.max(s)
    partial = (0.,0.)
    for z in s:
        partial = add(partial,(z,z))
    R = add((1.,1.),diff((b,b),(a,a)))
    # Shift by +max score before scaling. Total transformed residual = (K+offset)/R.
    return b,R,diff(scale((b,b),float(len(s))),partial)


@njit(cache=True)
def prepare(scores,y,h,R):
    n = len(y)
    z,prefix,lam = np.empty((n,2)),np.empty((n,2)),np.empty((n,2))
    s,ss = (0.,0.),(.25,.25)
    numer = scale((down(LOG40),up(LOG40)),2.)
    for i in range(n):
        prefix[i,0],prefix[i,1] = s
        # sigma^2 at i is the preceding predictable variance, ss/(i+1).
        var = div_pos(ss,(float(i+1),float(i+1)))
        lam2 = div_pos(numer,scale(var,float(n)))
        lam[i,0],lam[i,1] = down(np.sqrt(lam2[0])),up(np.sqrt(lam2[1]))
        sy = y[i]
        sc = scores[i]
        zi = unit(div_pos(add((sy,sy),diff((h,h),(sc,sc))),R))
        z[i,0],z[i,1] = zi
        s = add(s,zi)
        mu = div_pos(add((.5,.5),s),(float(i+2),float(i+2)))
        ss = add(ss,sqr(diff(zi,mu)))
    return z,prefix,lam


@njit(cache=True)
def test_direction(k,M,R,offset,z,prefix,lam,direction):
    total = div_pos(add((float(k),float(k)),offset),R)
    product = (1.,1.)
    overlap = False
    for i in range(len(z)):
        mu = unit(div_pos(diff(total,(prefix[i,0],prefix[i,1])),(float(M-i),float(M-i))))
        zi = (z[i,0],z[i,1])
        if direction == 1:
            denom = mu
            dev = diff(zi,mu)
        else:
            denom = unit(diff((1.,1.),mu))
            dev = diff(mu,zi)
        # min(lambda,.5/denom), treating division by the exact zero as +infinity.
        cliplo = down(.5/denom[1]) if denom[1] > 0 else np.inf
        cliphi = up(.5/denom[0]) if denom[0] > 0 else np.inf
        l,h = min(lam[i,0],cliplo),min(lam[i,1],cliphi)
        a,b = dev
        factor = add((1.,1.),(down(a*(h if a<0 else l)),up(b*(h if b>0 else l))))
        # The truncation guarantees an exact factor of at least 1/2. Clamp a lower
        # bound by that theorem; retain long trajectories even after an upper overlap.
        product = positive_times(product,(max(.5,factor[0]),factor[1]))
        product = (max(0.,product[0]),product[1])
        if product[0] >= 40.:
            return 1
        if product[1] >= 40.:
            overlap = True
    return int(overlap)*-1


@njit(cache=True)
def bet_fit(M,s,y,info):
    n,x = len(y),int(y.sum())
    if n == M:
        return x,x,0
    h,R,offset = info
    z,p,lam = prepare(s,y,h,R)
    # One-past-support sentinels let either direction reject the entire feasible grid.
    a,b,flag = x,M-n+x+1,0
    while a < b:
        k = (a+b)//2
        q = test_direction(k,M,R,offset,z,p,lam,1)
        if q == 1:
            a = k+1
        else:
            b = k
            if q == -1:
                flag |= AMBIG
    lo = a
    a,b = x-1,M-n+x
    while a < b:
        k = (a+b+1)//2
        q = test_direction(k,M,R,offset,z,p,lam,-1)
        if q == 1:
            b = k-1
        else:
            a = k
            if q == -1:
                flag |= AMBIG
    return (lo,a,flag) if lo <= a else (x,M-n+x,flag|BET_EMPTY)
