"""Small exhaustive and structural checks for the statistical audit."""
import unittest

import numpy as np
from scipy.stats import hypergeom

from analyze import (ALPHA, K_ALL, audit_indices, cell, choose, conditional_sign_lookup,
                     draw_design, interval_lookup)


class AnalysisTests(unittest.TestCase):
    def test_hypergeometric_coverage(self):
        # Sum full sampling laws, including zero variance and a census.
        for m, n in [(9, 2), (12, 5), (50, 28), (27, 27)]:
            lo, hi = interval_lookup(m, n)
            k = np.arange(n+1)
            for t in range(m+1):
                law = hypergeom.pmf(k, m, t, n)
                self.assertGreaterEqual(law[(lo<=t) & (t<=hi)].sum()+1e-12, 1-ALPHA)
                self.assertAlmostEqual(np.dot(law, k/n), t/m, places=12)

    def test_conditional_sign_size(self):
        # Check every feasible draw of discordances under every small null population.
        for m, h in [(15, 5), (31, 14), (32, 19)]:
            p = conditional_sign_lookup(m, h)
            self.assertEqual(p[0, 0], 1.)
            for d in range(1,h+1):
                k = np.arange(d+1)
                rej = p[d,:d+1] <= ALPHA
                for D in range(d,m-h+d+1):
                    for T in range(D//2+1):
                        law = hypergeom.pmf(k, D, T, d)
                        tail = np.cumsum(law[::-1])[::-1]
                        self.assertTrue(np.all(p[d,:d+1]+1e-12 >= tail))
                        self.assertLessEqual(law[rej].sum(), ALPHA+1e-12)

    def test_design_and_identity(self):
        rng = np.random.default_rng(77)
        N,n,h,R = 84,28,14,70
        s, a, p = draw_design(rng,R,N)
        s=s[:,:n]
        H=audit_indices(a,s,h)
        self.assertEqual(s.shape,(R,n))
        self.assertEqual(H.shape,(R,h))
        for ss,hh in zip(s,H):
            self.assertTrue(set(ss).isdisjoint(hh))
            self.assertEqual(len(set(hh)),h)
            self.assertEqual(len(set(ss)),n)
            np.testing.assert_equal(np.bincount(ss%14),np.full(14,n//14))
        bank = rng.integers(0,2,(N,K_ALL),dtype=np.int8)
        sc = bank[s].sum(axis=1)
        j = choose(sc,p)
        np.testing.assert_equal(j, sc.argmax(axis=1))
        x,w,target,_ = cell(bank,sc,j,n,np.full(R,bank.sum(axis=0).max()))
        for jj,y,ss in zip(j,target,s):
            complement = np.setdiff1d(np.arange(N),ss)
            self.assertAlmostEqual(y,bank[complement,jj].mean())
        self.assertAlmostEqual(x['gap'][0],(x['empirical_excess'][0]+x['library_regret'][0])*N/(N-n))


if __name__ == '__main__':
    unittest.main()
