"""Small exhaustive checks of design probabilities and endpoint identification."""
import itertools
import unittest

import networkx as nx
import numpy as np
from numpy.testing import assert_allclose

from study.graphs import support
from study.bound import optimum
from study.sim import snipe, exposure_weights, svd_fit, conditional, signal, BETA


class AuditTests(unittest.TestCase):
    def test_weighting_by_enumeration(self):
        a = nx.to_scipy_sparse_array(nx.cycle_graph(6), dtype=float)
        d = np.asarray(a.sum(axis=1))
        for groups in (np.arange(6),np.array([0,0,0,1,1,2])):
            B,k,pi,pi_rel,pi_tail = support(a,groups)
            full, relax, tail, ht, m1, m3 = [],[],[],[],[],[]
            for bits in itertools.product([0.,1.],repeat=groups.max()+1):
                bits = np.array(bits)
                z = bits[groups]
                s = (a@z)/d
                zero = np.zeros_like(s)
                outcomes = signal(z,s,zero,zero)
                yp = .4*np.arange(len(s)) + BETA*z + .8*outcomes['cubic']
                yl = .4*np.arange(len(s)) + BETA*z + .8*outcomes['linear']
                full.append((z==1)&(s==1))
                relax.append((z==1)&(s>=.75))
                tail.append(s>.8)
                ht.append(exposure_weights(pi,full[-1],(z==0)&(s==0))[0]@yp)
                w1,w3 = snipe(k,B@bits)
                m1.append(w1@yl/6)
                m3.append(w3@yp/6)
            for records, probs in zip((full,relax,tail),(pi,pi_rel,pi_tail)):
                assert_allclose(np.mean(records,axis=0),probs)
            assert_allclose([np.mean(q) for q in (ht,m1,m3)], [1.,1.,1.])

    def test_ht_noise_floor(self):
        a = nx.to_scipy_sparse_array(nx.cycle_graph(6), dtype=float)
        g = np.array([0,0,0,1,1,2])
        _,_,pi,_,_ = support(a,g)
        var = []
        for bits in itertools.product([0.,1.],repeat=3):
            z = np.array(bits)[g]
            s = (a@z)/2
            w,_ = exposure_weights(pi,(z==1)&(s==1),(z==0)&(s==0))
            var.append(conditional(w,z,1,g,0,sigma=.5)[1])
        assert_allclose(np.mean(var), 2*.5**2*np.sum(1/pi)/6**2)

    def test_estimability_and_conditional_variance(self):
        X = np.array([[1,0,0],[1,0,0],[1,1,1],[1,1,1]],float)
        self.assertIsNone(svd_fit(X,np.array([0,1,0])))
        c = np.array([0,1,1])
        _,_,w = svd_fit(X,c)
        assert_allclose(X.T@w,c,atol=1e-12)
        g = np.array([0,0,1,1])
        bias,var = conditional(w,X@np.array([.4,.5,2]),2.5,g,.5,sigma=1.)
        assert_allclose([bias,var],[0,1.5],atol=1e-12)

    def test_optimized_bound_matches_subsets(self):
        p = np.array([.8,.001,.5,.01,.03,.12])
        S, bound = optimum(p)
        best = 0.
        for mask in itertools.product([False,True],repeat=len(p)):
            mask = np.array(mask)
            best = max(best,.4*mask.mean()*np.sqrt(max(0.,1-p[mask].sum())))
        assert_allclose(bound,best)
        assert_allclose(p[S].sum(),np.sort(p)[:len(S)].sum())

    def test_cubic_projection_formula(self):
        for d in (2,4,8):
            s = np.array(list(itertools.product((-1,1),repeat=d))).mean(axis=1)
            assert_allclose(np.mean(s**4)/np.mean(s**2), (3*d-2)/d**2)


if __name__ == '__main__':
    unittest.main()
