"""Boundary fixtures and paired end-to-end smoke checks (stdlib unittest)."""
import unittest

import numpy as np
from scipy.stats import binom

from src.run import B, rank, radii, content, uniform_strip, logistic, center, distances, exact_group, one
from src.summarize import reduce, wilson


class Tests(unittest.TestCase):
    def test_cutoffs(self):
        self.assertEqual(rank(0), 1)
        self.assertEqual(rank(8), 9)
        self.assertEqual(rank(9), 9)
        self.assertEqual(rank(1000), 901)
        self.assertTrue(np.isposinf(radii(np.zeros((3,0)))).all())
        self.assertTrue(np.isposinf(radii(np.arange(8))))
        self.assertEqual(radii(np.arange(9)[::-1]),8)
        got=content(np.array([[.1,.2,.2,.3]]),np.array([[.0],[.2],[np.inf]]))
        np.testing.assert_array_equal(got[:,0],[0,.75,1])

    def test_geometry(self):
        np.testing.assert_allclose(B@B.T,np.eye(2),atol=1e-15)
        p=center(3)
        zs=np.array([[0,0],[1,2],[-3,.1]])
        d,_=distances(logistic(zs,p),p)
        np.testing.assert_allclose(d[:,2],np.linalg.norm(zs,axis=1),atol=1e-14)
        y,w=uniform_strip(np.array([[0,.5],[1,.8]]),.01,.10)
        np.testing.assert_allclose(y[:,2],[.01,.10],atol=1e-14)
        np.testing.assert_allclose(y.sum(axis=1),1)
        self.assertAlmostEqual(w,.99**2-.90**2)

    def test_reference(self):
        np.testing.assert_allclose(exact_group(8,.1),[1,0,1])
        np.testing.assert_allclose(exact_group(9,1),[.9,.85**9,0])
        self.assertAlmostEqual(exact_group(100,.1)[2],binom.cdf(8,100,.1))
        z=wilson([0,0,0]); self.assertEqual(z[0],0); self.assertGreater(z[2],0)

    def test_reduction_pair_and_denominator(self):
        a=one(3,0,0,False)
        x={k:np.broadcast_to(v,(5,3)+v.shape).copy() for k,v in a.items()}
        x['coverage'][0,:,1,1,1,0] = [.8,.85,1.]
        x['coverage'][0,:,1,0,1,0] = [.7,.6,.75]
        rows=reduce({'audit':0,'reps':3},x)
        d=next(r for r in rows['delta'] if (r['pop'],r['n'],r['group'],r['score'])==('D-int',1000,'rare','TV'))
        self.assertEqual(d['batches'],3)
        self.assertAlmostEqual(d['est'], .2)
        s=next(r for r in rows['reliability'] if (r['pop'],r['n'],r['group'],r['score'],r['cal'],r['metric'])==('D-int',1000,'rare','TV','stratified','tail'))
        self.assertEqual(s['events'],1) # equality with .85 is not a tail event
        self.assertEqual(s['batches'],3)


if __name__=='__main__':
    unittest.main()
