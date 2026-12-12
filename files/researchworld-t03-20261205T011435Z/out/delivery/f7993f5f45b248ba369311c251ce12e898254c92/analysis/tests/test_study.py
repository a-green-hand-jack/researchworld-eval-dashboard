import unittest
import numpy as np
import pandas as pd

from shapstudy.game import Game, exact_enumerate
from shapstudy.inference import Metric, cp, interval, paired, selective_decision
from shapstudy.pilot import fixtures
from shapstudy.run import apply_threshold, fit_threshold, pair_noise
from shapstudy.samplers import antithetic, booked, displays, leverage_design, rank_independent
from shapstudy.summarize import repeat_agreement, mode_row


class TestGame(unittest.TestCase):
    def test_numeric_fixtures(self):
        self.assertLess(max(fixtures().values()),1e-12)

    def test_additivity_zero_antithetic_variance(self):
        d=6; a=np.arange(1<<d)[:,None]&(1<<np.arange(d))!=0
        v=a@np.arange(d)+a[:,2]*a[:,3]*2-a[:,1]*a[:,4]*3
        phi=exact_enumerate(v,d)
        np.testing.assert_allclose(pair_noise(v,phi,d),0,atol=1e-24)
        x=np.ones(d,np.float32); b=np.zeros((2,d),np.float32)
        ans=antithetic(Game(lambda mat: v[mat.astype(int)@(1<<np.arange(d))],x,b),8,73,1e-9)
        np.testing.assert_allclose(ans.phi,phi,atol=1e-12)
        self.assertEqual(ans.unique_masks+ans.reused_masks,booked(d,8))
        self.assertTrue(ans.scores['split_half'])

    def test_ordered_ties_and_zero(self):
        self.assertEqual(displays([0.,-1.,1.,0.],1e-9),((0,0),(1,-1),(2,1)))

    def test_rank_minimum_budget_can_never_verify(self):
        d=10
        x=np.ones(d,np.float32); b=np.zeros((32,d),np.float32)
        a=rank_independent(Game(lambda mat: mat@np.arange(d),x,b),2,31,1e-9)
        self.assertEqual(a.scores['independent_draws_per_field'],1)
        self.assertFalse(a.scores['rank_verified'])
        self.assertEqual(a.requested_masks,a.unique_masks+a.reused_masks+a.skipped_masks)

    def test_leverage_complements_hard_cap_and_weights(self):
        for d in (10,20):
            for p in (2,8,24):
                masks,w=leverage_design(d,booked(d,p),773)
                self.assertEqual(len(masks)+2,booked(d,p))
                ws=dict(zip(masks,w)); self.assertEqual(len(ws),len(masks))
                self.assertTrue(all(ws[m]==ws[m^((1<<d)-1)] for m in masks))


class TestInference(unittest.TestCase):
    def test_empty_and_all_accepted_risk(self):
        x=np.zeros((40,16),dtype=bool); y=~x
        self.assertTrue(np.isnan(Metric.attempts(x,x).exact()[0]))
        m=Metric.attempts(x,y)
        self.assertEqual(interval(m)[-1],'dedicated_CP_fallback')
        self.assertGreater(cp(0,40)[1],0.)
        self.assertLess(cp(40,40)[0],1.)
        self.assertEqual(selective_decision(Metric.attempts(y,y),m),'demonstrated')
        self.assertGreater(paired(m,m)[2],0.)  # no zero-width empirical CI from a constant sample

    def test_average_mass_before_dividing(self):
        accept=np.zeros((2,16),dtype=bool); accept[0,:]=True; accept[1,8]=True
        wrong=np.zeros_like(accept); wrong[1,8]=True
        self.assertAlmostEqual(Metric.attempts(wrong,accept).point(),1/17)

    def test_two_run_agreement(self):
        on=np.ones((2,16),dtype=bool); cs=np.ones(on.shape,dtype=int)
        cs[1,8:]=2
        correct=np.zeros_like(on); correct[1,8:]=True
        base=dict(dataset='toy',model='toy',method='toy',pairs=2,n_cases=2,booked_masks=42)
        a=repeat_agreement(base,on,correct,cs)
        self.assertEqual(a['n_distinct_pairs'],240)
        self.assertAlmostEqual(a['repeat_agree_rate'],(120+56)/240)
        self.assertAlmostEqual(a['repeat_wrong_agree_rate'],(120+28)/240)
        self.assertAlmostEqual(a['repeat_wrong_given_agree_rate'],148/176)
        self.assertEqual(a['dedicated_agree_n'],2)
        self.assertEqual(a['dedicated_wrong_agree_n'],1)
        self.assertEqual(mode_row(np.array([4,1,4,1]),np.ones(4,dtype=bool)),(1,True))

    def test_calibration_ties_and_invalid_scores(self):
        scores=np.array([2,1,1,0,np.nan]); rule=fit_threshold(scores,.4)
        self.assertAlmostEqual(rule['tie_probability'],.5)
        got=apply_threshold(scores,rule,np.array([.9,.1,.9,.1,.0])); np.testing.assert_equal(got,[True,True,False,False,False])
        rule=fit_threshold(scores,.95)
        self.assertFalse(rule['attainable']); self.assertEqual(rule['mode'],'all_finite')


if __name__=='__main__': unittest.main()
