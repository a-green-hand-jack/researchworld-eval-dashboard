#!/usr/bin/env python3
"""Independent algebraic oracle, design expectation enumeration, and blind-path test."""
from itertools import combinations, product
import numpy as np
from sklearn.linear_model import Ridge
from methods import draw, weights, strata_of, fit_panels, irt_predict


def brute(x,y,G,S,alpha,delete):
    n=len(y)
    allq=np.concatenate(S)
    estimate=0.
    for g,s in zip(G,S):
        if delete:
            totals=[]
            for i in s:
                left=allq[allq!=i]
                known=s[s!=i]
                unk=np.setdiff1d(g,known)
                rg=Ridge(alpha=alpha).fit(x[:,left].T,y[left])
                m=rg.predict(x[:,unk].T).sum()
                mi=rg.predict(x[:,[i]].T).item()
                totals.append(y[known].sum()+m+len(unk)*(y[i]-mi))
            estimate+=np.mean(totals)
        else:
            rg=Ridge(alpha=alpha).fit(x[:,allq].T,y[allq])
            m=rg.predict(x[:,g].T).sum()
            estimate+=m+len(g)*(y[s]-rg.predict(x[:,s].T)).mean()
    return estimate/n


def exact():
    x=np.array([[1,0,0,1,1,0], [0,0,0,1,0,1], [0,1,1,1,1,0], [0,1,0,0,1,1.]])
    y=np.array([1,0,1,0,0,0.])
    for gs,ns in [([np.arange(6)],[4]),([np.arange(3),np.arange(3,6)],[2,2]),
                  ([np.arange(2),np.arange(2,6)],[2,2]),([np.arange(6)],[6])]:
        ret=[]
        for picks in product(*[combinations(g,n) for g,n in zip(gs,ns)]):
            s=list(map(np.array,picks)); I=np.concatenate(s)
            w,off=weights(x,gs,s,.7)
            v=w@y[I]+off
            for j in [2,3]:
                np.testing.assert_allclose(v[j],brute(x,y,gs,s,.7,delete=j==3),atol=1e-12)
            ret.append(v)
        expectation=np.mean(ret,axis=0)
        np.testing.assert_allclose(expectation[[0,1,3]],y.mean(),atol=1e-12)
        print('enumeration', len(ret), 'bias mean/difference/AIPW/JACK=',expectation[:4]-y.mean())


def blind():
    rng=np.random.default_rng(319)
    src=rng.binomial(1,.5,(32,130)).astype(float)
    y=rng.binomial(1,.5,(21,130)).astype(float)
    p=rng.random(130)
    H=strata_of(src,5)
    s=draw(H,p,25)
    a=np.concatenate(s)
    w,off=weights(src,H,s,10)
    irt, panels=fit_panels(src,[25],12)
    sa,wa,rr,ro,si,wi,blend=panels[25]
    used=np.union1d(a,np.union1d(sa,si))
    def access(z):
        return [w@z[:,a].T+off[:,None], z[:,sa]@wa, z[:,sa]@rr+ro,
                irt_predict(irt,si,z[:,si]), z[:,si]@wi]
    z=y.copy(); z[:,np.setdiff1d(np.arange(130),used)]=np.nan
    for l,r in zip(access(z),access(y)): np.testing.assert_array_equal(l,r)
    assert np.isnan(z).any() and len(np.unique(a))==len(np.unique(sa))==len(np.unique(si))==25
    print('unqueried-label NaN perturbation: unchanged')

def wide_real_oracle():
    # Real case across strata and multiple non-neutral response vectors. In
    # addition to the scalar oracle, sum-to-one catches overwritten corrections.
    from run import cohort, load
    x,_,org=load('ifeval')
    src,tar=cohort(x,org,3,'frontier',0)
    x0=x[src]
    G=strata_of(x0,5)
    S=draw(G,np.random.default_rng(3).random(x.shape[1]),50)
    Q=np.concatenate(S)
    for alpha in [1,10,100]:
        w,o=weights(x0,G,S,alpha)
        np.testing.assert_allclose(w[:4].sum(axis=1),np.ones(4),atol=1e-10)
        for y in x[tar[:2]]:
            for j in [2,3]:
                np.testing.assert_allclose(w[j]@y[Q]+o[j],brute(x0,y,G,S,alpha,delete=j==3),atol=1e-12)
    print('real multi-stratum weights and explicit refits: match')


if __name__=='__main__':
    exact()
    blind()
    wide_real_oracle()
