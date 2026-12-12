"""Checks of the exact, paired and holdout counting rules (not benchmark data)."""
import unittest

import numpy as np

from estimators import fraction, reason
from inference import cp, decision, difference, interval, mode, pair_events, resamples, useful
from lock import accept, threshold


class Estimands(unittest.TestCase):
    def test_dedicated_bounds(self):
        self.assertLess(cp(0,40)[2],.10)
        self.assertGreater(cp(0,40)[2],0)
        self.assertGreater(cp(40,40)[1],0)
        self.assertTrue(np.isnan(cp(0,0)[0]))
        self.assertEqual(decision(*cp(0,40)[1:],.10),'reliable')
        self.assertEqual(decision(*cp(40,40)[1:],.10),'unreliable')
        self.assertEqual(useful(cp(125,200),cp(2,125)),'useful')

    def test_cluster_fallback_honest_at_zero_event(self):
        n = 120
        bs = resamples(n,'fixture','zero',reps=600)
        z = np.zeros(n)
        one = np.ones(n)
        (est,lo,hi), kind = interval(z,one,bs,0,n)
        self.assertEqual(est,0.)
        self.assertGreater(hi,0.)
        self.assertIn('fallback',kind)
        (_,lo,hi), kind = difference(z,one,z,one,bs,0,n,0,n)
        self.assertLess(lo,0.)
        self.assertGreater(hi,0.)
        self.assertIn('fallback',kind)

    def test_acceptance_and_pair_counts(self):
        s = [(1,3,5),(1,3,5),(0,3,5),None]
        w = [True,True,False,False]
        a,x,a0,x0 = pair_events(s,w)
        self.assertAlmostEqual(a,1/6)
        self.assertAlmostEqual(x,a)
        self.assertEqual((a0,x0),(True,True))
        self.assertEqual(mode(s),((1,3,5),False,3))
        self.assertEqual(mode(s[1:]),((0,3,5),True,2))
        self.assertEqual(mode([None,None]),(None,False,0))

    def test_calibration_quantile_with_ties(self):
        r = threshold([1.,1.,2.,2.6,np.nan],5,.50)
        self.assertEqual(r['cut'],1.)
        self.assertEqual(r['equal_accept_prob'],.25)
        self.assertEqual(r['calibrated_coverage'],.50)
        em = np.array([True,True,True,True,False])
        a = accept([1.,1.,2.,2.6,np.nan],em,list('abcde'),[20]*5,'contrast','data','m',8,r)
        self.assertTrue(a[2] and a[3] and not a[4])
        self.assertEqual(threshold([np.nan],1,.5)['rule'],'none')

    def test_quantized_tie_signed_sets(self):
        phi = [0.,-.2,.2,.20000000000000004, .5]
        s,u,o = reason(phi)
        self.assertEqual(list(o[:3]),[4,1,2])
        self.assertEqual(u,(1,2,4))
        self.assertEqual(s,(3,8,14))
        ex = np.array([.43,.41,-.21,.20,0.])
        t,tu,_ = reason(ex)
        h,hu,_ = reason([.43,.41,-.19,.22,0.])
        self.assertFalse(fraction(h,hu,t,tu,ex,.005))
        self.assertTrue(fraction(h,hu,t,tu,ex,.011))
        h,hu,_ = reason([.43,.41,.19,.03,0.])
        self.assertFalse(fraction(h,hu,t,tu,ex,.05))


if __name__ == '__main__':
    unittest.main()
