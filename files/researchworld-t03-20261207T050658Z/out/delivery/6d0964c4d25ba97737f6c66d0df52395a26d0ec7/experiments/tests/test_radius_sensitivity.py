import unittest
from math import log, sqrt

import pandas as pd

from tools.radius_sensitivity import derive, fixed_roster_bounds, kl_bounds, limits


class RadiusSensitivity(unittest.TestCase):
    def test_boundary_limits_are_not_zero_width(self):
        n, tail = 28, .05 / 4
        lo, hi = kl_bounds(0, n, tail)
        self.assertEqual(lo, 0.)
        self.assertAlmostEqual(hi, 1 - tail ** (1 / n))
        lo, hi = kl_bounds(1, n, tail)
        self.assertAlmostEqual(lo, tail ** (1 / n))
        self.assertEqual(hi, 1.)
        p = 2 / (24 * 16)
        _, u = kl_bounds(p, 24, tail)
        self.assertAlmostEqual(24 * (p * log(p / u) + (1 - p) * log((1 - p) / (1 - u))), -log(tail))
        self.assertGreater(u, p)

    def test_fixed_roster_and_floor(self):
        lo, hi = fixed_roster_bounds(.21634615384615385, 65, 28, 16, .05)
        self.assertAlmostEqual((hi - lo) / 2, sqrt(log(40) * (1 / 1040 + 1 / 448) / 2))
        self.assertEqual(limits(lo, hi, True)['decision'], 'supports_practical_gap')
        self.assertEqual(limits(lo, hi, False)['decision'], 'unresolved')
        self.assertEqual(limits(-.09, .07, True)['decision'], 'rules_out_practical_gap')

    def test_key_grid_and_nonreturn_partition(self):
        scored = pd.DataFrame([
            ('f', 0, 'fragile', False, False, True), ('f', 1, 'fragile', False, True, True),
            ('i', 0, 'intermediate', True, True, True), ('i', 1, 'intermediate', True, True, True),
            ('s', 0, 'separated', True, True, True), ('s', 1, 'separated', True, True, True),
        ], columns=['case', 'repeat', 'stratum', 'signed', 'valid', 'known'])
        anchor = dict(dataset='fixture', model='GBT', cap=128, method='KERNEL', decision='unresolved',
                      support={'eligible': 3}, unclassified=0, stratum_floor=20, stratum_floor_met=False,
                      difference={'estimate': 1.}, strata=[dict(stratum=s, support={'eligible': 1, 'scheduled': 2},
                            signed_failure={'estimate': float(n > 0)}, mismatch_count=n, nonreturn_count=n)
                            for s, n in [('fragile', 1), ('intermediate', 0), ('separated', 0)]])
        r = derive(scored, anchor, 2)
        self.assertEqual(r['estimate'], 1.)
        self.assertEqual(r['strata']['fragile']['nonreturns'], 1)
        self.assertEqual(r['fixed_roster']['decision'], 'unresolved')
        self.assertEqual(r, derive(scored.sample(frac=1, random_state=7), anchor, 2))
        with self.assertRaisesRegex(ValueError, 'keyed case-repeat grid'):
            derive(pd.concat([scored.iloc[1:], scored.iloc[1:2]]), anchor, 2)
        with self.assertRaisesRegex(ValueError, 'known truth'):
            derive(scored.assign(known=False), anchor, 2)


if __name__ == '__main__':
    unittest.main()
