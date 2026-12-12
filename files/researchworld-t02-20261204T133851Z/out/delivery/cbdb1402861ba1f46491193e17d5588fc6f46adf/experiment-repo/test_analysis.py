#!/usr/bin/env python3
"""Unit tests for endpoint bookkeeping, not experiments or reported measurements."""
import unittest

import numpy as np
import pandas as pd

from analyze import BASE, clocks, event, first_run, state
from intervals import basic, paired_binary, simultaneous
from stability import longest


def fixture(f,g):
    assert len(f)==len(g)
    steps = 25*np.arange(len(f))
    d = dict(id='test_case',study='test',p=31,block=0,width=64,policy='native',horizon=int(steps[-1]),step=steps)
    for key, mask in [('fit',f),('held',g)]:
        d.update({key+'_n':100,key+'_correct':100*np.asarray(mask),key+'_acc':mask,key+'_loss':0})
    return pd.DataFrame(d)


class Endpoints(unittest.TestCase):
    def test_exact_six_states_and_boundary(self):
        for f,g,s in [(None,None,'neither'),(None,0,'G_only'),(0,None,'F_only'),(25,0,'G_before_F'),
                      (0,0,'timely'),(0,499,'timely'),(0,500,'delayed')]:
            self.assertEqual(state(f,g),s)

    def test_late_onset_cap_and_prefix(self):
        f,g = [0,1,1,1,1,1,1,1],[0,0,0,0,0,1,1,1]
        h = clocks(fixture(f[:7],g[:7]))
        self.assertEqual((h['fit_onset'],h['fit_confirm'],h['fit_left']),(25,75,0))
        self.assertEqual((h['held_onset'],h['R_G'],h['state'],h['cap']),(None,100,'F_only',100))
        ext = clocks(fixture(f,g))
        self.assertEqual((ext['held_onset'],ext['held_confirm'],ext['R_G'],ext['cap']),(125,175,125,125))
        self.assertEqual(ext['held_attained'],1)
        self.assertEqual(ext['D'],ext['R_G']-ext['R_F'])

    def test_reversals(self):
        f,g = [1,1,1,0,1,1,0,0,0],[0,0,0,1,1,1,0,0,0]
        a = clocks(fixture(f,g))
        self.assertEqual((a['fit_reversal_onset'],a['held_reversal_onset']),(150,150))
        self.assertEqual((a['fit_below_to_gap_end'],a['fit_retained_to_gap_end']),(1,0))
        self.assertEqual(a['fit_below_after_confirm'],4)

    def test_evaluations_separate_from_updates(self):
        x = fixture(np.ones(9,dtype=int),[0,0,0,0,0,1,1,1,1])
        self.assertEqual(clocks(x)['held_onset'],125)
        alt = ('cad50',99,95,50,'held')
        self.assertEqual(clocks(x,alt)['state'],'F_only')
        self.assertEqual(clocks(x,alt)['cap'],100)

    def test_longer_streak_keeps_fit_confirmation_but_restricts_cap(self):
        x = fixture([0,0,1,1,1,1,1],[0,1,1,1,1,1,0])
        a = clocks(x,held_streak=6)
        self.assertEqual((a['fit_onset'],a['fit_confirm']),(50,100))
        self.assertEqual((a['cap'],a['R_F'],a['R_G'],a['held_onset']),(25,25,25,None))
        b = clocks(x,held_streak=5)
        self.assertEqual((b['held_onset'],b['held_confirm']),(25,125))
        self.assertEqual(b['held_below_after_confirm'],1)

    def test_sequence_index(self):
        mask = np.array([0,1,1,1,0,1,1,1,1],dtype=bool)
        self.assertEqual(first_run(mask),1)
        self.assertEqual(first_run(mask,4),5)
        self.assertIsNone(first_run(mask,51))
        self.assertEqual(longest(mask),4)
        ts = np.arange(len(mask))
        self.assertEqual(event(ts,mask,'k')['k_onset'],1)


class Intervals(unittest.TestCase):
    def test_no_discordance_not_zero_band(self):
        d = paired_binary(np.zeros(24))
        self.assertEqual((d['minus'],d['plus']),(0,0))
        self.assertGreater(d['hi'],0)
        self.assertAlmostEqual(d['lo'],-d['hi'])

    def test_all_discordance_strict_direction(self):
        d = paired_binary(-np.ones(24))
        self.assertEqual(d['lo'],-1)
        self.assertLess(d['hi'],0)

    def test_constant_and_bootstrap(self):
        x = np.arange(1,25)
        d = basic(x,(-24,24))
        self.assertLess(d['lo'],x.mean())
        self.assertGreater(d['hi'],x.mean())
        s = simultaneous(np.column_stack([x,-x]),[(-24,24)]*2)
        self.assertAlmostEqual(s[0]['hi'],-s[1]['lo'])
        z = simultaneous(np.column_stack([x,np.zeros(len(x))]),[(-24,24)]*2)
        self.assertIn('Bonferroni',z[1]['ci'])
        self.assertGreater(z[1]['hi'],0)


if __name__=='__main__':
    unittest.main()
