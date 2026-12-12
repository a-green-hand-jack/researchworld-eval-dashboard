"""Exact finite-frame references and explicitly asymptotic Wald diagnostics."""
from fractions import Fraction
from math import comb

import numpy as np
from scipy.special import ndtri

from .exact import D, Table, urn, audit


def _tail_accept(H, W, alpha=Fraction(1,20), sidak=False):
    """Test each tail against alpha/2 (or the two-stratum Sidak alpha_h/2).

    Strict acceptance beyond the cutoff corresponds to excluding p <= cutoff.
    Sidak comparison uses (1-2p)^2 >= .95 with 1-2p >= 0, exactly.
    """
    live = H > 0
    small = H.astype(object) if (2*W).bit_length()>=63 else H
    left = np.cumsum(small,axis=1); right = np.cumsum(small[:,::-1],axis=1)[:,::-1]
    if sidak:
        def check(x):
            v = W-2*x.astype(object)
            return (v<0)|(20*v*v<19*W*W)
    else:
        def check(x):
            if (W*2*alpha.denominator).bit_length()>=63:
                x=x.astype(object)
            return 2*alpha.denominator*x>alpha.numerator*W
    return live & check(left) & check(right)


def pooled_equal_tail(e):
    H,W = urn(e.N,e.n)
    return Table.inverted(e,D*_tail_accept(H,W))


def stratum_sidak(e):
    N0,N1,n1 = e.N0,e.N1,e.n1
    nh = (e.n-n1,n1)
    active = sum(0<m<N for m,N in zip(nh,(N0,N1)))
    ss = []
    for m,N in zip(nh,(N0,N1)):
        if m==N or not m:
            ss.append((np.arange(m+1), np.arange(m+1)+N-m))
            continue
        h,w=urn(N,m)
        kept=_tail_accept(h,w,sidak=(active==2))
        ss.append((kept.argmax(axis=0),N-kept[::-1].argmax(axis=0)))
    L = np.add.outer(ss[0][0],ss[1][0]).ravel()
    U = np.add.outer(ss[0][1],ss[1][1]).ravel()
    return Table.endpoints(e,L,U)


def blw(e):
    """Bartroff--Lorden--Wang (2023, Algorithms 1--2): exact-arithmetic port.

    Grow alpha-max optimal acceptance intervals from the mode, using left on
    probability ties; shift to monotonicity, make symmetric and invert.
    Compare against pinned upstream R CI_interval() on the replay grid.
    """
    N,n = e.N,e.n
    H,W = urn(N,n)
    mid=N//2
    first=np.zeros((2,mid+1),dtype=int)
    for K in range(mid+1):
        l=u=(n+1)*(K+1)//(N+2)
        mass=int(H[K,l])
        while 20*mass<19*W:
            dl=int(H[K,l-1]) if l else 0
            du=int(H[K,u+1]) if u<n else 0
            if du>dl:
                u+=1; mass+=du
            else:
                assert dl>0
                l-=1; mass+=dl
        first[:,K]=(l,u)
    acc=np.zeros((2,N+1),dtype=int)
    l0=u0=0
    for K in range(1,mid+1):
        l,u=first[:,K]
        if l<l0:
            u0=u+l0-l
        else:
            l0,u0=l,u
        acc[:,K]=(l0,u0)
    l0,u0=acc[:,mid]
    for K in range(mid-1,-1,-1):
        l,u=acc[:,K]
        if u>u0:
            l0=l+u0-u
        else:
            l0,u0=l,u
        acc[:,K]=(l0,u0)
        acc[:,N-K]=(n-u0,n-l0)
    if 2*mid==N:
        acc[:,mid]=(0,n)
        p=0
        for j,h in enumerate(H[mid]):
            p+=int(h)
            if 40*p>=W:
                acc[:,mid]=(j,n-j)
                break
    else:
        acc[:,mid+1]=n-acc[::-1,mid]
    x=np.arange(n+1)
    t=np.arange(N+1)[:,None]
    kept=(acc[0,:,None]<=x)&(x<=acc[1,:,None])&(x<=t)&(t<=x+N-n)
    return Table.inverted(e,D*kept)


def check_exact(e, table):
    c,k,_=audit(e,table)
    assert c>=Fraction(19,20),(e.N,e.n,c,k)
    return {'coverage_before':float(c),'coverage_min':float(c),'argmin':k,
            'mix_cells':0,'exact_min':str(c)}


def _bets(z, N, score_sum):
    B,n=z.shape
    prev=np.column_stack([np.zeros(B),np.cumsum(z,axis=1)[:,:-1]])
    j=np.arange(1,n+1)
    muhat=(.5+np.cumsum(z,axis=1))/(j+1)
    # PPI Proposition E.3 uses the *same current* muhat_j in every term
    # of variance_j (not the recursive variance around historical means).
    vhat=(.25+np.cumsum(z*z,axis=1)-2*muhat*np.cumsum(z,axis=1)+j*muhat*muhat)/(j+1)
    vprev=np.column_stack([np.full(B,.25),vhat[:,:-1]])
    lam=np.sqrt(2*np.log(40)/(n*vprev))
    remaining=N-np.arange(n)

    def passes(t, sign):
        mu=np.clip(((t[:,None]+N-score_sum)/2-prev)/remaining,0,1)
        # The input search totals are within the final binary logical support;
        # all earlier residual-null conditional means are necessarily feasible.
        if sign==1:
            lr=1+np.minimum(lam,.5/np.maximum(mu,1e-300))*(z-mu)
        else:
            lr=1-np.minimum(lam,.5/np.maximum(1-mu,1e-300))*(z-mu)
        wealth=np.cumprod(lr,axis=1)
        return np.max(wealth,axis=1)<40*(1+5e-12) # outward numerical tolerance
    return passes


def betting_ppi(Y, f, N, score_sum):
    """PPI Proposition E.3; intersect hedged WoR acceptance over all prefixes.

    Uses Z=(Y-f+1)/2 (equivalent after reflecting the sign of the rectifier).
    Search the inclusive total grid for two one-sided boundaries by bisection:
    every positive capital factor decreases with candidate remaining mean;
    every negative factor increases. Halving the max capital gives threshold 40
    per side. Input rows are the *ordered* SRS masks, not sorted by score.
    """
    z=(Y-f+1)/2
    funcs=_bets(z,N,score_sum)
    n=Y.shape[1]
    s=np.sum(Y,axis=1,dtype=int)
    ub=s+N-n
    lo,hi=s.copy(),ub+1
    while np.any(lo<hi):
        mid=(lo+hi)//2
        keep=funcs(np.minimum(mid,ub),1)
        ix=lo<hi
        lo=np.where(ix & ~keep,mid+1,lo)
        hi=np.where(ix & keep,mid,hi)
    L=lo
    lo,hi=s-1,ub.copy()
    while np.any(lo<hi):
        mid=(lo+hi+1)//2
        keep=funcs(np.maximum(mid,s),-1)
        ix=lo<hi
        lo=np.where(ix & keep,mid,lo)
        hi=np.where(ix & ~keep,mid-1,hi)
    U=lo
    return np.where(L<=U,L,s), np.where(L<=U,U,s)


def _grid(center, half, s, N, n):
    sup=s+N-n
    L=np.maximum(s,np.ceil((center-half)*N-1e-10).astype(int))
    U=np.minimum(sup,np.floor((center+half)*N+1e-10).astype(int))
    return np.where(L<=U,L,s),np.where(L<=U,U,s)


def ppi_plus(Y, f, N, score_mean):
    """Known-frame-score-total PPI++ adaptation; unrestricted plug-in slope.

    Uses SRS sample residual variance with n-1 denominator and FPC 1-n/N.
    If scores are constant in the sample, use slope 0. Wald, not exact.
    """
    n=Y.shape[1]
    fv=f-f.mean(axis=1,keepdims=True)
    vv=np.square(fv).sum(axis=1)
    slope=np.divide((fv*Y).sum(axis=1),vv,out=np.zeros(len(Y)),where=vv>1e-24)
    center=Y.mean(axis=1)+slope*(score_mean-f.mean(axis=1))
    res=Y-slope[:,None]*f
    half=ndtri(.975)*np.sqrt((1-n/N)*np.var(res,axis=1,ddof=1)/n)
    return _grid(center,half,Y.sum(axis=1,dtype=int),N,n)


def poststrat_wald(Y, g, N0, N1):
    """Finite-frame poststratified Wald. Unsampled/noncensus singleton strata
    make a design variance estimate unavailable; then use logical fallback.
    """
    N=N0+N1; n=Y.shape[1]
    center=np.zeros(len(Y)); var=np.zeros(len(Y)); good=np.ones(len(Y),dtype=bool)
    for h,Nh in enumerate((N0,N1)):
        if Nh==0:
            continue
        m=(g==h).sum(axis=1)
        ph=(Y*(g==h)).sum(axis=1)/np.maximum(m,1)
        w=Nh/N
        center+=w*ph
        var+=w*w*(1-m/Nh)*ph*(1-ph)/np.maximum(m-1,1)
        good&=(m>=2)|(m==Nh)
    s=Y.sum(axis=1,dtype=int)
    L,U=_grid(center,ndtri(.975)*np.sqrt(var),s,N,n)
    return np.where(good,L,s),np.where(good,U,s+N-n)
