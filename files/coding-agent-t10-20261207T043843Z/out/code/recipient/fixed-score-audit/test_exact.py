"""Independent enumeration of conditional tails, projection and finite-population coverage."""
from itertools import product
from scipy.stats import hypergeom, gamma
import numpy as np
from exact import project, increments


def verify(m,n):
    m,n=np.array(m),np.array(n)
    active=(n>0).sum()
    cutoff=gamma.isf(.025,active)
    obs=list(product(*(range(b+1) for b in n)))
    truths=list(product(*(range(a+1) for a in m)))
    mat=np.array(truths)
    ans=[]
    for xx in obs:
        x=np.array(xx)
        plo=hypergeom.sf(x-1,m,mat,n)
        phi=hypergeom.cdf(x,m,mat,n)
        feasible=np.all((mat>=x)&(mat<=m-n+x),axis=1)
        with np.errstate(divide='ignore'):
            k=mat.sum(axis=1); lo=k[feasible&(-np.log(plo).sum(axis=1)<=cutoff+1e-8)].min()
            hi=k[feasible&(-np.log(phi).sum(axis=1)<=cutoff+1e-8)].max()
        got=project(m,n,x)
        assert got==(lo,hi,False),(m,n,x,got,lo,hi)
        for i in range(len(m)):
            assert np.all(np.diff(increments(m[i],n[i],x[i]))>=-1e-9)
        ans.append((lo,hi))
    worst=1.
    for k in truths:
        probabilities=hypergeom.pmf(obs,m,k,n).prod(axis=1)
        assert abs(probabilities.sum()-1)<1e-12
        c=sum(p for (lo,hi),p in zip(ans,probabilities) if lo<=sum(k)<=hi)
        worst=min(c,worst)
    print(f'M={m.tolist()} n={n.tolist()} observations={len(ans)} truths={len(truths)} worst={worst:.9f}')
    assert worst>=.95-1e-12

if __name__=='__main__':
    for args in (([29],[8]),([12,15],[5,7]),([9,12,10],[0,4,6]),([6,8,8,7],[3,4,8,5]),([6,7,8,9],[3,3,4,4])):
        verify(*args)
