"""Independent validations: exhaustive subsets and infinitesimal left check."""
from fractions import Fraction as F
from itertools import combinations
from random import Random

from .frontier import aggregate, capped, exact_common, inverse, needed, replay


def brute_values(x, y, rule, weights=None):
    """Use only for tiny panels. Return optimum after at most each width."""
    m = len(x)
    out = [aggregate(x, rule, weights)]
    for k in range(1,m+1):
        best = out[-1]
        for idx in combinations(range(m), k):
            best = max(best, replay(x,y,idx,rule,weights))
        out.append(best)
    return out


def brute_even_scores(x, c, mode='absolute', left=False):
    """Optimal twice-median by width. Exact common-scale v and symbolic slopes.

    In left mode compare at c-epsilon with epsilon a positive infinitesimal,
    using (endpoint, negative left derivative) lexicographically. Independently
    enumerate every exact-width mask rather than testing threshold counts.
    """
    m, p = len(x), len(x)//2
    assert m%2 == 0 and (c > 0 or not left)
    y = capped(x, c, mode)
    d, v = exact_common((*x, *y, *(1-a for a in x)))
    starts = [ (a, 0) for a in v[:m] ]
    ends = []
    for j,b in enumerate(v[m:2*m]):
        slope = (d if mode=='absolute' and x[j]+c<=1 else
                 v[2*m+j] if mode=='headroom' else 0)
        ends.append((b,-slope if left else 0))
    out = [(-1,0)]*(m+1)
    for mask in range(1<<m):
        a,b = sorted(ends[j] if mask>>j&1 else starts[j] for j in range(m))[p-1:p+1]
        k = mask.bit_count()
        out[k] = max(out[k], (a[0]+b[0], a[1]+b[1]))
    for k in range(1,m+1):
        out[k] = max(out[k],out[k-1])
    return d,out


def check_even_frontier(x, t, f, mode):
    """Check every admissible width with six-task exhaustive optimization."""
    none = [k for k,c in enumerate(f) if c is None]
    if none:
        d,v = brute_even_scores(x, F(1), mode)
        assert v[max(none)][0] < 2*t*d
    for c in {v for v in f if v is not None}:
        ks = [k for k, z in enumerate(f) if z==c]
        d,v = brute_even_scores(x,c,mode)
        assert v[min(ks)][0] >= 2*t*d
        if c>0:
            d,v = brute_even_scores(x,c,mode,left=True)
            assert v[max(ks)] < (2*t*d,0), (x,t,f,c,v,max(ks))


def tiny_checks():
    rng = Random(53401)
    tests = 0
    for m in (1,2,3,4,6,8):
        for _ in range(30):
            x = tuple(F(rng.randrange(6),5) for _ in range(m))
            t = F(rng.randrange(13),10)
            c = F(rng.randrange(11),10)
            for mode in ('absolute','headroom'):
                y = capped(x,c,mode)
                for rule in ('mean','median','lower_median','lower_quartile'):
                    weights = (tuple(F(rng.randrange(1,5)) for _ in x)
                               if rule=='mean' and rng.randrange(2) else None)
                    f = inverse(x,t,rule,mode,weights)
                    brute = brute_values(x,y,rule,weights)
                    for strict in (False,True):
                        n,idx = needed(x,y,t,rule,strict,weights)
                        good = lambda v: (v>t if strict else v>=t)
                        assert n == next((k for k,b in enumerate(brute) if good(b)),None), (x,y,t,rule,strict)
                        if n is not None:
                            assert len(idx)==n and good(replay(x,y,idx,rule,weights))
                    assert [(z is not None and z<=c) for z in f]==[b>=t for b in brute]
                    for k,z in enumerate(f):
                        if z is None:
                            assert brute_values(x, capped(x,F(1),mode),rule,weights)[k]<t
                        else:
                            assert brute_values(x,capped(x,z,mode),rule,weights)[k]>=t
                            if z:
                                assert brute_values(x,capped(x,z-min(z,F(1,10**10)),mode),rule,weights)[k]<t
                    if rule=='median' and m%2==0:
                        check_even_frontier(x,t,f,mode)
                    tests += 1
    print(f'checked {tests} tiny instance / rule / cap-mode cases (seed 53401)')


if __name__=='__main__':
    tiny_checks()
