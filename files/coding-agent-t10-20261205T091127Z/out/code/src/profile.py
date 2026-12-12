"""Exact sparse inversion for the deterministic central-count scale diagnostic."""
import argparse
import csv
import time
from pathlib import Path

import numpy as np
from scipy.stats import hypergeom, norm

from intervals import EPS, fisher_cutoff, invert, min_total, stratified, tails


def lower(m, n, x, c):
    """First feasible K with a survival probability at least c."""
    a, b = x, x+m-n
    while a < b:
        k = (a+b)//2
        if hypergeom.sf(x-1,m,k,n) >= c:
            b = k
        else:
            a = k+1
    return a


def fisher_lower(M, ns, xs, c):
    # Necessary marginal threshold c; feasible incumbent via equal sqrt(c) spend.
    lb = [lower(m,n,x,c) for m,n,x in zip(M,ns,xs)]
    ub_total = sum(lower(m,n,x,np.sqrt(c)+EPS) for m,n,x in zip(M,ns,xs))
    p = []
    for h, (m,n,x) in enumerate(zip(M,ns,xs)):
        k = np.arange(lb[h],1+min(x+m-n,ub_total-lb[1-h]))
        p.append(np.maximum.accumulate(hypergeom.sf(x-1,m,k,n)))
    return min_total(*p,sum(lb),c)


def compute():
    c = fisher_cutoff(.025)-EPS
    a = np.sqrt(2)*norm.isf(np.sqrt(fisher_cutoff(.025)))/norm.isf(.025)
    out=[]
    for p0 in (5,25,28,50):
        for m in (800,3200,12800,51200):
            n = m//2
            M, ns = np.array([n,n]), np.array([n//2,n//2])
            xs = ns*np.array([p0,100-p0])//100
            assert xs.sum()*2 == n and (xs*100 == ns*np.array([p0,100-p0])).all()
            lo = lower(m,n,xs.sum(),.025-EPS)
            hi = m-lower(m,n,n-xs.sum(),.025-EPS)
            flo = fisher_lower(M,ns,xs,c)
            fhi = m-fisher_lower(M,ns,ns-xs,c)
            if m==800:
                ref,_ = stratified(M,ns,xs,(tails(n,n//2),)*2)
                assert tuple(ref)==(flo,fhi) and tuple(invert(tails(m,n),xs.sum(),.025))==(lo,hi)
            r2=(1-2*p0/100)**2
            out.append(dict(M=m,n=n,p0=p0,R2=r2,lo=lo,hi=hi,flo=flo,fhi=fhi,
                            saving=100*(1-(fhi-flo)/(hi-lo)),limit=100*(1-a*np.sqrt(1-r2))))
    return out

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    path=parser.parse_args().out
    start=time.perf_counter()
    out=compute()
    path.mkdir(parents=True,exist_ok=True)
    with (path/'profile.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=out[0].keys()); w.writeheader(); w.writerows(out)
    with (path/'profile.tex').open('w') as f:
        for rows in [out[i:i+4] for i in range(0,len(out),4)]:
            f.write(' & '.join([f"{100*rows[0]['R2']:.2f}",*(f"{r['saving']:+.2f}" for r in rows),
                                 f"{rows[0]['limit']:+.2f}"])+r' \\'+'\n')
    print(f'Completed {len(out)} deterministic inputs in {time.perf_counter()-start:.2f} s.')
