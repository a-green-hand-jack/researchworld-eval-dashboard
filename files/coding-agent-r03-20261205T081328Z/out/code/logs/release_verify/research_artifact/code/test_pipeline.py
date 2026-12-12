import unittest
import itertools
import numpy as np
from panels import covariance, onefactor, conditional, greedy, row_metrics, folds, exact
from replay import summarize_designs


class Smoke(unittest.TestCase):
    def test_covariance_from_overlaps_and_zero(self):
        x = np.array([[0., 0., np.nan, .1], [.5, .5, np.nan, .1], [1., 1., np.nan, .1],
                      [np.nan, 0., .9, .1]])
        mu, c, counts, overlap = covariance(x)
        self.assertEqual(list(counts), [3, 4, 1, 4])
        self.assertEqual(overlap[0, 2], 0)
        self.assertAlmostEqual(c[0, 1]/np.sqrt(c[0, 0]*c[1, 1]), .98*3/23)
        self.assertEqual(c[0, 2], 0)
        self.assertAlmostEqual(mu[0], .5)
        self.assertTrue((np.linalg.eigvalsh(c) > 0).all())
        self.assertTrue((np.linalg.eigvalsh(onefactor(c)) > 0).all())

    def test_trace_and_counterexample(self):
        c = np.array([[1., 0., 1.], [0., 1., 1.], [1., 1., 3.]])
        _, v1 = conditional(c, [2], [0])
        _, v2 = conditional(c, [1], [0])
        beta, v3 = conditional(c, [1, 2], [0])
        self.assertAlmostEqual(v1[0], 2 / 3)
        self.assertAlmostEqual(v2[0], 1.)
        self.assertAlmostEqual(v3[0], .5)
        self.assertGreater(v2[0] - v3[0], 1. - v1[0])
        self.assertEqual(greedy(np.eye(3), [2, 1], [0], 2, 'trace'), (1, 2))
        self.assertEqual(greedy(c, [1, 2], [0], 1, 'trace'), (2,))
        self.assertEqual(exact(c, [1, 2], [0], 1), (2,))
        # Exact Gaussian second moment, independently sampled from structural equations.
        u, v, e = np.random.default_rng(791).normal(size=(3, 200000))
        error = u - np.column_stack([v, u+v+e]) @ beta[:, 0]
        self.assertLess(abs(np.mean(error**2)-.5), .01)

    def test_missing_and_joint_scoring(self):
        x = np.array([[.5, np.nan, .6], [np.nan, .2, .6], [.5, .5, np.nan]])
        c = np.full((3, 3), .5) + np.eye(3)*.5
        mu = np.full(3, .5)
        a = row_metrics(x, mu, c, [0], [2], 0.)
        b = row_metrics(x, mu, c, [1], [2], 0.)
        self.assertEqual(a['n_revealed'].tolist(), [1, 0, 1])
        self.assertEqual(b['n_revealed'].tolist(), [0, 1, 1])
        self.assertEqual(a['n_target'].tolist(), b['n_target'].tolist())
        self.assertTrue(np.isnan(a['mae'][2]))
        self.assertAlmostEqual(b['mae'][1] - a['mae'][1], .15)
        a2 = row_metrics(x, mu, c, [], [1], 0.)
        r = summarize_designs([a, a2], 3)
        np.testing.assert_array_equal(r['n_designs'], [1, 2, 1])
        self.assertEqual(r['mae'][2], 0.)

    def test_group_split(self):
        g = np.repeat(list('abcdefgh'), [40, 60, 1, 2, 3, 5, 90, 1])
        f = folds(g, np.random.default_rng(4))
        for group in set(g):
            self.assertEqual(len(set(f[g == group])), 1)
        self.assertEqual(len(set(f)), 5)


if __name__ == '__main__':
    unittest.main()
