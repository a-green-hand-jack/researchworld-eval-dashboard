#!/usr/bin/env python3
"""Small executable checks of contrast, probability, and leverage calculations."""
from itertools import product
import unittest

import numpy as np
import networkx as nx
from scipy.stats import binom

from simulate import matrices, ols, mean_functions, TAU, ht_info, exact_ht_log_rmse


class Checks(unittest.TestCase):
    def test_endpoints(self):
        z = np.array([0., 1.]); h = z >= .8
        np.testing.assert_allclose(np.diff(mean_functions(z,z,h,z),axis=0).ravel(),TAU)
        for X, ell in matrices(z,z,h,z):
            np.testing.assert_allclose(X[1]-X[0],ell)

    def test_rank_deficient_and_linear_formula(self):
        z = np.array([1.,1.,1.,0.,0.,0.]); h = np.zeros(len(z))
        x = np.array([.7,.5,.9,.3,.5,.1]); q=x
        fits = [ols(X,ell) for X,ell in matrices(z,x,h,q)]
        self.assertIsNone(fits[3])
        self.assertIsNotNone(fits[4])  # two-hop duplicates x, contrast still estimable
        w = fits[1][0]
        dx = x[:3].mean()-x[3:].mean()
        res = x - (x[3:].mean()+z*dx)
        self.assertAlmostEqual(w@w, 2/3 + (1-dx)**2/(res@res))
        w2 = ols(*matrices(z,z,z,z)[1])[0]
        self.assertAlmostEqual(w2@w2,2/3)

    def test_nested_residual_and_risk(self):
        for scale in [.1, 2.]:
            X = np.column_stack([np.ones(6),[0,0,0,1,1,1]])
            ell = np.array([0.,1.])
            u = scale*np.array([-.5,.1,.4,-.2,.6,-.4])
            a, U = ols(X,ell)
            ap, _ = ols(np.column_stack([X,u]),np.array([0.,1.,1.]))
            r = u - U@(U.T@u)
            eta = 1-a@u
            np.testing.assert_allclose(ap, a + eta*r/(r@r))
            gamma = .65
            f = X@np.array([1.,2.]) + gamma*u
            reduced = (a@f - (2.+gamma))**2 + a@a
            augmented = (ap@f - (2.+gamma))**2 + ap@ap
            self.assertAlmostEqual(reduced-augmented, eta**2*(gamma**2-1/(r@r)))

    def test_moments_and_population_leverage(self):
        for d in [3, 4, 12, 32, 128]:
            x = np.arange(d+1)/d
            z = np.tile([0.,1.],d+1)
            b = np.repeat(x,2)
            m = np.repeat(binom.pmf(np.arange(d+1),d,.5)/2,2)
            h = 5*np.repeat(np.arange(d+1),2) >= 4*d
            xm = matrices(z,b,h,b)
            L,C = xm[1:3]
            for (X,ell), want in [(L,4+4*d),(C,4+4*d+2*d*(d-1)*(d-2)/3)]:
                Q = X.T @ (m[:,None]*X)
                self.assertAlmostEqual((ell@np.linalg.solve(Q,ell))/want,1.)
            X,ell = L
            bh = mean_functions(z,b,h,b)[:,1:3]
            fit = np.linalg.solve(X.T@(m[:,None]*X), X.T @ (m[:,None]*bh))
            want = [.4+.6+(3*d-2)/d**2, .4+d*binom.pmf((4*d+4)//5-1,d-1,.5)]
            np.testing.assert_allclose(ell@fit,want,atol=1e-12)

    def test_enumerated_ht(self):
        G = nx.path_graph(5)
        A = nx.to_scipy_sparse_array(G,dtype=float,format='csr')
        d = np.asarray(A.sum(axis=1)).ravel()
        labels = np.array([0,0,1,2,2])
        k, summary = ht_info(A,d,labels)
        means, nos = [], []
        for arm in product([0.,1.],repeat=3):
            z = np.array(arm)[labels]
            s = A@z
            w = (((z == 1)&(s == d)).astype(float) - ((z == 0)&(s == 0))) * np.exp2(k)/len(z)
            y = mean_functions(z,s/d,5*s>=4*d,(A@(s/d))/d)
            means.append(w@y)
            nos.append(w@w)
        np.testing.assert_allclose(np.mean(means,axis=0)[:3],TAU[:3])
        self.assertNotAlmostEqual(np.mean(means,axis=0)[3],TAU[3])
        self.assertAlmostEqual(np.mean(nos),10**(2*summary['log10_ht_noise_sd']))
        risk = exact_ht_log_rmse(A,labels,summary['log10_ht_noise_sd'])
        exact_risk = [10**(2*v) for v in risk.values()]
        np.testing.assert_allclose(exact_risk, np.var(means,axis=0)[:3]+np.mean(nos))


if __name__ == '__main__':
    unittest.main()
