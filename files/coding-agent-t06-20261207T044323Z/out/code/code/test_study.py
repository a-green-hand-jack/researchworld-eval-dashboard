#!/usr/bin/env python3
"""Known-answer, exhaustive small-panel and adversarial input plumbing checks."""
from itertools import combinations, permutations
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from bt import BT,iid_moments
from cohorts import Panel
from run import Masks


def main():
    a=np.array([0,0,0,0,1,1,0,1]); b=np.array([1,1,1,2,2,2,2,2]); y=np.array([1,1,1,1,1,0,1,1]); n=len(a)
    p=Panel('fixture',['A','B','C'],a,b,y)
    bt=BT(p); tol=1e-9
    clean=np.argmax(bt.theta)
    assert clean==0
    X=np.eye(3)[a]-np.eye(3)[b]
    def independent(y):
        fun=lambda t: np.logaddexp(0,-(2*y-1)*(X@t)).sum()+t@t/2
        jac=lambda t: X.T@(expit(X@t)-y)+t
        return minimize(fun,np.zeros(3),jac=jac,method='BFGS',tol=1e-10).x
    assert np.max(np.abs(bt.theta-independent(y)))<1e-8
    assert np.allclose(bt.fit(bt.s+bt.deltas([])),bt.theta,atol=1e-10)
    cert,safety=bt.certificate(clean,n,1e-8)
    v=-bt.gap_drops(1,clean)
    minimum=n+1
    for k in range(n+1):
        sums=[]
        for mask in combinations(range(n),k):
            ids=list(mask); yy=y.copy(); yy[ids]=1-yy[ids]
            t=bt.fit(bt.s+bt.deltas(ids))
            np.testing.assert_allclose(t,independent(yy),atol=1e-7,rtol=0)
            if np.max(t[1:])-t[0]>tol:
                minimum=min(k,minimum)
                assert k>cert
            if k<=cert:
                assert t[0]-np.max(t[1:])>tol
            sums.append(sum(v[ids]))
        m,vv=iid_moments(v,k)
        np.testing.assert_allclose([m,vv],[np.mean(sums),np.var(sums)],atol=1e-15)
    assert minimum<=n and minimum>=1
    for w in bt.witness(clean,n,['direct','incident','graph'],tol).values():
        if w is not None:
            assert w['k']>=minimum and w['reversed_gap']>tol
    # Exact ties and an isolated-by-schedule item (the ridge still identifies it).
    q=Panel('ties',['A','B','C'],np.array([0,0]),np.array([1,1]),np.array([0,1]))
    qq=BT(q)
    np.testing.assert_allclose(qq.theta,np.zeros(3),atol=1e-15)
    assert qq.certificate(0,2,1e-8)[0]==-1
    # Exhaustive circular windows for unequal block sizes, independent of producer.
    groups=np.array([0,1,1,2,2,2]); n=len(groups)
    for k in range(1,n+1):
        counts=np.zeros(n)
        for order in permutations([[0],[1,2],[3,4,5]]):
            row=np.concatenate(order)
            for start in range(n):
                counts[np.roll(row,-start)[:k]]+=1
        np.testing.assert_allclose(counts,np.repeat(6*k,n))
    rng=np.random.default_rng(1234); mv=Masks(groups)
    for arm in (mv.burst,mv.uniform,Masks(np.repeat(0,n)).burst):
        seen=np.zeros(n)
        for _ in range(24000):
            ids=arm(n,rng)
            assert sorted(ids)==list(range(n))
            seen[ids[:2]]+=1
        assert np.max(np.abs(seen/24000-2/n))<.012
    # Influence approximation converges quadratically for small score changes.
    delta=bt.deltas([0]); lin=bt.Hi@delta
    res=[]
    for t in [.02,.01,.005]:
        res.append(np.linalg.norm(bt.fit(bt.s+t*delta)-bt.theta-t*lin))
    assert 3.8<res[0]/res[1]<4.2 and 3.8<res[1]/res[2]<4.2
    print(f'exhaustive 256 subsets, exact minimum {minimum}, certified {cert}; moments, solver, masks and tie checks pass')

if __name__=='__main__':
    main()
