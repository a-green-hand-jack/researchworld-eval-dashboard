"""Enumerations on tiny finite populations: executable checks, not experiments."""
import itertools
import unittest

import numpy as np
from numpy.testing import assert_allclose

from sklearn.linear_model import Ridge

from methods import ItemCurves, aipw, balanced_blocks, block_cov, block_weights, difference, srs_cov


class DesignTests(unittest.TestCase):
    def setUp(self):
        self.y = np.array([[1,0,1,0,1,0,1], [0,1,0,1,0,1,1]], dtype=float)
        self.source = np.array([[0,1,1,1,0,1,0], [1,0,1,0,0,0,0], [1,1,1,1,1,1,1.]])
        self.block = balanced_blocks(np.c_[self.source.mean(0), np.arange(7)/7], 3)
        self.w = block_weights(self.block)

    def test_balanced_exhaustive(self):
        for k in range(1, 8):
            part = balanced_blocks(self.source.T, k)
            self.assertEqual(len(part), k)
            self.assertLessEqual(max(map(len, part)) - min(map(len, part)), 1)
            assert_allclose(np.sort(np.concatenate(part)), np.arange(7))

    def test_fixed_difference_covariance(self):
        mu = self.source.mean(0)
        draws = np.array([difference(self.y[:, i], np.array(i), self.w, mu)
                          for i in itertools.product(*self.block)])
        assert_allclose(draws.mean(0), self.y.mean(1), atol=1e-12)
        assert_allclose(np.cov(draws.T, bias=True), block_cov(self.y - mu, self.block), atol=1e-12)

    def test_srs_covariance(self):
        draws = np.array([self.y[:, i].mean(1) for i in itertools.combinations(range(7), 3)])
        assert_allclose(np.cov(draws.T, bias=True), srs_cov(self.y, 3), atol=1e-12)

    def test_crossfit_design_unbiased(self):
        fold = np.arange(len(self.block)) % 2
        curves = ItemCurves(self.source)
        ref = curves.prepare_crossfit(self.block, fold)
        draws = np.array([curves.crossfit(self.y[:, i], np.array(i), self.w, fold, ref)
                          for i in itertools.product(*self.block)])
        assert_allclose(draws.mean(0), self.y.mean(1), atol=1e-12)
        self.assertGreater(np.std(draws[:,0]), 0.)


    def test_srs_crossfit_unbiased(self):
        curves = ItemCurves(self.source)
        draws = [curves.srs_crossfit(self.y[:,i], np.array(i))
                 for i in itertools.permutations(range(7), 3)]
        assert_allclose(np.mean(draws,0), self.y.mean(1), atol=1e-12)

    def test_aipw_ridge_parity(self):
        i, j = [0,2,6], [1,3,4,5]
        src, obs = self.source[:,i], self.y[:,i]
        model = Ridge(alpha=10).fit(src.T, obs.T)
        explicit = model.predict(self.source[:,j].T).mean(0)
        explicit += (obs.T-model.predict(src.T)).mean(0)/(1+len(i)/len(j))
        assert_allclose(aipw(src, obs, self.source.mean(1), 7), explicit, atol=1e-12)


if __name__ == '__main__':
    unittest.main()
