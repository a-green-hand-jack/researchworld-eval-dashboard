"""Small exact cases and a raw-row refit check; not empirical study results."""
import itertools
import unittest

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

from box import Box
from datasets import panel
from model import BT, targets, budget


class FixedDesignTests(unittest.TestCase):
    def check_case(self, rows, home):
        p = panel('tiny', rows, home=home)
        b = BT(p)
        box = Box(b)
        for k in range(len(b.e) + 1):
            # Validate the grouped signed support independently.
            d = box.P[:, b.edge[b.e]] * b.sign[b.e]
            magnitudes = [np.maximum(0., np.sort(s, axis=1)[:, ::-1][:, :k]).sum(axis=1)
                          for s in (d, -d)]
            np.testing.assert_allclose(box.linear_edge_max(k), np.maximum(*magnitudes), atol=1e-12)
        for k in range(4):
            combos = list(itertools.chain.from_iterable(itertools.combinations(b.e, j)
                                                       for j in range(k + 1)))
            assert combos
            draws = np.stack([b.flipped(s) for s in combos])
            score_changes = np.stack([np.sum(b.X[b.edge[np.array(s, dtype=int)]] *
                                             b.sign[np.array(s, dtype=int), None], axis=0)
                                      for s in combos])
            for (i, j) in targets(b):
                c = b.contrast(i, j)
                path, pre = b.target(i, j)
                self.assertEqual(len(path), len(set(path)))
                self.assertTrue(set(path) <= set(b.e))
                linear = pre[min(k, len(pre) - 1)]
                np.testing.assert_allclose(linear, np.max(-score_changes @ (b.inv @ c)), atol=1e-12)
                real_loss = np.max((b.theta - draws) @ c)
                self.assertLessEqual(real_loss, b.safety_loss(k, pre, np.sqrt(c @ b.inv @ c)) + 1e-10)
                self.assertLessEqual(real_loss, box.loss(k, c, pre) + 1e-10)
        ids = b.e[:3]
        X = b.X[b.edge]
        y = p.y.copy()
        y[ids] = 1. - y[ids]
        def unsummed(t):
            z = X @ t
            return (np.logaddexp(0., z).sum() - y @ z + .5 * t @ t, X.T @ (expit(z) - y) + t)
        t = minimize(unsummed, b.theta, method='BFGS', jac=True, options={'gtol': 1e-11}).x
        np.testing.assert_allclose(b.flipped(ids), t, atol=5e-8, rtol=0.)

    def test_sparse_and_fractional(self):
        self.check_case([('a', 'b', y) for y in [1., 0., .5, 1.]] +
                        [('b', 'c', y) for y in [1., 0., 1., 1.]] +
                        [('a', 'c', .5), ('c', 'd', 1.)], False)

    def test_nuisance(self):
        self.check_case([('a', 'b', 1.), ('b', 'a', 0.), ('c', 'a', 0.), ('b', 'c', 1.),
                         ('b', 'c', 0.), ('b', 'a', 1.), ('c', 'b', 0.), ('a', 'c', 0.)], True)

    def test_half_up(self):
        self.assertEqual(budget(.01, 150, 65), 2)
        self.assertEqual(budget(.05, 100, 3), 3)


if __name__ == '__main__':
    unittest.main(verbosity=2)
