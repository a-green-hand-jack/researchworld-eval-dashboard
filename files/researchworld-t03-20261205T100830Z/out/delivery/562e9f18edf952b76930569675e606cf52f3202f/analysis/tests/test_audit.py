import unittest

import numpy as np
from numpy.testing import assert_allclose, assert_array_equal

from audit.outcomes import (adjudicate, clopper_pearson, exact_info, rank_counts, rank_policy,
                            repeat_pairs, signed_reason)
from audit.summarize import reduce_cell
from audit.validate import fixtures


class TestEstimators(unittest.TestCase):
    def test_real_estimators_and_shapley_fixtures(self):
        fixtures()


class TestDecision(unittest.TestCase):
    def test_exact_ties_threshold_and_invalid(self):
        truth = np.array([[.2, -.2, 0], [0, 1e-8, 0], [.2, 0, 0]])
        info = exact_info(truth)
        assert_array_equal(info['status'], ['tied', 'null', 'unique'])
        out = np.array([[[.2, -.2, 0], [0, -.3, 0], [0, .3, 0]],
                        [[0, 1e-8, 0], [.3, 0, 0], [0, np.nan, 0]],
                        [[0, 0, 0], [-.3, 0, 0], [.3, 0, 0]]])
        labels = signed_reason(out)
        assert_array_equal(labels, [[1, -2, 2], [0, 1, 0], [0, -1, 1]])
        d, c, w, regret = adjudicate(labels, truth, info)
        assert_array_equal(d, labels != 0)
        assert_array_equal(c, [[1, 1, 0], [0, 0, 0], [0, 0, 1]])
        assert_array_equal(w, [[0, 0, 1], [0, 1, 0], [0, 1, 0]])
        assert_allclose(regret, [[0, 0, .4], [np.nan] * 3, [np.nan, .4, 0]])

    def test_both_wrong_is_not_wrong_agreement(self):
        label = np.array([[1, -2, 2, 2, 0], [0, 0, 0, 0, 0]])
        truth = np.array([[.3, 0], [0, 0]])
        w = (label != 0) & (label != 1)
        # Distinct wrong labels are retained as separate reason codes.
        full = np.array([[[.3, 0], [0, -.3], [0, .3], [0, .3], [np.nan, 0]],
                         [[0, 0]] * 5])
        p = repeat_pairs(label, w, label == 1, full, truth)
        assert_array_equal(p['pairs'], [10, 10])
        assert_array_equal(p['agree'], [1, 0])
        assert_array_equal(p['wrong_agree'], [1, 0])
        assert_array_equal(p['both_wrong'], [3, 0])
        assert_array_equal(p['faithful_wrong'], [3, 0])
        assert_array_equal(p['valid_pairs'], [6, 10])
        dif = [(i, j) for i in range(4) for j in range(i)]
        sq = sum(np.sum((full[0, i] - full[0, j]) ** 2) for i, j in dif)
        cross = sum((full[0, i] - truth[0]) @ (full[0, j] - truth[0]) for i, j in dif)
        assert_allclose(p['run_diff_sq'], [sq, 0])
        assert_allclose(p['cross_error_inner'], [cross, 0])

    def test_ranking_and_reachability(self):
        w = np.array([[1, 1], [2, 0], [0, 2]])
        case = np.array([1, 0, 0])
        err = np.array([1, 0, 1])
        q = np.arange(1, 5)
        assert_allclose(rank_counts(w, case, err, q), [[1, 1, 2, np.nan], [0, 0, 1, 2], [1, 2, np.nan, np.nan]])
        score = np.ones((2, 2))
        available = np.array([[1, 1], [1, 0]], dtype=bool)
        wrong = np.array([[0, 1], [1, 0]], dtype=bool)
        key = np.array([[2, 3], [1, 0]], dtype=np.uint64)
        results, _, ids = rank_policy(score, available, wrong, key, w, [.5, 1.])
        assert_array_equal(ids, [2, 0, 1])
        self.assertEqual((results[0]['risk']['point'], results[0]['risk']['den']), (.5, 2))
        self.assertEqual((results[1]['risk']['point'], results[1]['risk']['empty_boot']), (None, 2))
        self.assertIsNone(clopper_pearson(0, 0)['high_95'])
        self.assertAlmostEqual(clopper_pearson(0, 200)['high_95'], 1 - .05 ** (1 / 200))

    def test_reducer_join_and_denominators(self):
        truth = np.array([[.2, 0, 0], [.2, 0, 0]])
        # Four full appearances. The fixed quota of two differs by exactly one error.
        a = np.array([[[.9, -1., .3], [.7, .5, 0]], [[.25, 0, 0], [.15, 0, 0]]])
        b = np.array([[[-1.1, -.8, .3], [.7, .5, 0]], [[.25, 0, 0], [.15, 0, 0]]])
        y = np.stack(((a + b) / 2, a, b), axis=2)
        cost = np.zeros((2, 2, 3, 7), dtype=int)
        weights = np.tile([[1, 1]], (20, 1))
        rs, _, case = reduce_cell('german-rf', 'permutation', 8, y, cost, truth, exact_info(truth),
                                  np.arange(4).reshape(2, 2), weights, np.zeros((2, 2), dtype=int),
                                  'german', {'score': 'fixture'})
        self.assertEqual(rs['full']['strict_risk']['point'], .25)
        assert_array_equal(case['wrong'], [1, 0])
        comparison = next(p for p in rs['selectors']['split_minus_margin'] if p['target'] == .5)
        self.assertEqual(comparison['risk_difference']['point'], -.5)
        self.assertEqual(comparison['risk_difference']['den'], 2)
        self.assertEqual(comparison['shared_selected_episodes'], 1)


if __name__ == '__main__':
    unittest.main()
