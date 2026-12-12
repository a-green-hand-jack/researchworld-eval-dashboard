"""Hand/combinatorial checks independent of the production test routines."""
from itertools import combinations, product
from math import comb
import unittest

import numpy as np

from audit import (betting, costs, decisions, exact_accuracy_interval, exact_critical,
                   exact_p, exceeds)
from run import choices, episode_outputs, make_sim_panel, permutations


def choose(a,b):
    return comb(a,b) if 0 <= b <= a else 0


def upper_tail(M,U,b,W):
    return sum(choose(U,j)*choose(M-U,b-j) for j in range(W,b+1))/choose(M,b)


class AuditTests(unittest.TestCase):
    def test_exact_p_and_cutoff_exhaustive(self):
        for R in (3,5,6,8):
            for t in range(1,R+1):
                for b in range(t+1):
                    for denom in (0,2,50):
                        # Enumerate *all* feasible populations, including wins
                        # strictly below the maximal admissible value.
                        pp=[]
                        for W in range(b+1):
                            p=max(upper_tail(M,U,b,W)
                                  for M in range(R+1) for U in range(M+1)
                                  if M >= b and R-M >= t-b
                                  and not exceeds(2*U-M,R,denom))
                            pp.append(p)
                            self.assertAlmostEqual(p,exact_p(R,t,b,W,denom),places=13)
                        for level in (0.05,0.01,0.5):
                            # Avoid exact binary-float equality in test oracle;
                            # scipy high/low floating tail sides vary at equality.
                            if any(abs(x-level)<1e-13 for x in pp):
                                continue
                            critical=next((W for W,p in enumerate(pp) if p<=level),b+1)
                            self.assertEqual(critical,exact_critical(R,t,b,denom,level))

    def test_accuracy_inversion_and_census(self):
        R=11
        a=.05
        for t in (1,3,8,11):
            counts=np.arange(t+1)
            low,high=exact_accuracy_interval(R,t,counts,a)
            for c in counts:
                kept=[K for K in range(R+1)
                      if upper_tail(R,K,t,c)>=a/2 and upper_tail(R,R-K,t,t-c)>=a/2]
                self.assertEqual(min(kept),low[c]); self.assertEqual(max(kept),high[c])
            for K in range(R+1):
                prob=sum(choose(K,c)*choose(R-K,t-c) for c in counts if low[c]<=K<=high[c])/choose(R,t)
                self.assertGreaterEqual(prob,1-a)

    def test_betting_hand_and_full_horizon(self):
        # N=6, gain threshold 1/2 on the *four-row complement*, selected
        # search difference +1. Full-panel D-null total is 1+4/2=3.
        d=np.asarray([[1,0,1,-1,1,1], [-1,1,0,1,-1,0]],dtype=np.int8)
        n,N,K=2,6,4
        g=[.1,.6,.95]
        looks=[1,2,3,4]
        A,H,F,S=betting(d,n,N,K,looks,2,g)
        for ep in range(len(d)):
            for t in range(5):
                l_a=[]; l_h=[]; l_f=[]
                for li,lam in enumerate(g):
                    full_bound=(sum(d[ep,:n])+2+N)/2
                    path=(1+d[ep])/2
                    sa=au=1.
                    for r in range(n+t):
                        null_at_r=min(1.,max(0.,(full_bound-sum(path[:r]))/(N-r)))
                        if r<n: sa *= 1+lam*(path[r]-null_at_r)
                        else: au *= 1+lam*(path[r]-null_at_r)
                    l_a.append(au)
                    l_f.append(au*sa/K)
                    l_h.append(au*(1+sa/K)/2)
                    self.assertAlmostEqual(S[ep,li],np.log(sa/K),places=13)
                for calc,expected in zip([A,H,F],[l_a,l_h,l_f]):
                    self.assertAlmostEqual(calc[ep,t],np.log(np.mean(expected)),places=13)
        certs,*_=decisions(d,np.array([1,0]),n,N,K,looks,2,g,.05)
        self.assertTrue(all(first[1]==-1 for first in certs.values()))
        # Complement gain of first row is exactly 1/2: census can't certify.
        self.assertTrue(all(certs[m][0]==-1 for m in ('audit','hybrid','pooled','exact_group','exact_fixed')))
        certs,*_=decisions(d,np.array([1,0]),n,N,K,looks,0,g,.05)
        self.assertTrue(all(certs[m][0]==4 for m in ('audit','hybrid','pooled','exact_group','exact_fixed')))
        self.assertEqual(costs(certs['hybrid'],np.array([False,True]),'hybrid',4).tolist(),[4,0])

    def test_erm_and_generator(self):
        y=np.array([[0,1,1],[1,1,1],[0,0,1],[1,0,0],[1,1,0]],dtype=np.int8)
        p=np.array([[0,1,2,3,4],[1,3,0,2,4]])
        np.testing.assert_array_equal(choices(y,p,2,np.arange(3)),[1,0])
        ep=episode_outputs(y,p,2,np.arange(3),[1,3],[0,50],[.1,.8],.05,[1,3])
        np.testing.assert_array_equal(ep['oracle_correct'],[1,1])
        np.testing.assert_array_equal(ep['oracle_default_correct'],[2,1])
        np.testing.assert_array_equal(ep['fixed_acc_hi_count_3'],ep['oracle_correct'])
        np.testing.assert_array_equal(ep['fixed_acc_lo_count_3'],ep['oracle_correct'])
        for dep in (0,.8):
            sy,m=make_sim_panel(512,32,.2,[0],dep,1024)
            np.testing.assert_array_equal(sy.sum(axis=0),256)
            np.testing.assert_array_equal((sy[:,1:]!=sy[:,[0]]).sum(axis=0),102)
            keys=permutations(512,256,86895,300)
            z=episode_outputs(sy,keys,128,np.arange(32),[16,128],[0],[.1,.8],.05)
            self.assertTrue(np.all(z['oracle_correct']<=z['oracle_default_correct']))


if __name__ == '__main__':
    unittest.main()
