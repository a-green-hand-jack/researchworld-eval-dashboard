"""Checks of the bounded case-fraction mixture and its null benchmark."""
import unittest

import numpy as np
from scipy.stats import binom

from shap_audit.calibrate import BET_FRACTIONS, bounded_case, log_e_above, rare_failure_null


class TestCalibration(unittest.TestCase):
    def test_log_mixture_matches_direct_formula(self):
        x = np.array([.2, .6, .9, 1.])
        p = .6
        expected = np.prod(1. + BET_FRACTIONS[:, None]*(x[None, :] - p)/p, axis=1).mean()
        self.assertAlmostEqual(np.exp(log_e_above(x, p)), expected, places=13)

    def test_inversion_at_boundaries_and_interior(self):
        hi_case = np.ones(192)
        lo, hi, label, *_ = bounded_case(hi_case)
        self.assertLess(lo, 1.)
        self.assertEqual((hi, label), (1., 'above'))
        self.assertAlmostEqual(log_e_above(hi_case, lo), -np.log(.025), places=9)
        lo_r, hi_r, label_r, *_ = bounded_case(1. - hi_case, .05)
        self.assertAlmostEqual(hi_r, 1. - lo, places=12)
        self.assertEqual((lo_r, label_r), (0., 'below'))
        x = np.array([.2, .62, .91, 1.])
        a, b, rule, *_ = bounded_case(x, x.mean())
        self.assertLess(a, x.mean())
        self.assertLess(x.mean(), b)
        self.assertEqual(rule, 'not_resolved')

    def test_ideal_bootstrap_counterexample(self):
        reported = rare_failure_null(192)
        self.assertEqual(reported['ideal_bootstrap_above_failures'], list(range(5)))
        self.assertAlmostEqual(reported['ideal_bootstrap_false_above'], binom.cdf(4, 192, .05))
        self.assertGreater(reported['ideal_bootstrap_false_above'], .025)
        self.assertEqual(reported['bounded_case_above_failures'], [0, 1])
        self.assertLessEqual(reported['bounded_case_false_above'], .025)
        self.assertLessEqual(reported['bounded_case_false_below'], .025)


if __name__ == '__main__':
    unittest.main()
