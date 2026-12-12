"""Independent small-population and reduction fixtures; no Monte Carlo."""
from fractions import Fraction
from itertools import product
from math import comb
import unittest

import numpy as np

from intervals import all_intervals, fisher_cutoff, stratified, tails, METHODS
from report import relative, triple, wilson


def pmf(M, K, n, x):
    return Fraction(comb(K, x)*comb(M-K,n-x), comb(M,n)) if 0 <= x <= K and 0 <= n-x <= M-K else Fraction(0)


def direct(M, ns, xs):
    active = sum(n>0 for n in ns)
    c = fisher_cutoff(.025) if active==2 else .025 if active==1 else 0
    b = 1-.95**(1/(2*active)) if active else 0
    flo, fhi, ss = [], [], []
    for K in product(*(range(x, x+m-n+1) for m,n,x in zip(M,ns,xs))):
        exact = [[sum(pmf(m,k,n,j) for j in js) for js in (range(x,n+1), range(x+1))]
                 for m,k,n,x in zip(M,K,ns,xs)]
        if exact[0][0]*exact[1][0] >= c:
            flo.append(sum(K))
        if exact[0][1]*exact[1][1] >= c:
            fhi.append(sum(K))
        if all(p>=b for row in exact for p in row):
            ss.append(sum(K))
    return (min(flo),max(fhi)),(min(ss),max(ss))


class Fixtures(unittest.TestCase):
    def test_tails_fraction_reference(self):
        for m in range(1,12):
            for n in range(m+1):
                u, l = tails(m,n)
                for k, x in product(range(m+1), range(n+1)):
                    self.assertAlmostEqual(u[k,x], sum(pmf(m,k,n,y) for y in range(x,n+1)))
                    self.assertAlmostEqual(l[k,x], sum(pmf(m,k,n,y) for y in range(x+1)))

    def test_conditional_design_enumeration(self):
        M = (4,3)
        for ns in product(range(5), range(4)):
            ts = [tails(m,n) if n else None for m,n in zip(M,ns)]
            pairs = {}
            for xs in product(*(range(n+1) for n in ns)):
                pairs[xs] = stratified(M,np.array(ns),np.array(xs),ts)
                self.assertEqual(pairs[xs], direct(M,ns,xs))
            for K in product(range(5),range(4)):
                coverage = [Fraction(0), Fraction(0)]
                for xs, output in pairs.items():
                    weight = pmf(M[0],K[0],ns[0],xs[0])*pmf(M[1],K[1],ns[1],xs[1])
                    for j, (lo,hi) in enumerate(output):
                        if lo <= sum(K) <= hi:
                            coverage[j] += weight
                self.assertTrue(all(p >= Fraction(95,100) for p in coverage))

    def test_unconditional_design_enumeration(self):
        M=(4,3)
        for n in range(2,8):
            batches=[]
            for n1 in range(max(0,n-4),min(n,3)+1):
                for x0,x1 in product(range(n-n1+1),range(n1+1)):
                    batches.append(((n-n1,n1),(x0,x1),[-1]*(n1-x1)+[1]*x0+[0]*(n-n1+x1-x0)))
            # Enumerate all distinct residual orders, uniformly weighted given counts.
            from itertools import permutations
            full = [(ns,xs,o) for ns,xs,z in batches for o in sorted(set(permutations(z)))]
            ns, xs, z = map(np.array,zip(*full))
            out,_=all_intervals(M,ns,xs,z)
            cache = {}
            for alloc, counts, _ in full:
                key = (alloc, counts)
                cache[key] = cache.get(key,0)+1
            for K in product(range(5),range(4)):
                prob = np.zeros(5)
                for i, (alloc, counts, _) in enumerate(full):
                    w = (pmf(7,3,n,alloc[1])*pmf(4,K[0],alloc[0],counts[0])*
                         pmf(3,K[1],alloc[1],counts[1])/cache[(alloc,counts)])
                    k = sum(K)/7
                    prob += float(w)*((out[i,:5,0]<=k)&(out[i,:5,1]>=k))
                self.assertTrue(np.all(prob>=.95-1e-12), (n,K,prob,METHODS[:5]))

    def test_reduction_fixtures(self):
        a, b = np.array([1.,3.,5.]), np.array([2.,6.,10.])
        self.assertEqual(relative(a,b),(.5,.5,.5))
        self.assertEqual(relative(a,a),(0.,0.,0.))
        self.assertIsNone(relative(a,np.zeros_like(a)))
        self.assertEqual(triple(None), '---')
        self.assertIn('+0.1', triple((.001,.001,.001), True))
        self.assertEqual(wilson(0,10)[1],0)

if __name__ == '__main__':
    unittest.main()
