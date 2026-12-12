import itertools
import unittest

import numpy as np
from scipy import sparse
from scipy.integrate import quad

from gate_study.design import Design
from gate_study.graphs import Spec
from gate_study.literature_baselines import endpoint_fit, features, lasso_path, triangles
from gate_study.models import (curvature_knots, curvature_sensitivity, kernel,
                               model_matrices, noise_sd, weights)
from gate_study.simulate import mechanism, simulate_trial


class StudyTest(unittest.TestCase):
    def setUp(self):
        self.A = sparse.csr_matrix(np.array([
            [0,1,1,0,1,0], [1,0,1,0,1,1], [1,1,0,1,0,0],
            [0,0,1,0,1,0], [1,1,0,1,0,1], [0,1,0,0,1,0]], dtype=float))
        self.groups = np.array([0,0,1,2,1,2])

    def test_exact_and_fractional_propensity_and_scores_by_enumeration(self):
        for labels in (None, self.groups):
            d = Design("test", self.A, labels)
            masks = np.zeros((4, 6))
            ht = np.zeros(2)
            m1 = m3 = 0.
            for bits in itertools.product((0., 1.), repeat=d.k):
                bits = np.array(bits)
                z, k_on, s = d.exposure(bits)
                outcomes = np.column_stack([2*z + s + z*s, 2*z + s**3])
                events = d.endpoint_masks(z, k_on)
                masks += np.asarray(events)
                ht += d.endpoint_estimates(outcomes, events)["ht_exact"]
                w1, w3 = d.moment_weights(bits, z, k_on)
                m1 += w1 @ outcomes[:, 0]
                m3 += w3 @ outcomes[:, 1]
            masks /= 2**d.k
            np.testing.assert_allclose(masks[0], np.exp(d.logp_exact))
            np.testing.assert_allclose(masks[1], np.exp(d.logp_exact))
            np.testing.assert_allclose(masks[2], np.exp(d.logp_fraction))
            np.testing.assert_allclose(masks[3], np.exp(d.logp_fraction))
            np.testing.assert_allclose(ht / 2**d.k, [4, 3])
            self.assertAlmostEqual(m1 / 2**d.k, 4)
            self.assertAlmostEqual(m3 / 2**d.k, 3)

    def test_extreme_unlogged_ht_reports_overflow(self):
        # Inject an extreme exact log propensity, not a sampled graph outcome.
        d = Design("test", self.A, None)
        d.logp_exact[0] = -1173 * np.log(2.)
        one = np.arange(6) == 0
        none = np.zeros(6, dtype=bool)
        self.assertTrue(np.isfinite(d.diagnostics()["ht_exact_log10_iid_noise_sd"]))
        # The propensity alone does not fail when that exposure is not realized.
        self.assertEqual(d.endpoint_estimates(np.ones((6, 1)), [none]*4)["ht_exact"][0], 0.)
        with self.assertRaisesRegex(FloatingPointError, r"Unlogged HT \(exact\).*float64"):
            d.endpoint_estimates(np.ones((6, 1)), [one, none, one, none])

    def test_calibration_and_sharpness(self):
        s = np.array([0.1, 0.14, 0.25, 0.31, 0.45, 0.6, 0.8, 0.82, 0.85])
        z = np.array([0, 0, 1, 0, 1, 0, 1, 0, 1.])
        b = np.linspace(-1, 1, len(z))
        knots = curvature_knots(s)
        for name, (X,c,k) in model_matrices(z, s, np.roll(s, 2), b).items():
            lam = 0.01 if name.startswith("spline") else 0.
            w = weights(X,c,k,lam)
            np.testing.assert_allclose(X[:, :k].T @ w, c[:k], atol=1e-8)
            u, _ = knots
            v = kernel(knots, w)
            exact = curvature_sensitivity(knots, w)
            via_quad = sum(quad(lambda t: abs(np.interp(t, u, v)), a, b, epsabs=1e-12)[0]
                           for a,b in zip(u[:-1],u[1:]))
            self.assertAlmostEqual(exact, via_quad, places=9)
            self.assertGreaterEqual(exact + 1e-10, (s.min()**2 + (1-s.max())**2)/2)
            cross = (v[1:] * v[:-1]) < 0
            roots = u[:-1][cross] - v[:-1][cross] * np.diff(u)[cross] / np.diff(v)[cross]
            split = np.r_[u, roots]

            def extremal(a):
                return quad(lambda t: (a-t)*np.sign(np.interp(t, u, v)), 0., a,
                            epsabs=1e-10, points=split[(0 < split) & (split < a)])[0]

            self.assertAlmostEqual(w @ np.array([extremal(a) for a in s]) - extremal(1), exact, places=9)

    def test_rank_deficient_complete_graph(self):
        z = np.array([0., 1., 1., 0., 1., 0.])
        s = (z.sum() - z)/(len(z)-1)
        X,c,k = model_matrices(z,s,s,np.zeros(len(z)))["linear"]
        self.assertIsNone(weights(X,c,k))
        # z and s can also be identical yet the joint contrast estimable.
        X,c,k = model_matrices(z,z,z,np.zeros(len(z)))["linear"]
        w = weights(X,c,k)
        np.testing.assert_allclose(w,z/z.sum()-(1-z)/(len(z)-z.sum()), atol=1e-12)

    def test_triangle_features_and_arm_specific_regression(self):
        A = self.A.toarray()
        P = sparse.diags(1 / A.sum(axis=1)) @ self.A
        T = triangles(self.A.indptr, self.A.indices)
        expected = [triplet for triplet in itertools.combinations(range(6), 3)
                    if all(A[i,j] for i,j in itertools.combinations(triplet,2))]
        np.testing.assert_array_equal(T, np.array(expected))
        z = np.array([0.,1.,0.,1.,1.,0.])
        f = features(T,z,A@z,P@z,P)
        for i in range(6):
            edges = [(j,k) for j,k in itertools.combinations(np.flatnonzero(A[i]),2) if A[j,k]]
            self.assertAlmostEqual(f[i,2], sum(z[j]+z[k] == 1 for j,k in edges)/max(len(edges),1))
            self.assertAlmostEqual(f[i,3], sum(z[j]+z[k] == 2 for j,k in edges)/max(len(edges),1))
        np.testing.assert_allclose(f[:,4:8],P@f[:,:4])
        np.testing.assert_allclose(f[:,8:],P@(f[:,:4]**2)-(P@f[:,:4])**2,atol=1e-14)
        X = [np.column_stack([np.ones(5),np.linspace(0.2,0.8,5)])]*2
        beta = [np.array([2.,-1.]),np.array([3.,2.])]
        G = [x.T@x for x in X]
        XY = [x.T@x@b[:,None] for x,b in zip(X,beta)]
        np.testing.assert_allclose(endpoint_fit(G,XY,[0,1],np.array([[1,0],[1,1]])),[3])
        weights_path, conv = lasso_path(np.eye(2),np.array([1.,-0.5]),np.array([0.6,0.2]))
        np.testing.assert_allclose(weights_path,[[0.4,0.],[0.8,-0.3]])
        self.assertTrue(conv.all())

    def test_noise_and_simulation_invariants(self):
        rho = 0.5
        w = np.arange(6)-2.5
        cov = (1-rho)*np.eye(6) + rho*(self.groups[:,None] == self.groups)
        self.assertAlmostEqual(noise_sd(w, self.groups, rho)**2, w@cov@w)
        # Repeat fixture components so the CV and adjustment design have enough rows.
        A = sparse.block_diag([self.A]*20, format="csr")
        n = A.shape[0]
        groups = np.repeat(np.arange(20), 6)
        P = sparse.diags(1/np.diff(A.indptr)) @ A
        b = np.zeros(n)
        truth = 0.5 + (mechanism(np.ones(n),np.ones(n),np.ones(n),b) -
                       mechanism(np.zeros(n),np.zeros(n),np.zeros(n),b)).mean(axis=0)
        spec = Spec(100, "test", n, None, 0)
        t, rows = simulate_trial(spec,0,Design("individual", A, None),P,b,groups,groups % 3,truth)
        np.testing.assert_allclose([r["conditional_bias_oracle"] for r in rows], 0., atol=1e-7)
        self.assertLess(t["kappa_cubic"], t["kappa_linear"])
        for r in rows:
            if r["mechanism"] == "two_hop":
                self.assertAlmostEqual(r["conditional_bias_two_hop"], 0.)


if __name__ == "__main__":
    unittest.main()
