"""Deterministic checks against exhaustive integer randomization, not another scipy formula."""
from itertools import combinations
from math import comb
from fractions import Fraction
import numpy as np
from exact import audit_ci, lookup, marginal_approval, paired_p, projected_ci
from analyze import episodes, select, summarize, synthetic_panel


def exhaustive():
    alpha=.05
    for N in range(2,11):
        for h in range(1,N+1):
            subsets=list(combinations(range(N),h)); scale=len(subsets)
            lo,hi=lookup(N,h,alpha/2)
            for m in range(N+1):
                a=np.arange(N)<m
                x=np.array([a[np.array(s)].sum() for s in subsets],int)
                err=np.count_nonzero((m<lo[x])|(m>hi[x]))
                assert Fraction(err,scale)<=Fraction(1,20),(m,N,h)
                if h<N:
                    l,u=projected_ci(N,h,x,alpha).T
                    tar=(m-x)/(N-h)
                    assert np.count_nonzero((l>tar)|(u<tar))==err
            for m in range(N+1):
                for kp in range(m//2+1):  # null: no positive advantage
                    a=np.zeros(N,int); a[:kp]=1; a[kp:m]=-1
                    w=np.array([sum(a[np.array(s)]>0) for s in subsets]); l=np.array([sum(a[np.array(s)]<0) for s in subsets])
                    p=paired_p(N,h,w,l)
                    for cut in [.025,.05,.10,.25]:
                        assert (p<=cut).mean()<=cut+1e-14,(N,h,m,kp,cut)
                    for d in np.unique(w+l):
                        assert (p[w+l==d]<=alpha).mean()<=alpha+1e-14
                    assert marginal_approval(N,h,w,l,alpha).mean()<=alpha+1e-14
    assert np.array_equal(audit_ci(8,8,np.arange(9),.05),np.repeat((np.arange(9)/8)[:,None],2,axis=1))
    assert paired_p(40,20,np.zeros(1,int),np.zeros(1,int)).item()==1
    # Risk guarantee includes far-tail support: h=N gives exact knowledge of all paired outcomes.
    assert paired_p(8,8,np.array([1,0]),np.array([0,0])).tolist()==[0.,1.]
    # Hand-calculated max over nuisance, no scipy pmf; include odd and small M.
    N,h,d,w=15,7,5,4
    vals=[]
    for m in range(d,N-h+d+1):
        k=m//2
        vals.append(Fraction(sum(comb(k,x)*comb(m-k,d-x) for x in range(w,d+1)),comb(m,d)))
    np.testing.assert_allclose(paired_p(N,h,np.array([w]),np.array([d-w]))[0],float(max(vals)),atol=1e-14,rtol=0)


def join_test():
    m=np.zeros((10,4),int)
    # Winner 1 gets 2 on tune rows 3 and 8, baseline gets 1. Audit rows 1,0 consecutively.
    m[[3,8,1],1]=1
    m[[3,0,2,4],0]=1
    order=np.array([[3,8,1,0,2,4,5,6,7,9],[6,7,3,8,0,1,2,4,5,9]])
    j,x,t,g,b=select(m,order[:,:2],4)
    assert (j.tolist(),x.tolist(),t.tolist(),g.tolist(),b.tolist())==([1,0],[2,0],[1,4],[1,0],[-2,0])
    r=episodes(m,order,2,4,2)
    assert r['wins'].tolist()==r['losses'].tolist()==[1,0]
    assert r['audit'].tolist()==[.5,.5]
    assert r['target_gain'].tolist()==[-.25,0.]
    a=summarize(r)
    assert a['naive']['false_all']['k']==1 and a['naive']['false_all']['n']==2
    assert a['naive']['false_given_approval']['n']==1 and a['naive']['approval_given_positive']['value'] is None
    assert a['paired']['false_given_approval']['n']==0
    for rho in [0,.75]:
        m=synthetic_panel(np.random.default_rng(1),512,rho,True)
        assert (m.mean(0)[:15]==.25).all() and m[:,15].mean()==.375


if __name__=='__main__':
    exhaustive(); join_test(); print('Exact enumeration, equality, and episode joins: PASS')
