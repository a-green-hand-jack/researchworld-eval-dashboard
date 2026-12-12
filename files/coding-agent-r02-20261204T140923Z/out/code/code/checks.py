"""Run numerical and bookkeeping checks with `python code/checks.py`."""
import unittest
import numpy as np
from scipy.linalg import helmert
from scipy.special import softmax

import experiment as ex


class AuditChecks(unittest.TestCase):
    def test_quantile_matches_sorted_rank_including_ties(self):
        rng = np.random.default_rng(21)
        for n in (0, 8, 9, 19, 49, 99, 499):
            x = rng.integers(0, 9, (n, 3)).astype(float)
            x[x == 8] = np.inf
            rank = int(np.ceil(.9 * (n + 1)))
            expected = np.sort(x, axis=0)[rank-1] if rank <= n else [np.inf]*3
            np.testing.assert_equal(ex.order_quantile(x), expected)
        self.assertTrue(ex.pass_set(np.array([np.inf]), np.inf)[0])

    def test_inverse_ilr_and_jacobian(self):
        rng = np.random.default_rng(22)
        for m in (2,3,5,6):
            h = helmert(m)
            for _ in range(3):
                z = rng.normal(size=m-1)
                y = softmax(h.T @ z)
                np.testing.assert_allclose(ex.ilr(y.reshape(1,-1))[0], z, atol=1e-12)
                step = 1e-5 * np.eye(m-1)
                numeric = ((softmax((z + step) @ h, axis=1) - softmax((z - step) @ h, axis=1))/2e-5).T
                j = np.sqrt(np.linalg.det(numeric.T @ numeric))
                np.testing.assert_allclose(j, m*np.prod(y), rtol=1e-8)

    def test_boundary_weights_constant_within_cell(self):
        rng = np.random.default_rng(23)
        train = ex.sample(rng, 2000, 3, 2.8, True)
        model = ex.fit(train, True)
        g, t, b, y, _ = ex.sample(rng, 500, 3, 2.8, True)
        for gi in (0, 1):
            for bi in (0, 1):
                ix = (g == gi) & (b == bi)
                s = ex.evaluate_scores(t[ix], b[ix], y[ix], model[gi], True)
                if bi == 1:
                    self.assertTrue(np.isposinf(s['ilr']).all())
                    self.assertTrue(np.isfinite(s['clip']).all())
                for name, w in [('den05',.05),('den50',.50)]:
                    shift = np.log(w/.20 if bi else (1-w)/.8)
                    np.testing.assert_allclose(s[name] - s['den'], shift, rtol=0, atol=1e-12)
                    np.testing.assert_equal(ex.pass_set(s[name], ex.order_quantile(s[name])),
                                            ex.pass_set(s['den'], ex.order_quantile(s['den'])))

    def test_stratum_partition_and_no_integration_leak(self):
        # Altering the number of probes must not change coverage/fitted thresholds.
        first = ex.one_trial('B3', 0, 9, True)
        other = ex.one_trial('B3', 0, 11, True)
        self.assertTrue(any(a['mode'] == 'groupface' for a in first))
        for a,b in zip(first,other,strict=True):
            for key in ('coverage','low','high','face','face_hit0','face_hit1','full0','full1'):
                self.assertEqual(a[key], b[key])
            np.testing.assert_almost_equal(a['shifted'], .4*a['low'] + .6*a['high'])
            self.assertGreaterEqual(a['size1'],0)
            self.assertLessEqual(a['size1'],1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
