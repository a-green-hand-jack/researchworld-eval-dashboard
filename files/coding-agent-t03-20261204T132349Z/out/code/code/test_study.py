import itertools
import unittest

import numpy as np

from study import exact, kernel_draw, kernel_fit, perm_draw, rng
from summarize import reason, outcomes


class Toy:
    def __init__(self, d, fun):
        self.d, self.fun = d, fun
        self.empty = fun(np.zeros((1,d), dtype=bool))[0]
        self.full = fun(np.ones((1,d), dtype=bool))[0]

    def __call__(self, masks):
        return self.fun(masks)


class AuditChecks(unittest.TestCase):
    def test_exact_vs_exhaustive_paths(self):
        g = Toy(4, lambda m: 3 + 2*m[:,0] - 2*m[:,2] + 7*m[:,:3].prod(1) - 3*m.prod(1))
        direct = np.zeros(g.d)
        for path in itertools.permutations(range(g.d)):
            mask = np.zeros((g.d+1, g.d), bool)
            for j,item in enumerate(path, 1):
                mask[j:, item] = True
            direct[list(path)] += np.diff(g(mask))
        np.testing.assert_allclose(exact(g, chunk=3), direct/24, atol=1e-12)

    def test_both_paired_estimators_exact_for_quadratic(self):
        g = Toy(4, lambda m: 2 + 3*m[:,0] - 2*m[:,2] + 7*m[:,0]*m[:,2] + 3*m[:,1]*m[:,2])
        truth = [6.5, 1.5, 3., 0.]
        np.testing.assert_allclose(exact(g), truth, atol=1e-12)
        draws = perm_draw(g, 8, rng(900))
        np.testing.assert_allclose(draws.reshape(-1,2,4).mean(axis=1), np.tile(truth,(4,1)), atol=1e-12)
        k = kernel_draw(g, 64, rng(901))
        phi, rank = kernel_fit(g, k, 0, 64)
        self.assertEqual(rank, 3)
        np.testing.assert_allclose(phi, truth, atol=1e-12)

    def test_budget_and_efficiency(self):
        g = Toy(5, lambda m: .15 - .4*m[:,0]*m[:,1]*m[:,3] + .6*m[:,:4].prod(1))
        p = 16
        k = kernel_draw(g, p, rng(905))
        self.assertEqual(k[0].shape, (p*(g.d-1),g.d))
        self.assertTrue(np.all(k[0][::2] == ~k[0][1::2]))
        np.testing.assert_allclose(perm_draw(g, p, rng(906)).sum(axis=1), g.full-g.empty, atol=1e-12)
        np.testing.assert_allclose(kernel_fit(g, k, 0,p)[0].sum(), g.full-g.empty, atol=1e-12)

    def test_signed_set_with_deterministic_ties_and_joint(self):
        a = np.array([[3, -2, 7, 1], [7, -2, 3, 1], [7, 2, 3, 1], [7, -2, 1, 3]])
        code = reason(a)
        self.assertEqual(code[0], code[1])
        self.assertNotEqual(code[1], code[2])
        self.assertNotEqual(code[1], code[3])
        self.assertEqual(reason(np.array([7, -2, 1, 1])), reason(np.array([7, -2, 1, .999])))
        ref = a[:1,None,:]
        guess = a[None,None,None,None,:,:]
        hit, err, joint = outcomes(guess, ref)
        self.assertEqual(hit.flatten().tolist(), [True, True, False, False])
        self.assertEqual(joint.flatten().tolist(), [True, False, False, False])
        self.assertGreater(err.ravel()[1], .20)


if __name__ == '__main__':
    unittest.main()
