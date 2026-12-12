"""Independent combinatorial audit of C++ search and conditional coverage."""
import json
from fractions import Fraction
from itertools import product
from math import comb, sqrt
from pathlib import Path

import numpy as np

from exact import strat, unstrat, bet


def hg(M, k, n, x):
    if not (0 <= x <= k and 0 <= n-x <= M-k):
        return Fraction(0)
    return Fraction(comb(k,x)*comb(M-k,n-x), comb(M,n))


def check(m, n, alpha=.05, gamma=.005):
    data, pars = [list(product(range(a+1), range(b+1))) for a,b in [n,m]]
    joint = [[hg(m[0], k[0],n[0],x[0])*hg(m[1],k[1],n[1],x[1]) for x in data] for k in pars]
    t = [m[0]*n[1]*x[0]+m[1]*n[0]*x[1] for x in data]
    def marginal(h, x, error):
        level = (1-sqrt(1-error))/2
        return [k for k in range(x,m[h]-n[h]+x+1)
                if min(sum(hg(m[h],k,n[h],i) for i in range(x+1)),
                       sum(hg(m[h],k,n[h],i) for i in range(x,n[h]+1))) >= level-1e-12]
    def ref(x, ts):
        a,b = (marginal(h,x[h], alpha) for h in range(2))
        sidak = (a[0]+b[0],a[-1]+b[-1])
        if min(n)==0:
            return [sidak]*3
        o = []
        for g in [gamma, 0.]:
            a,b = (set(marginal(h,x[h],g)) for h in range(2))
            tails = {}
            for k,q in zip(pars,joint):
                if k[0] in a and k[1] in b:
                    u,l = tails.get(sum(k),(0,0))
                    tails[sum(k)] = (max(u,sum(p for tt,p in zip(t,q) if tt>=ts)),
                                     max(l,sum(p for tt,p in zip(t,q) if tt<=ts)))
            valid = [j for j,(u,l) in tails.items() if min(u,l) >= (alpha-g)/2-1e-12]
            o.append((min(valid),max(valid)) if valid else (sum(x),sum(m)-sum(n)+sum(x)))
        return o+[sidak]
    expected = np.array([ref(x,ts) for x,ts in zip(data,t)])
    out = strat(*m,*n,data,alpha,gamma)
    np.testing.assert_array_equal(out,expected)
    cov = []
    for j in range(3):
        cov.append(min(sum(p for p,(l,u) in zip(q,out[:,j]) if l<=sum(k)<=u)
                       for k,q in zip(pars,joint)))
    assert min(cov)>=1-alpha
    # Also verify exact conditional coverage at the same n0,n1 for HG,
    # which is only required to cover *unconditionally* under SRS.
    hg_ci = unstrat(sum(m),sum(n),alpha)
    hg_cov = min(sum(p for p,(l,u) in zip(q,[hg_ci[sum(x)] for x in data]) if l<=sum(k)<=u)
                 for k,q in zip(pars,joint))
    return [*map(float,cov),float(hg_cov)],len(data)*len(pars),len(data)


def main():
    m = (9,13)
    results = []
    for size in (6,11):
        for n0 in range(max(0,size-m[1]),min(m[0],size)+1):
            for alpha,gamma in [(.05,.005),(.20,.07),(.05,0.)]:
                results.append(check(m,(n0,size-n0),alpha,gamma))
    # Verify unstratified SRS coverage for all totals/sample sizes in a small pool.
    M = sum(m)
    for n in range(M+1):
        ci = unstrat(M,n)
        for k in range(M+1):
            ok = sum(hg(M,k,n,x) for x,(lo,hi) in enumerate(ci) if lo<=k<=hi)
            assert ok>=.95
    # Betting check on bounded, non-binary values sampled in uniform order.
    # Evaluate the wealth directly on a dense grid and check the returned edges.
    z = np.array([0., .07, .12, .25, .34, .47, .64, .71, .95, 1.])
    rng = np.random.default_rng(58312)
    grid = np.linspace(0,1,201)
    zs = np.array([rng.permutation(z)[:8] for _ in range(32)])
    for a,(l,u) in zip(zs,bet(len(z),zs,.2)):
        wealth = np.ones((2,len(grid)))
        good = np.ones(len(grid),dtype=bool)
        for i,val in enumerate(a):
            prev = a[:i]
            v = (.25+sum((prev-(.5+sum(prev))/(1+i))**2))/(1+i)
            lam = sqrt(2*np.log(10)/(len(a)*v))
            mu = ((len(z)*grid-sum(prev))/(len(z)-i)).clip(0,1)
            with np.errstate(divide='ignore'):
                wealth[0] *= 1+np.minimum(lam,.5/mu)*(val-mu)
                wealth[1] *= 1-np.minimum(lam,.5/(1-mu))*(val-mu)
            good &= wealth.max(axis=0) < 10
        assert (good == ((grid>=l)&(grid<=u))).all()
    primary = results[::3]
    summary = dict(configurations=len(results), comparisons=sum(z[2] for z in results)*3,
                   weighted_cells=sum(z[1] for z in results), primary_minimum=np.min([z[0] for z in primary],axis=0).tolist())
    Path('results/audit.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(summary)


if __name__ == '__main__':
    main()
