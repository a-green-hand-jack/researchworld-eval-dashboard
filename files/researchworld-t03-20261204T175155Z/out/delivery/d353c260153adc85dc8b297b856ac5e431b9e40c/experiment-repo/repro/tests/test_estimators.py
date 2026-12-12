"""Direct game checks and package cross-validation (no audit data needed)."""
import unittest

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.neural_network import MLPClassifier
from threadpoolctl import threadpool_limits

from shap_audit.estimate import (METHODS, PATH_PAIRS, build_plan, fit_plan, kernel_sample,
                                 leverage_sample, mask_bits)
from shap_audit.game import (ForestReference, brute_reference, enumerate_shap, exact_network_pairs,
                             interior_edge_weights)


def poly(x):
    return .2 + x @ np.array([.3, -.2, .07, -.04, .01, .05]) + .3 * x[:, 1] * x[:, 3] - .21 * np.prod(x[:, :3], axis=1)


class TestEstimators(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.threads = threadpool_limits(limits=1)

    @classmethod
    def tearDownClass(cls):
        cls.threads.restore_original_limits()

    def test_exact_polynomial(self):
        expected = np.array([.3 - .07, -.2 + .15 - .07, .07 - .07, -.04 + .15, .01, .05])
        vals = poly(mask_bits(np.arange(64), 6))
        np.testing.assert_allclose(enumerate_shap(vals, 6, interior_edge_weights(6)), expected, atol=1e-14)
        for method in METHODS:
            p = build_plan(method, np.array([1, 2, 3, 4, 5, 6]), 64, np.random.default_rng(32))
            phi, _ = fit_plan(p, vals[p.masks >> 1], vals[[0, -1]], 8)
            np.testing.assert_allclose(phi, [0, *expected, 0], atol=1e-14)

    def test_random_forests_and_mlp_against_full_grouped_enumeration(self):
        rng = np.random.default_rng(32)
        v = rng.normal(size=(160, 4))
        c = rng.integers(0, 4, size=160)
        z = np.column_stack((v, np.eye(4)[c])).astype(np.float32)
        y = (v[:, 0] * v[:, 1] + (v[:, 2] > 0) - .5 * c > .2).astype(int)
        group = np.array([0, 1, 2, 3, 4, 4, 4, 4], dtype=np.int32)
        bg = z[:16]
        forest = RandomForestClassifier(n_estimators=13, max_depth=6, random_state=23).fit(z, y)
        ref = ForestReference(forest, group, 5, bg)
        mlp = MLPClassifier(hidden_layer_sizes=(8, 4), solver='lbfgs', max_iter=500,
                            alpha=.1, random_state=23).fit(z.astype(float), y)
        for i in (0, 5, 34, 110):
            np.testing.assert_allclose(ref.pairs(z[i]).mean(0),
                                       brute_reference(forest, z[i], bg, group, 5), atol=2e-14)
            np.testing.assert_allclose(exact_network_pairs(mlp, z[i].astype(float), bg.astype(float), group, 5).mean(0),
                                       brute_reference(mlp, z[i].astype(float), bg.astype(float), group, 5), atol=2e-14)

    def test_identity_game_against_shap_kernel(self):
        # Clinical/credit conclusions never depend on this synthetic fixture.
        from shap import KernelExplainer
        x = np.ones(6)
        for cap in (20, 34, 60):
            for seed in (7, 31):
                with self.subTest(cap=cap, seed=seed):
                    np.random.seed(seed)
                    ref = KernelExplainer(poly, np.zeros((1, 6)))
                    val = ref.shap_values(x, nsamples=cap, l1_reg=0, silent=True)
                    np.random.seed(seed)
                    plan = build_plan('kernel', np.arange(6, dtype=np.int32), cap, np.random)
                    vals = poly(mask_bits(plan.masks, 6))
                    phi, rank = fit_plan(plan, vals, poly(np.array([x * 0, x])), 6)
                    self.assertEqual(rank, 5)
                    np.testing.assert_allclose(phi, val, atol=5e-13)

    def test_Leverage_budget_pairing_and_kernel_coverage(self):
        rng = np.random.default_rng(71)
        for d in range(6, 21):
            for cap in 2 * (d - 1) * PATH_PAIRS:
                if cap >= (1 << d) - 2:
                    continue
                for sampler in (leverage_sample, kernel_sample):
                    a, w = sampler(d, int(cap), rng)
                    self.assertEqual(len(a), cap)
                    self.assertEqual(len(a), len(np.unique(a)))
                    self.assertTrue(np.all(w > 0))
                    if sampler == leverage_sample:
                        np.testing.assert_array_equal(np.sort(a), np.sort(a ^ ((1 << d) - 1)))

    def test_permutation_on_quadratic(self):
        def predictor(z):
            return poly(z) + .21 * np.prod(z[:, :3], axis=1)
        p = build_plan('permutation', np.arange(6, dtype=np.int32), 20, np.random.default_rng(247))
        phi, _ = fit_plan(p, predictor(mask_bits(p.masks, 6)), predictor(np.array([[0] * 6, [1] * 6])), 6)
        np.testing.assert_allclose(phi, [.3, -.2 + .15, .07, -.04 + .15, .01, .05], atol=1e-14)


if __name__ == '__main__':
    unittest.main()
