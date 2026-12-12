"""Checks of endpoint and pair-count definitions on hand-computable fixtures."""
import unittest

import numpy as np

from shap_audit.analyze import error_difference, errors, interval, pair_counts, ratio, reason


class TestAnalysis(unittest.TestCase):
    def test_two_runs_can_agree_wrong(self):
        v = np.array([[1., -0.99, .2]])[:, None, :]
        x = np.array([[[-.99, 1., .2], [-.98, 1., .2], [1., -.99, .2], [1., -.99, .2]]])
        endpoints, label, _ = errors(x, v)
        agreed, wrong, denominator = pair_counts(label, endpoints['signed_top1'])
        self.assertEqual(denominator, 6)
        self.assertEqual(int(agreed[0]), 2)
        self.assertEqual(int(wrong[0]), 1)
        self.assertAlmostEqual(ratio(wrong, agreed, denominator)[0], .5)
        self.assertTrue(np.isnan(ratio(np.zeros(6), np.zeros(6), 6)[0]))

    def test_reason_ties_and_thresholds(self):
        ref = np.array([[[1., -.999, .01]], [[0., 0., 0.]]])
        est = np.array([[[.999, -1., .01], [1., -.999, .5]], [[0., 0., 0.], [.1, 0., 0.]]])
        end, _, _ = errors(est, ref)
        np.testing.assert_array_equal(end['signed_top1'], [[False, True], [True, False]])
        np.testing.assert_array_equal(end['near_tie_signed_top1'], [[True, True], [True, False]])
        np.testing.assert_array_equal(end['joint'], [[False, False], [True, False]])
        self.assertEqual(int(reason(np.array([1., -1., .0]))), 1)
        self.assertEqual(int(reason(np.zeros(3))), 6)

    def test_boundary_proportion_interval_reports_uncertainty(self):
        p, low, hi = interval(np.ones(192), bounded=True)
        self.assertAlmostEqual(p, 1.)
        self.assertLess(low, 1.)
        self.assertGreater(low, .95)
        self.assertEqual(hi, 1.)
        p, low, hi = ratio(np.zeros(192), np.ones(192), 1)
        self.assertEqual((p, low), (0., 0.))
        self.assertGreater(hi, 0.)

    def test_error_contrast_and_zero_agreement(self):
        err = np.tile([.25, .50, 0., .25], 10)
        agree = np.tile([20, 10, 30, 20], 10)
        wrong = np.tile([2, 1, 0, 3], 10)
        out = error_difference(err, wrong, agree, 30)
        self.assertAlmostEqual(out[0], .25 - 6. / 80)
        self.assertTrue(out[1] < out[0] < out[2])
        self.assertTrue(np.isnan(error_difference(err, np.zeros(40), np.zeros(40), 30)[0]))


if __name__ == '__main__':
    unittest.main()
