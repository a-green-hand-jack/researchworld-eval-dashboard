"""Independent small-case numerical and enumeration checks: python -m gate.tests."""
from itertools import product
import unittest

import numpy as np
from numpy.testing import assert_allclose
from scipy import sparse
from scipy.integrate import quad
from scipy.stats import norm

from .config import CURVATURE, KNOT, SIGMA, ht_reference_status, panel, truth, truth_function
from .estimators import (arm_factual, arm_geometry, arm_interaction, boost_fit, exposure_stats,
                         geom_metrics, sign_posterior_variance, snipe_weights)
from .graphs import Design, ht_exact, make_designs, sbm_probabilities
from .summarize import Ledger, wilson


class AnalysisChecks(unittest.TestCase):
    def test_weights_and_kernel_independent(self):
        gen = np.random.default_rng(342442)
        for k in range(2, 18):
            for _ in range(10):
                q = gen.uniform(0., 1., k)
                g = arm_geometry(q)
                X = np.column_stack([np.ones(k), q])
                w = np.ones(2)@np.linalg.pinv(X)
                assert_allclose(w, g.endpoint, atol=1e-10)
                assert_allclose(w@X, [1, 1], atol=1e-10)
                assert_allclose(w@w, 1/k+(1-q.mean())**2/np.sum((q-q.mean())**2), atol=1e-10)
                grid = np.sort(np.r_[0., q, 1.])
                kernel = 1-grid - np.maximum(0., q[None, :]-grid[:, None])@w
                self.assertGreaterEqual(kernel.min(), -1e-10)
                T = np.trapezoid(kernel, grid)
                assert_allclose(T, (1-w@q**2)/2, atol=1e-10)
                if k >= 3:
                    Z = np.c_[X, q*q]
                    assert_allclose(np.ones(3)@np.linalg.pinv(Z), g.w_quad, rtol=1e-7, atol=1e-9)

    def test_rank_zero_exposure_rule(self):
        self.assertEqual(arm_geometry(np.array([])).status, 'empty')
        self.assertEqual(arm_geometry(np.array([.7, .7])).status, 'constant_interior')
        self.assertIsNone(arm_geometry(np.array([.7, .7])).w_quad)
        g = arm_geometry(np.array([1., 1.]))
        self.assertEqual(g.status, 'endpoint_only')
        assert_allclose(g.endpoint, [.5, .5])
        g = arm_geometry(np.array([1., .7, .7, 1.]))
        self.assertEqual(g.status_quad, 'two_levels_endpoint')
        assert_allclose(g.w_quad, [.5, 0., 0., .5])
        self.assertIsNone(arm_factual(g, np.arange(4.), np.array([.6]), quad=True))
        assert_allclose(arm_factual(g, np.arange(4.), np.array([1., .7]), quad=True), [1.5, 1.5])
        g = arm_geometry(np.array([.8, .7]))
        self.assertEqual(g.status_quad, 'two_levels_interior')
        self.assertIsNone(g.w_quad)
        self.assertIsNotNone(g.endpoint)
        self.assertEqual(arm_interaction(np.ones(3), np.arange(3.), np.arange(3.)), (1., 'rank_def_endpoint'))
        self.assertTrue(np.isnan(arm_interaction(np.array([.5, .5]), np.arange(2.), np.arange(2.))[0]))

    def test_witness_and_residual_integration(self):
        z = np.array([0, 0, 0, 0, 1, 1, 1, 1], dtype=np.int32)
        q = np.array([.2, .4, .4, .6, .35, .6, .8, 1.])
        G = [arm_geometry(q[z==a]) for a in (0, 1)]
        gg = geom_metrics(G, SIGMA, CURVATURE)
        for response in ('affine', 'quadratic', 'cubic'):
            mu = truth_function(response, z, q, None, None)
            f = G[1].endpoint@mu[z == 1]-G[0].endpoint@mu[z == 0]
            self.assertLessEqual(abs(f-truth(response)), gg['B']+1e-10)
            if response == 'affine':
                assert_allclose(f-truth(response), 0., atol=1e-10)
            if response == 'quadratic':
                assert_allclose(f-truth(response), -gg['B'], atol=1e-10)
                assert_allclose(G[1].w_quad@mu[z == 1]-G[0].w_quad@mu[z == 0], 1.)
        for a in (0., .1, .8, 1.5, 2.5, 4.5, 8.):
            f = lambda x: norm.pdf(x)/np.cosh(a*a+a*x)**2
            ref = quad(f, -11, 11, epsabs=1e-13)[0]
            assert_allclose(sign_posterior_variance(a), ref, atol=1e-10)

    def test_boost_is_constant_beyond_support_and_split_counts(self):
        q = np.repeat([.2, .5, .7, .9], [8, 11, 17, 9])
        y = np.repeat([-1., 0., 1., 2.], [8, 11, 17, 9])
        pred = boost_fit(q, y, np.r_[q, 1., .9, .05, .2])
        self.assertLess(np.mean((pred[:len(y)]-y)**2), 1e-4)
        assert_allclose(pred[-4::2], pred[-3::2])
        assert_allclose(boost_fit(np.array([.2, .8]), np.array([0., 1.]), np.array([.3, 1.])), [.5, .5])

    def test_exact_estimators_on_every_assignment(self):
        # An irregular graph, including an isolate, and repeated cluster memberships.
        adj = np.zeros((6, 6), dtype=np.int32)
        for i, j in [(0, 1), (0, 2), (1, 2), (2, 3), (3, 4)]:
            adj[i, j] = adj[j, i] = 1
        n = len(adj)
        degree = adj.sum(axis=1)
        rw = sparse.csr_matrix(adj / np.maximum(degree, 1)[:, None])
        eps = np.array([-1., .4, .3, 1.5, .4, -.6])
        for labels in (np.arange(n), np.array([0, 0, 1, 1, 2, 3])):
            b = np.eye(labels.max()+1, dtype=np.int32)[labels]
            closed = sparse.csr_matrix((adj @ b + b > 0).astype(np.int32))
            design = Design('test', labels, degree, sparse.csr_matrix(adj @ b), closed, rw, {})
            ht_list, ht_mu, vs, s1_list, s3_list, s3_cubic = [], [], [], [], [], []
            for c in product((0, 1), repeat=labels.max()+1):
                coins = np.array(c, np.int32)
                z, q, full, blend = design.exposure(coins, two_step=True)
                local = [set(labels[np.r_[i, np.flatnonzero(adj[i])]]) for i in range(n)]
                assert_allclose(full, [all(coins[j] == z[i] for j in a_i) for i, a_i in enumerate(local)])
                self.assertTrue(np.all(blend[degree == 0] == 1.))
                for response in ('affine', 'quadratic', 'cubic'):
                    mu = truth_function(response, z, q, blend, np.zeros(n))
                    y = mu+eps
                    ht, hajek = exposure_stats(y, z, full, design.k)
                    w1, w3 = snipe_weights(design, coins)
                    self.assertEqual(hajek[1] == 'ok', all(np.any(full & (z == a)) for a in (0, 1)))
                    if response == 'affine':
                        s1_list.append(w1@y)
                    if response == 'quadratic':
                        ht_list.append(ht[0])
                        ht_mu.append(exposure_stats(mu, z, full, design.k)[0][0])
                        vs.append(sum(2.**(2*design.k[full]))/n**2)
                        s3_list.append(w3@y)
                    if response == 'cubic':
                        s3_cubic.append(w3@y)
            for l in (ht_list, s1_list, s3_list, s3_cubic):
                assert_allclose(np.mean(l), 1.)
            v_linear, v_offset = ht_exact(closed)
            assert_allclose(10**(2*v_linear), np.mean((np.array(ht_mu)-1.)**2)+np.mean(vs))
            assert_allclose(10**v_offset, np.mean(vs))

    def test_paired_summary_denominators(self):
        l = Ledger(panel()[0], 100)
        x = np.r_[np.ones(30), np.full(25, 3.), np.full(45, np.nan)]
        y = np.r_[np.full(30, 2.), np.full(25, np.nan), np.full(45, 4.)]
        key = {'metric': 'mse'}
        own = l.difference('contrasts', key, x, y, 'own')
        joint = l.difference('contrasts', key, x, y, 'joint')
        equal = l.difference('contrasts', {'metric': 'success'}, np.ones(100), np.ones(100), 'all', rate=True)
        p = l.rate('risk', {'metric': 'success'}, np.isfinite(x))
        l.finish()
        assert_allclose(own['estimate'], (30+25*3)/55-(30*2+45*4)/75)
        self.assertEqual((own['n_valid'], own['n_left'], own['n_right']), (30, 55, 75))
        self.assertEqual((joint['estimate'], joint['n_valid'], joint['n_left'], joint['n_right']), (-1., 30, 30, 30))
        self.assertEqual((p['estimate'], p['n_positive'], p['n_valid']), (.55, 55, 100))
        self.assertGreater(wilson(0, 100)[1], 0.)
        assert_allclose(equal['hi'], wilson(0, 100)[1])

    def test_sbm_grid_feasible_with_exact_size_shuffle(self):
        block_specs = [x for x in panel() if x.family == 'sbm']
        for spec in block_specs:
            p_in, p_out = sbm_probabilities(spec.n, spec.d, spec.locality)
            m = spec.n//32
            assert_allclose([p_in*(m-1)+p_out*(spec.n-m), p_in*(m-1)/spec.d],
                            [spec.d, spec.locality])
        self.assertAlmostEqual(max(sbm_probabilities(s.n, s.d, s.locality)[0] for s in block_specs), 51.2/63)
        with self.assertRaises(ValueError):
            sbm_probabilities(1024, 64, .8)
        _, aligned, shuffled = make_designs(block_specs[0], None, tails=False)
        assert_allclose(np.bincount(aligned.labels), np.bincount(shuffled.labels))
        self.assertFalse(np.array_equal(aligned.labels, shuffled.labels))

    def test_complete_graph_mixed_assignment_rank(self):
        n = 8
        adj = sparse.csr_matrix(np.ones((n,n), dtype=np.int32)-np.eye(n, dtype=np.int32))
        closed = sparse.csr_matrix(np.ones((n,n), dtype=np.int32))
        design = Design('test', np.arange(n), np.full(n, n-1), adj, closed, adj/(n-1), {})
        coins = np.array([0, 0, 0, 0, 0, 1, 1, 1], np.int32)
        z, q, full, _ = design.exposure(coins)
        self.assertFalse(np.any(full))
        for a in (0, 1):
            self.assertEqual(arm_geometry(q[z == a]).status, 'constant_interior')

    def test_ht_reference_response_gate(self):
        snap, linked = panel()[-2:]
        for response in ('affine', 'quadratic', 'cubic', 'flat', 'heterogeneous'):
            self.assertEqual(ht_reference_status(snap, response), 'eligible')
        self.assertEqual(ht_reference_status(snap, 'wrong_map'), 'one_hop_not_sufficient')
        self.assertEqual(ht_reference_status(snap, 'quadratic_m2'), 'ht_not_run')
        self.assertEqual(ht_reference_status(linked, 'bump_minus'), 'ht_not_run')
        self.assertEqual(ht_reference_status(linked, 'bump_plus'), 'ht_not_run')

    def test_bump_support(self):
        z = np.array([0, 1, 1, 0])
        q = np.array([0., KNOT, .15, .1])
        assert_allclose(truth_function('bump_plus', z, q, None, None),
                        truth_function('bump_minus', z, q, None, None))
        assert_allclose(truth('bump_plus')-truth('bump_minus'), 2*CURVATURE*(1-KNOT)**2)


if __name__ == '__main__':
    unittest.main(verbosity=2)
