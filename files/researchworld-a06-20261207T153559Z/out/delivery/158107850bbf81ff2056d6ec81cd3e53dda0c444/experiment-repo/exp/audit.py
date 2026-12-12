"""Quota allocation, surveyed estimates, and deployment-cost contracts."""
import numpy as np

from .exact import (ALPHA, decide_bounds, hg_bound, hg_interval, joint_decision, paired_bounds,
                    signed_decision, single_decision, stratified_bounds)


def quotas(Nh, m, search=None):
    N0,N1 = Nh
    if not 0<=m<=N0+N1 or m<sum(N>0 for N in Nh):
        return None
    if not N0 or not N1:
        return (0,m) if not N0 else (m,0)
    lo,hi = max(1,m-N1), min(N0,m-1)
    p0=N0/(N0+N1)
    if search is None:
        # Integer largest-remainder with a tie favoring h=0.
        q=(2*m*N0+N0+N1)//(2*(N0+N1))
    else:
        b,w = search
        n = np.bincount(b, minlength=2)
        x = np.bincount(b, weights=w, minlength=2)
        p = (x+1)/(n+2)
        wt = np.asarray(Nh)*np.sqrt(p*(1-p))
        q=int(np.floor(m*(p0+wt[0]/wt.sum())/2+.5))
    q = max(lo,min(hi,q))
    return q,m-q


def stratified_var(Nh,mh,Th):
    N=sum(Nh)
    terms=[]
    for H,m,t in zip(Nh,mh,Th):
        if H<=1 or m==H:
            terms.append(0.)
            continue
        p=t/H
        terms.append((H/N)**2*(1-m/H)*p*(1-p)*H/(H-1)/m)
    return sum(terms)


def oracle(Nh,m,Th):
    if not all(Nh):
        q=quotas(Nh,m)
        return q,stratified_var(Nh,q,Th)
    q=np.arange(max(1,m-Nh[1]),min(Nh[0],m-1)+1)
    N=sum(Nh)
    v=np.zeros(len(q))
    for H,picked,t in zip(Nh,(q,m-q),Th):
        if H>1:
            p=t/H
            v+=(H/N)**2*(1-picked/H)*p*(1-p)*H/(H-1)/picked
    i=int(np.argmin(v))
    return (int(q[i]),int(m-q[i])),float(v[i])


def stratified_observed(Nh,mh,x):
    """Compute only from D-SPLIT/D-JOINT method-accessible inputs."""
    N=sum(Nh)
    c=min(N,Nh[1]+N//50)
    est=sum(H*u/m for H,m,u in zip(Nh,mh,x) if m)/N
    ci=stratified_bounds(Nh,mh,x)
    lo,hi=stratified_bounds(Nh,mh,x,one_sided=True)
    return {'est_a':est,'est_d':est-Nh[1]/N,'a_lo':ci[0]/N,'a_hi':ci[1]/N,
            'd_lo':(ci[0]-Nh[1])/N,'d_hi':(ci[1]-Nh[1])/N,
            'split':decide_bounds(lo,hi,c),'joint':joint_decision(Nh,mh,x)}


def srs_observed(N, known_N1, w, b, method, *, signed=True, identity=False):
    m=len(w)
    if not m:
        raise ValueError('empty SRS')
    raw=method in ('B-ABS','B-SCALAR','B-CACHE-RAW')
    nocache=method in ('B-ABS','B-FRESH')
    x=int(w.sum())
    plus=int(np.sum(w>b)) if b is not None else None
    minus=int(np.sum(w<b)) if b is not None else None
    if raw or nocache:
        alo,ahi=hg_interval(N,m,x)
        result={'est_a':x/m,'a_lo':alo/N,'a_hi':ahi/N}
    if method=='B-ABS':
        return result|{'xs':x, 'actual_calls':m}
    if raw:
        d=(x/m-known_N1/N)
        return result|{'est_d':d,'d_lo':(alo-known_N1)/N,'d_hi':(ahi-known_N1)/N,
                       'single':single_decision(N,m,x,min(N,known_N1+N//50)),
                       'xs':x,'actual_calls':m}
    dg=(plus-minus)/m
    glo,ghi=paired_bounds(N,m,plus,minus,N1=known_N1)
    lo,hi=paired_bounds(N,m,plus,minus,one_sided=True,N1=known_N1)
    rule = 'decline' if identity else decide_bounds(lo,hi,N//50)
    a = {'est_d':dg, 'd_lo':glo/N, 'd_hi':ghi/N, 'split':rule,
         'xs':x, 'plus':plus, 'minus':minus, 'actual_calls':m if identity or not nocache else 2*m}
    if identity:
        a.update(est_d=0.,d_lo=0.,d_hi=0.)
    if signed:
        a['signed']='decline' if identity else signed_decision(N,m,plus,minus,N1=known_N1)
    if nocache:
        return a|result
    return a|{'est_a':(known_N1/N+dg),'a_lo':(known_N1+glo)/N,'a_hi':(known_N1+ghi)/N}


def identity_record(N,N1,method):
    """Warm/scalar known exact score; no new winner calls."""
    a=N1/N
    rec={'est_a':a,'est_d':0.,'a_lo':a,'a_hi':a,'d_lo':0.,'d_hi':0.,
         'actual_calls':0}
    if method in ('B-PLAN','B-PROP'):
        return rec|{'split':'decline','joint':'decline'}
    if method=='B-CACHE':
        return rec|{'split':'decline','signed':'decline'}
    return rec|{'single':'decline'}


def partial_stratified(Nh,mh,x_low,x_high):
    """Monotone missing-W sensitivity; these are envelopes, not point estimates."""
    r0=stratified_observed(Nh,mh,x_low)
    r1=stratified_observed(Nh,mh,x_high)
    out={name:r0[name] if r0[name]==r1[name] else 'unresolved' for name in ('joint','split')}
    for t in ('a','d'):
        out[f'{t}_lo']=r0[f'{t}_lo']
        out[f'{t}_hi']=r1[f'{t}_hi']
        out[f'est_{t}_range']=[r0[f'est_{t}'],r1[f'est_{t}']]
    return out


def budget_map(N, C):
    # m may subsequently be infeasible for nonempty stratified cells.
    return {'warm': min(C,N), 'cold': min(C-N,N) if C>=N else None,
            'paired': min(C//2,N), 'abs': min(C,N), 'scalar': min(C,N)}
