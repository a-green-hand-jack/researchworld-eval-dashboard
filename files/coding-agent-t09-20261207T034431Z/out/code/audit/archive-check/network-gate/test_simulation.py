#!/usr/bin/env python3
"""Boundary tests: independent enumeration, FWL contrast, aliasing witness."""
from itertools import product
import unittest

import numpy as np
from scipy import sparse
from simulate import propensities, ols, exp_weights, basis


class Checks(unittest.TestCase):
    def test_exposure_probabilities_and_ht(self):
        n=7
        a=np.ones((n,n),dtype=int)-np.eye(n,dtype=int)
        a[0,1]=a[1,0]=0
        a[2,4]=a[4,2]=0
        for groups in (np.arange(n),np.array([0,0,1,1,2,2,3])):
            design=groups.max()+1<n
            c=sparse.csr_array(a@np.eye(groups.max()+1,dtype=int)[groups]); deg=a.sum(1)
            own=np.asarray(c[np.arange(n),groups]).ravel()
            iv,ex=propensities(deg,c,groups,own,design)
            hit80=np.zeros((2,n)); hit100=np.zeros((2,n)); ht=[]
            for coins in product(range(2),repeat=groups.max()+1):
                z=np.asarray(coins)[groups]
                cnt=a@z
                same=np.where(z==1,cnt,deg-cnt)
                for j in (0,1):
                    hit80[j] += (z==j)&(5*same>=4*deg)
                    hit100[j] += (z==j)&(same==deg)
                w,_=exp_weights(z,same==deg,ex,False,np.zeros(n),exponent=True)
                ht.append(w@(.5*z+1.5*cnt/deg+np.arange(n)))
            draws=2**(groups.max()+1)
            np.testing.assert_allclose(hit80/draws,np.tile(1/iv,(2,1)))
            np.testing.assert_allclose(hit100/draws,np.tile(2.**(-ex),(2,1)))
            self.assertAlmostEqual(np.mean(ht),2.)

    def test_fwl_and_covariance(self):
        n=37; rng=np.random.default_rng(7)
        z=rng.integers(0,2,n); q=rng.normal(size=n); s=rng.uniform(size=n)
        b=np.column_stack([np.ones(n),z,q]); X=np.column_stack([b,s]); c=np.array([0,1,0,1])
        w,u,rank=ols(X,c)
        ell=b@np.linalg.solve(b.T@b,np.array([0,1,0])); res=s-b@np.linalg.lstsq(b,s,rcond=None)[0]
        w2=ell+res*((1-ell@s)/(res@res))
        self.assertEqual(rank,4)
        np.testing.assert_allclose(w,w2,atol=1e-14)
        grp=np.arange(n)%5; H=np.eye(5)[grp]
        v=w@(np.eye(n)+.16*H@H.T)@w
        self.assertAlmostEqual(v,w@w+.16*np.square(np.bincount(grp,weights=w)).sum())
        np.testing.assert_allclose(w@X,c,atol=1e-14)
        mu=X@np.array([1,.5,0,1.5]); self.assertAlmostEqual(w@mu,2.)
        self.assertAlmostEqual(np.linalg.norm(mu-u@(u.T@mu)),0.)

    def test_spline_and_alias(self):
        z=np.array([0,1]*5); q=np.arange(10)**2; s=np.array([.0,.1,.2,.2,.35,.5,.5,.55,.63,.77]); t=s[::-1]
        orig=dict((m,(x,c)) for m,x,c in basis(s,q,z,t))
        # Predictor columns [1,z,q,2s-1] are present in all regression arms.
        for x,c in orig.values():
            self.assertEqual(len(c),x.shape[1]); np.testing.assert_allclose(x[:,3],2*s-1)
        self.assertEqual(orig['Spline'][0].shape[1],7)
        np.testing.assert_array_equal(.5*z,.5*z+1.5*(s>=.8))
        self.assertEqual(exp_weights(z,np.zeros(10,dtype=bool),np.ones(10),True,np.zeros(10))[1],'dm_fallback')


if __name__ == '__main__':
    unittest.main(verbosity=2)
